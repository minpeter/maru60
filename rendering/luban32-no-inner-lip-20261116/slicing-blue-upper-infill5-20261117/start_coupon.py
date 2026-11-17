"""Start the explicitly requested blue upper coupon once; never retry automatically.

Requires a live idle X2D, blue PLA Matte in AMS slot 4, and verified transfer receipts.
An exclusive receipt is created before sending the single start command.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import ssl
import threading
import time
import uuid
import zipfile

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent
CACHE = Path.home() / '.cache/maru60-printer-session'
NAME = 'maru60-luban32-upper-no-lip-blue-pla-infill5'
JOB = ROOT / (NAME + '.gcode.3mf')
RECEIPT = ROOT / 'print-start-receipt.json'
EXPECTED = '05c6454ec9cb3e84093169faac8e4775343587dcd5932ee7ca55c72268bbc414'
HOST, SERIAL = '192.168.0.13', '20P4BJ682000371'
IGNORED_HMS = (83886336, 196615)  # Previously identified USB/timelapse notice.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--secret-file', type=Path, required=True)
    args = parser.parse_args()
    if RECEIPT.exists():
        raise SystemExit('Receipt exists: refusing duplicate start; inspect live status instead')
    data = JOB.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED
    validation = json.loads((ROOT / 'slice-validation.json').read_text())
    assert validation['status'] == 'SLICE_VALIDATED'
    assert validation['gcode_3mf_sha256'] == EXPECTED and validation['parts'] == ['UpperCoupon']
    upload = json.loads((CACHE / 'blue-upper-20261117-upload.json').read_text())
    download = json.loads((CACHE / 'blue-upper-20261117-download.json').read_text())
    assert upload['success'] and download['success'] and download['verified']
    assert upload['sha256'] == download['sha256'] == EXPECTED
    remote = '/userdata/model/history/' + upload['remote_name']
    assert download['request']['path'] == remote
    with zipfile.ZipFile(JOB) as archive:
        assert archive.testzip() is None
        config = json.loads(archive.read('Metadata/project_settings.config'))
        assert config['printer_model'] == 'Bambu Lab X2D'
        assert config['filament_ids'] == ['GFA01'] and config['filament_map'] == ['1']
        assert config['filament_type'] == ['PLA'] and config['filament_colour'] == ['#0078BF']
        assert config['sparse_infill_density'] == '5%'
        assert hashlib.sha256(archive.read('Metadata/plate_1.gcode')).hexdigest() == validation['gcode_sha256']
    record = {
        'user_authorization': '수정한 쿠폰 다시 출력 걸어줄래? 이번엔 파란색으로 / 수정 상판만 (추천)',
        'file': JOB.name, 'sha256': EXPECTED, 'subtask_name': NAME, 'remote_path': remote,
        'roundtrip_verified': True, 'ams_slot': 4, 'filament': 'Bambu PLA Matte / blue',
        'estimated_seconds': validation['estimated_seconds'], 'filament_g': validation['filament_g'],
        'print_command_sent': False, 'print_started': False, 'print_completed': False,
        'physical_fit_validated': False,
        'bed_clear_basis': 'User handled previous coupon and explicitly requested this new print; no camera confirmation.',
    }
    state, info, acknowledgements = {}, {}, []
    ready, changed = threading.Event(), threading.Event()
    lock = threading.Lock()
    sequence = str(int(time.time()) % 1000000000)

    def snapshot():
        with lock:
            return json.loads(json.dumps(state)), json.loads(json.dumps(info))

    def summary(current):
        return {key: current.get(key) for key in (
            'gcode_state', 'subtask_name', 'gcode_file', 'mc_percent', 'mc_remaining_time',
            'mc_print_stage', 'stg_cur', 'layer_num', 'total_layer_num', 'print_error', 'hms',
            'bed_temper', 'bed_target_temper', 'nozzle_temper', 'nozzle_target_temper', 'tray_now')}

    def save():
        current, _ = snapshot()
        record['updated_at'] = datetime.now(timezone.utc).isoformat()
        record['printer_status'] = summary(current)
        with lock:
            record['acknowledgements'] = list(acknowledgements)
        temporary = RECEIPT.with_suffix('.tmp')
        temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        temporary.replace(RECEIPT)

    class LocalClient(mqtt.Client):
        def _create_socket_connection(self):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(6)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b'ens18\0')
            try:
                sock.connect((HOST, 8883))
                return sock
            except BaseException:
                sock.close()
                raise

    def on_connect(client, userdata, flags, code, properties):
        if code.is_failure:
            record['connection_error'] = str(code)
            ready.set()
        else:
            client.subscribe(f'device/{SERIAL}/report', qos=1)

    def on_subscribe(client, userdata, mid, codes, properties):
        client.publish(f'device/{SERIAL}/request', json.dumps({'pushing': {'sequence_id': '0', 'command': 'pushall'}}))
        client.publish(f'device/{SERIAL}/request', json.dumps({'info': {'sequence_id': '1', 'command': 'get_version'}}))

    def on_message(client, userdata, message):
        try:
            payload = json.loads(message.payload)
        except (ValueError, UnicodeDecodeError):
            return
        with lock:
            if isinstance(payload.get('print'), dict):
                update = payload['print']
                state.update(update)
                if update.get('command') == 'project_file' and str(update.get('sequence_id')) == sequence:
                    acknowledgements.append({k: update[k] for k in
                        ('sequence_id', 'command', 'result', 'reason', 'code', 'err_code', 'job_id') if k in update})
            if isinstance(payload.get('info'), dict):
                info.update(payload['info'])
            if state.get('gcode_state') and state.get('ams') and state.get('device') and state.get('fun') and info.get('module'):
                ready.set()
        changed.set()

    client = LocalClient(mqtt.CallbackAPIVersion.VERSION2, client_id='maru60-blue-upper-' + uuid.uuid4().hex[:10], reconnect_on_failure=False)
    secret = args.secret_file.read_text().strip()
    if not secret or len(secret) > 64:
        raise SystemExit('Invalid access-code input length')
    client.username_pw_set('bblp', secret)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    client.tls_set_context(context)
    client.tls_insecure_set(True)
    client.on_connect, client.on_subscribe, client.on_message = on_connect, on_subscribe, on_message
    client.connect(HOST, 8883, 30)
    client.loop_start()
    claimed = False
    try:
        if not ready.wait(25):
            raise RuntimeError('No complete live preflight status received')
        current, version = snapshot()
        assert any(m.get('product_name') == 'Bambu Lab X2D' and m.get('sn') == SERIAL for m in version['module'])
        assert current['gcode_state'] in ('FINISH', 'IDLE'), 'Printer is not idle'
        assert current.get('subtask_name') != NAME, 'This job already exists in printer state'
        assert current.get('print_error') == 0
        assert all((h.get('attr'), h.get('code')) == IGNORED_HMS for h in current.get('hms', [])), 'Unexpected HMS alert'
        assert current['nozzle_target_temper'] == 0 and current['bed_target_temper'] == 0
        assert not (int(current['fun'], 16) & 0x20000000), 'Printer requires signed commands'
        ams = next(a for a in current['ams']['ams'] if str(a['id']) == '0')
        assert ams['dry_time'] == 0, 'AMS drying is active'
        tray = next(t for t in ams['tray'] if str(t['id']) == '3')
        assert tray['tray_type'] == 'PLA' and tray['tray_info_idx'] == 'GFA01'
        assert tray['tray_color'] == '0078BFFF' and tray['remain'] > 2
        nozzle = next(n for n in current['device']['nozzle']['info'] if n['id'] == 0)
        assert abs(float(nozzle['diameter']) - .4) < 1e-6
        record['preflight'] = summary(current)
        record['preflight_at'] = datetime.now(timezone.utc).isoformat()
        record['ams_verified'] = {k: tray[k] for k in ('id', 'tray_type', 'tray_info_idx', 'tray_color', 'remain')}
        record['ams_drying_preflight'] = {k: ams.get(k) for k in ('dry_time', 'temp')}
        record['authentication_preflight'] = {'fun': current['fun'], 'mqtt_signature_required': False}
        request = {'print': {
            'sequence_id': sequence, 'command': 'project_file', 'param': 'Metadata/plate_1.gcode',
            'url': 'file://' + remote, 'md5': hashlib.md5(data).hexdigest(), 'subtask_name': NAME,
            'project_id': '0', 'profile_id': '0', 'task_id': '0', 'subtask_id': '0',
            'bed_type': 'textured_plate', 'timelapse': False, 'bed_leveling': True,
            'flow_cali': True, 'vibration_cali': False, 'layer_inspect': True, 'use_ams': True,
            'ams_mapping': [3], 'ams_mapping2': [{'ams_id': 0, 'slot_id': 3}],
        }}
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
        assert published.is_published()
        record['print_command_sent'] = True
        record['status'] = 'waiting_for_printer_confirmation'
        save()
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            changed.wait(1)
            changed.clear()
            current, _ = snapshot()
            with lock:
                failed = any(str(a.get('result')).lower() in ('fail', 'failed', 'error') for a in acknowledgements)
            if failed:
                record['status'] = 'printer_rejected_start'
                break
            if current.get('subtask_name') == NAME and current.get('gcode_state') in ('PREPARE', 'RUNNING', 'PAUSE'):
                record['status'] = 'printer_paused' if current['gcode_state'] == 'PAUSE' else 'printer_start_confirmed'
                record['print_started'] = True
                record['started_at'] = datetime.now(timezone.utc).isoformat()
                break
        save()
        print(json.dumps(record, ensure_ascii=False, indent=2))
        if record['status'] != 'printer_start_confirmed':
            raise SystemExit(2)
    except Exception as error:
        record['error'] = (type(error).__name__ + ': ' + str(error)).replace(secret, '[redacted]')
        if claimed:
            record['status'] = 'start_outcome_requires_read_only_check'
            save()
        else:
            record['status'] = 'preflight_failed_no_start_sent'
            (ROOT / 'preflight-failure.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        raise SystemExit(record['error']) from None
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == '__main__':
    main()
