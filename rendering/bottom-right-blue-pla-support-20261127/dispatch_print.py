"""Single-shot preflight, eMMC transfer verification, print start, and post-start check.

Target: Maru60 Bottom-Right (Final B · uniform 0.16 mm · dual-nozzle dedicated support),
  - Extruder 1 (T0, Master Direct Drive, AMS slot 4: ams_id=0, slot_id=3):
      Bambu PLA Matte Blue (#0078BF, GFA01), 92.15 g
  - Extruder 2 (T1, Auxiliary Bowden, External Spool: vir_slot id=254 -> ams_id=254, slot_id=0):
      Bambu Support For PLA (#FFFFFF, GFS02), 5.55 g
on Bambu Lab X2D (192.168.0.13 / 20P4BJ682000371).

Safety invariants:
- Live read-only MQTT preflight runs BEFORE any file upload or print command.
- Upload to /userdata/model/history/ is followed by full round-trip download SHA256 verification.
- An exclusive print-start-receipt.json (open('x') + fsync) is created BEFORE publishing
  the single MQTT project_file command; duplicate starts are refused automatically.
- Access code is read only from --secret-file or --env-file, never printed, and redacted from error logs.
"""
import argparse
import ctypes as C
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import ssl
import subprocess
import sys
import threading
import time
from urllib.parse import urlencode
import uuid
import zipfile

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent
CACHE = Path.home() / '.cache/maru60-printer-session'
NAME = 'maru60-bottom-right-final-b-016'
JOB = ROOT / (NAME + '.gcode.3mf')
VALIDATION_PATH = ROOT / 'experiments/final_b_016_perfected/final-b-016-validation.json'
RECEIPT = ROOT / 'print-start-receipt.json'
TRANSFER_RECEIPT = ROOT / 'transfer-verification.json'
POST_START_PATH = ROOT / 'post-start-status.json'
PREFLIGHT_FAIL_PATH = ROOT / 'preflight-failure.json'

EXPECTED_SHA256 = 'cd70aae1eddd35c1479b346c010a4a5b3a9caf4dacb089c5f9ff5e231e608435'
EXPECTED_BYTES = 2388229
REMOTE_NAME = f'{NAME}.gcode_{EXPECTED_SHA256[:10]}.3mf'
REMOTE_PATH = f'/userdata/model/history/{REMOTE_NAME}'

HOST = '192.168.0.13'
SERIAL = '20P4BJ682000371'
INTERFACE = 'ens18'
IGNORED_HMS = (83886336, 196615)  # Known USB-not-inserted timelapse notice.
MIN_REMAIN_PCT = 15  # 92.15 g print (~9.2% of 1 kg spool) + safety margin.


def load_secret(secret_file: Path | None, env_file: Path | None) -> str:
    if secret_file is not None:
        secret = secret_file.read_text().strip()
    elif env_file is not None:
        vals = {}
        for line in env_file.read_text().splitlines():
            s = line.strip()
            if not s or s.startswith('#') or '=' not in s:
                continue
            k, v = s.split('=', 1)
            vals[k.strip()] = v.strip().strip("'\"")
        if 'BAMBU_IP' in vals:
            assert vals['BAMBU_IP'] == HOST, f"Env BAMBU_IP mismatch: {vals['BAMBU_IP']} != {HOST}"
        if 'BAMBU_SERIAL' in vals:
            assert vals['BAMBU_SERIAL'] == SERIAL, f"Env BAMBU_SERIAL mismatch: {vals['BAMBU_SERIAL']} != {SERIAL}"
        secret = vals.get('BAMBU_CODE', '').strip()
    else:
        raise SystemExit('Provide --secret-file or --env-file')
    if not secret or len(secret) > 64:
        raise SystemExit('Invalid access-code input length')
    return secret


def run_ft_action(action: str, secret_file: Path | None, env_file: Path | None, output_path: Path, dest_path: Path | None):
    """Run one isolated Bambu FT C-interface upload or download job over ens18 -> port 6000."""
    os.umask(0o077)
    secret = load_secret(secret_file, env_file)
    report = {
        'action': action,
        'success': False,
        'print_command_sent': False,
        'stage': 'init',
        'updated_unix': time.time(),
    }

    null_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null_fd, 1)
    os.dup2(null_fd, 2)
    os.close(null_fd)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(('127.0.0.1', 0))
    listener.listen(4)
    stop = threading.Event()
    connections = []

    def forward(local):
        remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote.settimeout(15)
        try:
            remote.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, INTERFACE.encode() + b'\0')
            remote.connect((HOST, 6000))
            connections.extend([local, remote])
            while not stop.is_set():
                ready, _, _ = select.select([local, remote], [], [], 0.5)
                for src in ready:
                    chunk = src.recv(65536)
                    if not chunk:
                        return
                    dst = remote if src is local else local
                    dst.sendall(chunk)
        except Exception as exc:
            report['proxy_error'] = (type(exc).__name__ + ': ' + str(exc)).replace(secret, '[redacted]')
        finally:
            local.close()
            remote.close()

    def accept():
        listener.settimeout(0.5)
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=forward, args=(conn,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()

    class FTResult(C.Structure):
        _fields_ = [
            ('ec', C.c_int),
            ('resp_ec', C.c_int),
            ('json', C.c_void_p),
            ('bin', C.c_void_p),
            ('bin_size', C.c_uint32),
        ]

    def checkpoint(stage: str):
        report['stage'] = stage
        report['updated_unix'] = time.time()
        output_path.write_text(json.dumps(report, indent=2) + '\n')

    tunnel = C.c_void_p()
    job = C.c_void_p()
    try:
        checkpoint('before_library')
        lib_path = str(CACHE / 'network-plugin/libbambu_networking.so')
        boot_path = str(CACHE / 'network_bootstrap.so')
        plugin_dir = str(CACHE / 'network-plugin')
        lib = C.CDLL(lib_path)
        bootstrap = C.CDLL(boot_path)
        bootstrap.init_network.argtypes = [C.c_char_p, C.c_char_p]
        bootstrap.init_network.restype = C.c_void_p
        agent = bootstrap.init_network(lib_path.encode(), plugin_dir.encode())
        assert agent, 'init_network returned null'

        def fn(name, argtypes, restype=C.c_int):
            f = getattr(lib, name)
            f.argtypes = argtypes
            f.restype = restype
            return f

        abi = fn('ft_abi_version', [])
        create = fn('ft_tunnel_create', [C.c_char_p, C.POINTER(C.c_void_p)])
        connect = fn('ft_tunnel_sync_connect', [C.c_void_p])
        job_create = fn('ft_job_create', [C.c_char_p, C.POINTER(C.c_void_p)])
        job_start = fn('ft_tunnel_start_job', [C.c_void_p, C.c_void_p])
        job_result = fn('ft_job_get_result', [C.c_void_p, C.c_uint32, C.POINTER(FTResult)])
        job_destroy = fn('ft_job_result_destroy', [C.POINTER(FTResult)], None)

        report['abi_version'] = abi()
        url = 'bambu:///local/127.0.0.1?' + urlencode({
            'port': listener.getsockname()[1],
            'user': 'bblp',
            'passwd': secret,
        })
        checkpoint('before_connect')
        report['create_tunnel_rc'] = create(url.encode(), C.byref(tunnel))
        assert report['create_tunnel_rc'] == 0 and tunnel
        report['connect_rc'] = connect(tunnel)
        assert report['connect_rc'] == 0

        if action == 'upload':
            data = JOB.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            assert sha == EXPECTED_SHA256 and len(data) == EXPECTED_BYTES
            request = {
                'cmd_type': 5,
                'dest_storage': 'emmc',
                'dest_name': REMOTE_NAME,
                'file_path': str(JOB.resolve()),
            }
            report['sha256'] = sha
            report['bytes'] = len(data)
            report['remote_name'] = REMOTE_NAME
        elif action == 'download':
            request = {
                'cmd_type': 4,
                'path': REMOTE_PATH,
                'is_mem_file': False,
            }
        else:
            raise ValueError(f'Unknown ft-action: {action}')

        report['request'] = request
        checkpoint('before_job')
        report['create_job_rc'] = job_create(json.dumps(request).encode(), C.byref(job))
        assert report['create_job_rc'] == 0
        report['start_file_job_rc'] = job_start(tunnel, job)
        assert report['start_file_job_rc'] == 0
        result = FTResult()
        report['wait_rc'] = job_result(job, 120000, C.byref(result))
        report['ec'] = result.ec
        report['resp_ec'] = result.resp_ec
        if result.json:
            raw = C.string_at(result.json).decode('utf-8', errors='replace').replace(secret, '[redacted]')
            try:
                report['response'] = json.loads(raw)
            except ValueError:
                report['response'] = raw
        else:
            report['response'] = None

        assert report['wait_rc'] == 0 and report['ec'] == 0 and report['resp_ec'] == 0, (
            f"FT job failed: wait_rc={report['wait_rc']} ec={report['ec']} resp_ec={report['resp_ec']}"
        )

        if action == 'download':
            assert result.bin and result.bin_size > 0, 'Empty binary download response'
            assert dest_path is not None
            payload = C.string_at(result.bin, result.bin_size)
            dest_path.write_bytes(payload)
            dl_sha = hashlib.sha256(payload).hexdigest()
            report['sha256'] = dl_sha
            report['bytes'] = len(payload)
            report['destination'] = str(dest_path)
            report['verified'] = (dl_sha == EXPECTED_SHA256 and len(payload) == EXPECTED_BYTES)
            assert report['verified'], f'Round-trip SHA256 mismatch: {dl_sha} != {EXPECTED_SHA256}'

        job_destroy(C.byref(result))
        report['success'] = True
        checkpoint('finished')
    except Exception as exc:
        report['error'] = (type(exc).__name__ + ': ' + str(exc)).replace(secret, '[redacted]')
        checkpoint('failed')
    finally:
        stop.set()
        listener.close()
        for conn in connections:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()
        os._exit(0 if report.get('success') else 1)


def make_mqtt_client(secret: str, client_prefix: str) -> mqtt.Client:
    class LocalClient(mqtt.Client):
        def _create_socket_connection(self):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(6)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, INTERFACE.encode() + b'\0')
            try:
                sock.connect((HOST, 8883))
                return sock
            except BaseException:
                sock.close()
                raise

    client = LocalClient(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f'{client_prefix}-{uuid.uuid4().hex[:10]}',
        reconnect_on_failure=False,
    )
    client.username_pw_set('bblp', secret)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    client.tls_set_context(context)
    client.tls_insecure_set(True)
    return client


def status_summary(current: dict) -> dict:
    return {
        key: current.get(key)
        for key in (
            'gcode_state', 'subtask_name', 'gcode_file', 'mc_percent', 'mc_remaining_time',
            'mc_print_stage', 'stg_cur', 'layer_num', 'total_layer_num', 'print_error', 'hms',
            'bed_temper', 'bed_target_temper', 'nozzle_temper', 'nozzle_target_temper', 'tray_now',
        )
    }


def read_only_status(secret: str, timeout: float = 20.0) -> tuple[dict, dict]:
    state, info = {}, {}
    ready = threading.Event()
    err = {}

    def on_connect(c, userdata, flags, code, properties):
        if code.is_failure:
            err['connect'] = str(code)
            ready.set()
        else:
            c.subscribe(f'device/{SERIAL}/report', qos=1)

    def on_subscribe(c, userdata, mid, codes, properties):
        c.publish(f'device/{SERIAL}/request', json.dumps({'pushing': {'sequence_id': '0', 'command': 'pushall'}}))
        c.publish(f'device/{SERIAL}/request', json.dumps({'info': {'sequence_id': '1', 'command': 'get_version'}}))

    def on_message(c, userdata, message):
        try:
            payload = json.loads(message.payload)
        except (ValueError, UnicodeDecodeError):
            return
        if isinstance(payload.get('print'), dict):
            state.update(payload['print'])
        if isinstance(payload.get('info'), dict):
            info.update(payload['info'])
        if state.get('gcode_state') and state.get('ams') and state.get('device') and state.get('fun') and info.get('module'):
            ready.set()

    client = make_mqtt_client(secret, 'maru60-br-ro')
    client.on_connect, client.on_subscribe, client.on_message = on_connect, on_subscribe, on_message
    client.connect(HOST, 8883, 30)
    client.loop_start()
    try:
        ready.wait(timeout)
    finally:
        client.disconnect()
        client.loop_stop()

    if 'connect' in err:
        raise RuntimeError(f"MQTT connect failed: {err['connect']}")
    if not state.get('gcode_state'):
        raise RuntimeError('No live MQTT status received from X2D')
    return state, info


def validate_local_package() -> tuple[bytes, dict]:
    data = JOB.read_bytes()
    actual_sha = hashlib.sha256(data).hexdigest()
    assert actual_sha == EXPECTED_SHA256, f'Local file SHA mismatch: {actual_sha}'
    assert len(data) == EXPECTED_BYTES, f'Local file size mismatch: {len(data)}'
    validation = json.loads(VALIDATION_PATH.read_text())
    assert validation['warning'] == ''
    assert validation['deep_audit']['l1_t1_model_moves_exact'] == 0
    assert validation['deep_audit']['l1_t1_tower_moves_exact'] == 0
    with zipfile.ZipFile(JOB) as archive:
        assert archive.testzip() is None
        config = json.loads(archive.read('Metadata/project_settings.config'))
        slice_info = archive.read('Metadata/slice_info.config').decode('utf-8')
        assert config['printer_model'] == 'Bambu Lab X2D'
        assert 'key="printer_model_id" value="N6"' in slice_info
        assert 'key="outside" value="false"' in slice_info
        assert config['filament_colour'] == ['#0078BF', '#FFFFFF']
        assert config['filament_map'] == ['1', '2']
    return data, validation


def check_preflight(current: dict, version: dict) -> tuple[dict, dict, dict]:
    modules = version.get('module', [])
    assert any(m.get('product_name') == 'Bambu Lab X2D' and m.get('sn') == SERIAL for m in modules), (
        'Printer identity mismatch'
    )
    assert current['gcode_state'] in ('FINISH', 'IDLE', 'FAILED'), f"Printer not idle: {current['gcode_state']}"
    if current['gcode_state'] == 'FAILED':
        # 50348044 (0x0300400C) is standard "print canceled by user" error until next job starts.
        assert current.get('print_error') in (0, 50348044), f"Unexpected printer error: {current.get('print_error')}"
        allowed_hms = (IGNORED_HMS, (134094848, 131074))
    else:
        assert current.get('subtask_name') != NAME, 'This subtask_name is already active/last on printer'
        assert current.get('print_error') == 0, f"Printer error active: {current.get('print_error')}"
        allowed_hms = (IGNORED_HMS,)
    unexpected_hms = [h for h in current.get('hms', []) if (h.get('attr'), h.get('code')) not in allowed_hms]
    assert not unexpected_hms, f'Unexpected HMS alert(s): {unexpected_hms}'
    assert current.get('nozzle_target_temper') == 0 and current.get('bed_target_temper') == 0, (
        f"Heaters active: nozzle_target={current.get('nozzle_target_temper')}, bed_target={current.get('bed_target_temper')}"
    )
    fun_val = int(current['fun'], 16)
    assert not (fun_val & 0x20000000), 'Printer requires signed MQTT commands (LAN developer mode off)'

    # Verify Extruder 1 / AMS 0 Slot 4 (Blue PLA Matte GFA01)
    ams = next(a for a in current['ams']['ams'] if str(a['id']) == '0')
    assert ams.get('dry_time', 0) == 0, f"AMS drying is active: dry_time={ams.get('dry_time')}"
    tray = next(t for t in ams['tray'] if str(t['id']) == '3')
    assert tray.get('tray_type') == 'PLA', f"Slot 4 tray_type is {tray.get('tray_type')}, expected PLA"
    assert tray.get('tray_info_idx') == 'GFA01', f"Slot 4 tray_info_idx is {tray.get('tray_info_idx')}, expected GFA01"
    assert tray.get('tray_color') == '0078BFFF', f"Slot 4 tray_color is {tray.get('tray_color')}, expected 0078BFFF"
    remain = tray.get('remain')
    assert isinstance(remain, (int, float)) and remain >= MIN_REMAIN_PCT, (
        f'Slot 4 remaining filament too low ({remain}%, need >= {MIN_REMAIN_PCT}% for 92.15 g)'
    )

    # Verify Extruder 2 / Right (Aux) External Spool vir_slot 255 (Bambu Support For PLA GFS02)
    # AND verify live extruder[0].snow == 0xFF00 ((255<<8)|0) so ams_mapping2 matches physical hardware!
    vir_slots = current.get('vir_slot') or []
    vslot_255 = next((v for v in vir_slots if str(v.get('id')) == '255'), None)
    assert vslot_255 is not None, 'External spool vir_slot 255 (Right/Aux) not reported by X2D'
    assert vslot_255.get('tray_info_idx') == 'GFS02', (
        f"vir_slot 255 tray_info_idx is {vslot_255.get('tray_info_idx')}, expected GFS02 (Support For PLA)"
    )
    ext_infos = {e['id']: e for e in current.get('device', {}).get('extruder', {}).get('info', [])}
    assert 0 in ext_infos, 'Right/Aux extruder (id=0) missing in telemetry'
    aux_snow = ext_infos[0].get('snow')
    assert aux_snow == ((255 << 8) | 0), (
        f"Right/Aux extruder snow=0x{aux_snow:04X}, expected 0xFF00 (ams_id=255, slot_id=0 loaded)"
    )

    # Verify BOTH 0.4 mm nozzles installed
    nozzles = {n['id']: n for n in current['device']['nozzle']['info']}
    for nid in (0, 1):
        assert nid in nozzles, f'Nozzle {nid} missing'
        assert abs(float(nozzles[nid]['diameter']) - 0.4) < 1e-6, (
            f"Nozzle {nid} diameter is {nozzles[nid]['diameter']}, expected 0.4"
        )
    return ams, tray, vslot_255


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--secret-file', type=Path)
    src.add_argument('--env-file', type=Path)
    parser.add_argument('--ft-action', choices=('upload', 'download'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--dest', type=Path)
    args = parser.parse_args()

    if args.ft_action:
        assert args.output is not None
        run_ft_action(args.ft_action, args.secret_file, args.env_file, args.output, args.dest)
        return

    if RECEIPT.exists():
        raise SystemExit('Receipt exists: refusing duplicate start; inspect live status instead')

    secret = load_secret(args.secret_file, args.env_file)
    secret_args = ['--secret-file', str(args.secret_file)] if args.secret_file else ['--env-file', str(args.env_file)]

    data, validation = validate_local_package()

    # Phase A: Live Preflight BEFORE upload
    preflight_record = {'phase': 'preflight', 'print_command_sent': False}
    try:
        current, version = read_only_status(secret, timeout=25.0)
        preflight_record['printer_status'] = status_summary(current)
        ams, tray, vslot_254 = check_preflight(current, version)
    except Exception as exc:
        msg = (type(exc).__name__ + ': ' + str(exc)).replace(secret, '[redacted]')
        preflight_record['status'] = 'preflight_failed_no_upload_no_start'
        preflight_record['error'] = msg
        preflight_record['failed_at'] = datetime.now(timezone.utc).isoformat()
        PREFLIGHT_FAIL_PATH.write_text(json.dumps(preflight_record, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps(preflight_record, ensure_ascii=False, indent=2))
        raise SystemExit(msg) from None

    # Phase B: Upload + Round-Trip Download SHA256 Verification
    CACHE.mkdir(parents=True, exist_ok=True)
    upload_log = CACHE / 'bottom-right-final-b-016-upload.json'
    download_log = CACHE / 'bottom-right-final-b-016-download.json'
    roundtrip_file = CACHE / 'bottom-right-final-b-016-roundtrip.3mf'

    up_res = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), *secret_args,
         '--ft-action', 'upload', '--output', str(upload_log)],
        check=False,
    )
    upload_data = json.loads(upload_log.read_text()) if upload_log.exists() else {}
    if up_res.returncode != 0 or not upload_data.get('success'):
        raise SystemExit(f"Upload failed: {upload_data.get('error', 'rc=' + str(up_res.returncode))}")
    upload_at = datetime.now(timezone.utc).isoformat()

    dl_res = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), *secret_args,
         '--ft-action', 'download', '--output', str(download_log), '--dest', str(roundtrip_file)],
        check=False,
    )
    download_data = json.loads(download_log.read_text()) if download_log.exists() else {}
    if dl_res.returncode != 0 or not download_data.get('success') or not download_data.get('verified'):
        raise SystemExit(f"Round-trip download verify failed: {download_data.get('error', 'rc=' + str(dl_res.returncode))}")
    assert upload_data['sha256'] == download_data['sha256'] == EXPECTED_SHA256
    download_at = datetime.now(timezone.utc).isoformat()

    transfer_record = {
        'uploaded': True,
        'roundtrip_verified': True,
        'sha256': EXPECTED_SHA256,
        'bytes': EXPECTED_BYTES,
        'remote_name': REMOTE_NAME,
        'remote_path': REMOTE_PATH,
        'upload_at': upload_at,
        'download_verified_at': download_at,
    }
    TRANSFER_RECEIPT.write_text(json.dumps(transfer_record, ensure_ascii=False, indent=2) + '\n')

    # Phase C: Re-verify live idle + Exclusive Receipt + Single MQTT Print Start
    record = {
        'user_authorization': '하판 우측(포트 없는 쪽, BottomRight) Final B (0.16mm) 듀얼노즐 출력 시작 (AMS 4번 Blue PLA Matte + 외부스풀 Support For PLA)',
        'file': JOB.name,
        'sha256': EXPECTED_SHA256,
        'md5': hashlib.md5(data).hexdigest(),
        'subtask_name': NAME,
        'remote_path': REMOTE_PATH,
        'roundtrip_verified': True,
        'extruder_1_source': 'AMS 0 Slot 4 (ams_id=0, slot_id=3) — Bambu PLA Matte Blue (#0078BF, GFA01)',
        'extruder_2_source': 'External Spool (vir_slot 255 -> ams_id=255, slot_id=0, Right/Aux) — Bambu Support For PLA (#FFFFFF, GFS02)',
        'estimated_seconds': validation['time_s'],
        'blue_pla_g': validation['blue_pla_g'],
        'support_pla_g': validation['support_pla_g'],
        'print_command_sent': False,
        'print_started': False,
        'print_completed': False,
    }

    state, info, acknowledgements = {}, {}, []
    ready, changed = threading.Event(), threading.Event()
    lock = threading.Lock()
    sequence = str(int(time.time()) % 1000000000)

    def snapshot():
        with lock:
            return json.loads(json.dumps(state)), json.loads(json.dumps(info))

    def save_receipt():
        cur, _ = snapshot()
        record['updated_at'] = datetime.now(timezone.utc).isoformat()
        record['printer_status'] = status_summary(cur)
        with lock:
            record['acknowledgements'] = list(acknowledgements)
        tmp = RECEIPT.with_suffix('.tmp')
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        tmp.replace(RECEIPT)

    def on_connect(c, userdata, flags, code, properties):
        if code.is_failure:
            record['connection_error'] = str(code)
            ready.set()
        else:
            c.subscribe(f'device/{SERIAL}/report', qos=1)

    def on_subscribe(c, userdata, mid, codes, properties):
        c.publish(f'device/{SERIAL}/request', json.dumps({'pushing': {'sequence_id': '0', 'command': 'pushall'}}))
        c.publish(f'device/{SERIAL}/request', json.dumps({'info': {'sequence_id': '1', 'command': 'get_version'}}))

    def on_message(c, userdata, message):
        try:
            payload = json.loads(message.payload)
        except (ValueError, UnicodeDecodeError):
            return
        with lock:
            if isinstance(payload.get('print'), dict):
                upd = payload['print']
                state.update(upd)
                if upd.get('command') == 'project_file' and str(upd.get('sequence_id')) == sequence:
                    acknowledgements.append({
                        k: upd[k]
                        for k in ('sequence_id', 'command', 'result', 'reason', 'code', 'err_code', 'job_id')
                        if k in upd
                    })
            if isinstance(payload.get('info'), dict):
                info.update(payload['info'])
            if state.get('gcode_state') and state.get('ams') and state.get('device') and state.get('fun') and info.get('module'):
                ready.set()
        changed.set()

    client = make_mqtt_client(secret, 'maru60-br-final-b')
    client.on_connect, client.on_subscribe, client.on_message = on_connect, on_subscribe, on_message
    client.connect(HOST, 8883, 30)
    client.loop_start()
    claimed = False
    try:
        if not ready.wait(25):
            raise RuntimeError('No complete live pre-start status received')
        cur2, ver2 = snapshot()
        ams2, tray2, vslot2 = check_preflight(cur2, ver2)
        record['preflight'] = status_summary(cur2)
        record['preflight_at'] = datetime.now(timezone.utc).isoformat()
        record['ams_verified'] = {k: tray2[k] for k in ('id', 'tray_type', 'tray_info_idx', 'tray_color', 'remain')}
        record['ext_spool_verified'] = {k: vslot2[k] for k in ('id', 'tray_type', 'tray_info_idx', 'tray_color')}
        record['ams_drying_preflight'] = {k: ams2.get(k) for k in ('dry_time', 'temp')}
        record['authentication_preflight'] = {'fun': cur2['fun'], 'mqtt_signature_required': False}

        request = {
            'print': {
                'sequence_id': sequence,
                'command': 'project_file',
                'param': 'Metadata/plate_1.gcode',
                'url': 'file://' + REMOTE_PATH,
                'md5': hashlib.md5(data).hexdigest(),
                'subtask_name': NAME,
                'project_id': '0',
                'profile_id': '0',
                'task_id': '0',
                'subtask_id': '0',
                'bed_type': 'textured_plate',
                'timelapse': False,
                'bed_leveling': True,
                'flow_cali': True,
                'vibration_cali': False,
                'layer_inspect': True,
                'use_ams': True,
                'ams_mapping': [3, -1],
                'ams_mapping2': [
                    {'ams_id': 0, 'slot_id': 3},
                    {'ams_id': 255, 'slot_id': 0},
                ],
            }
        }
        record['request'] = request
        record['status'] = 'start_command_attempting'
        record['start_attempted_at'] = datetime.now(timezone.utc).isoformat()
        with RECEIPT.open('x') as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        claimed = True

        published = client.publish(f'device/{SERIAL}/request', json.dumps(request), qos=1, retain=False)
        published.wait_for_publish(timeout=10)
        assert published.is_published(), 'MQTT publish did not confirm'
        record['print_command_sent'] = True
        record['status'] = 'waiting_for_printer_confirmation'
        save_receipt()

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            changed.wait(1)
            changed.clear()
            cur_live, _ = snapshot()
            with lock:
                failed = any(str(a.get('result')).lower() in ('fail', 'failed', 'error') for a in acknowledgements)
            if failed:
                record['status'] = 'printer_rejected_start'
                break
            if cur_live.get('subtask_name') == NAME and cur_live.get('gcode_state') in ('PREPARE', 'RUNNING', 'PAUSE'):
                record['status'] = 'printer_paused' if cur_live['gcode_state'] == 'PAUSE' else 'printer_start_confirmed'
                record['print_started'] = True
                record['started_at'] = datetime.now(timezone.utc).isoformat()
                break
        save_receipt()
    except Exception as exc:
        record['error'] = (type(exc).__name__ + ': ' + str(exc)).replace(secret, '[redacted]')
        if claimed:
            record['status'] = 'start_outcome_requires_read_only_check'
            save_receipt()
        else:
            record['status'] = 'preflight_failed_no_start_sent'
            PREFLIGHT_FAIL_PATH.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps(record, ensure_ascii=False, indent=2))
        raise SystemExit(record['error']) from None
    finally:
        client.disconnect()
        client.loop_stop()

    # Phase D: Independent Read-Only Post-Start Status Check
    time.sleep(10)
    post_state, _ = read_only_status(secret, timeout=20.0)
    post_report = {
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'printer_status': status_summary(post_state),
        'print_started_confirmed': (
            post_state.get('subtask_name') == NAME
            and post_state.get('gcode_state') in ('PREPARE', 'RUNNING')
            and post_state.get('print_error') == 0
        ),
        'print_completed': False,
    }
    POST_START_PATH.write_text(json.dumps(post_report, ensure_ascii=False, indent=2) + '\n')

    summary_out = {
        'transfer': transfer_record,
        'start_receipt': {
            'status': record['status'],
            'print_command_sent': record['print_command_sent'],
            'print_started': record['print_started'],
            'ams_verified': record.get('ams_verified'),
            'ext_spool_verified': record.get('ext_spool_verified'),
            'acknowledgements': record.get('acknowledgements'),
        },
        'post_start': post_report,
    }
    print(json.dumps(summary_out, ensure_ascii=False, indent=2))
    if record['status'] != 'printer_start_confirmed' or not post_report['print_started_confirmed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
