"""Start this user-approved, hash-verified coupon once over authenticated LAN MQTT.

Run with uv run --with paho-mqtt python ... --secret-file PATH.
An existing receipt prevents replay; inspect printer state before any recovery.
AMS mapping format follows BambuStudio SelectMachine.cpp::get_ams_mapping_result.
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
JOB = ROOT / 'maru60-luban32-coupon-white-pla-infill5.gcode.3mf'
RECEIPT = ROOT / 'print-start-receipt.json'
HOST, SERIAL = '192.168.0.13', '20P4BJ682000371'
EXPECTED = 'f6dc72cca862f5b44bd45c845a84f9b5ca4b019ce6a48cd76b64275c43e2a78c'
NAME = 'maru60-luban32-coupon-white-pla-infill5'

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--secret-file', type=Path, required=True)
retry = parser.add_mutually_exclusive_group()
retry.add_argument('--retry-after-drying', action='store_true',
                    help='User-authorized retry of the rejected command after AMS drying ends')
retry.add_argument('--retry-after-lan-mode', action='store_true',
                   help='Retry the rejected job after the user disables command signing requirements')
args = parser.parse_args()
historical_auth_hms = []
if args.retry_after_drying:
    previous = json.loads(RECEIPT.read_text())
    assert previous['status'] == 'printer_rejected_start'
    assert previous['sha256'] == EXPECTED
    assert previous['acknowledgements'][-1]['reason'] == 'mqtt message verify failed'
    RECEIPT = ROOT / 'print-start-retry-after-drying-receipt.json'
elif args.retry_after_lan_mode:
    previous = json.loads((ROOT / 'print-start-retry-after-drying-receipt.json').read_text())
    assert previous['status'] == 'printer_rejected_start'
    assert previous['sha256'] == EXPECTED and previous['print_started'] is False
    assert previous['acknowledgements'][-1]['err_code'] == 84033543
    assert previous['acknowledgements'][-1]['reason'] == 'mqtt message verify failed'
    historical_auth_hms = previous['post_attempt_printer_status']['hms']
    assert historical_auth_hms and all(
        h.get('attr') == 83887360 and h.get('code') == 65543
        for h in historical_auth_hms)
    RECEIPT = ROOT / 'print-start-retry-after-lan-mode-receipt.json'
if RECEIPT.exists():
    raise SystemExit('Receipt already exists; refusing to send a duplicate start command')
data = JOB.read_bytes()
assert hashlib.sha256(data).hexdigest() == EXPECTED
upload = json.loads((CACHE / 'coupon-pla-upload.json').read_text())
download = json.loads((CACHE / 'coupon-pla-download.json').read_text())
assert upload['success'] and download['success'] and download['verified']
assert upload['sha256'] == download['sha256'] == EXPECTED
remote = '/userdata/model/history/' + upload['remote_name']
assert download['request']['path'] == remote
with zipfile.ZipFile(JOB) as archive:
    config = json.loads(archive.read('Metadata/project_settings.config'))
    assert config['printer_model'] == 'Bambu Lab X2D'
    assert config['filament_ids'] == ['GFA01'] and config['filament_map'] == ['1']
    assert config['filament_type'] == ['PLA'] and config['sparse_infill_density'] == '5%'

record = {'user_authorization': '출력걸자', 'file': JOB.name, 'sha256': EXPECTED,
          'remote_path': remote, 'roundtrip_verified': True, 'ams_slot': 2,
          'filament': 'Bambu PLA Matte / white', 'estimated_seconds': 2663.5693359375,
          'filament_g': 10.119522094726562, 'print_command_sent': False,
          'bed_clear_basis': 'User confirmed bed empty; preflight must still show previous RightHalf job.'}
if args.retry_after_drying:
    record['user_authorization'] = '한번 다시 시도해볼래? 이번에 되면 AMS 건조 중이였던게 그 문제야'
    record['retry_of'] = 'print-start-receipt.json'
    record['bed_clear_basis'] = 'Prior bed-clear confirmation and user-requested retry; require idle printer.'
elif args.retry_after_lan_mode:
    record['user_authorization'] = '출력걸자; user enabled the proposed LAN/developer settings: 켰어'
    record['retry_of'] = 'print-start-retry-after-drying-receipt.json'
    record['bed_clear_basis'] = 'Prior bed-clear confirmation, no accepted coupon start, and live idle preflight.'
state, info, acknowledgements = {}, {}, []
ready = threading.Event()
changed = threading.Event()
sequence = str(int(time.time()) % 1000000000)

def summary():
    return {key: state.get(key) for key in ('gcode_state', 'subtask_name', 'gcode_file', 'mc_percent',
            'mc_remaining_time', 'mc_print_stage', 'stg_cur', 'layer_num', 'print_error', 'hms',
            'bed_temper', 'bed_target_temper', 'nozzle_temper', 'nozzle_target_temper')}

def save():
    record['updated_at'] = datetime.now(timezone.utc).isoformat()
    record['printer_status'] = summary()
    record['acknowledgements'] = acknowledgements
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
    if isinstance(payload.get('print'), dict):
        update = payload['print']
        state.update(update)
        if update.get('command') == 'project_file' and str(update.get('sequence_id')) == sequence:
            acknowledgements.append({k: update[k] for k in
                ('sequence_id', 'command', 'result', 'reason', 'code', 'err_code', 'job_id') if k in update})
    if isinstance(payload.get('info'), dict):
        info.update(payload['info'])
    if state.get('gcode_state') and state.get('ams') and info.get('module'):
        ready.set()
    changed.set()

client = LocalClient(mqtt.CallbackAPIVersion.VERSION2, client_id='maru60-coupon-' + uuid.uuid4().hex[:12])
client.username_pw_set('bblp', args.secret_file.read_text().strip())
context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
context.check_hostname = False
context.verify_mode = ssl.CERT_NONE
client.tls_set_context(context)
client.tls_insecure_set(True)
client.on_connect, client.on_subscribe, client.on_message = on_connect, on_subscribe, on_message
client.connect(HOST, 8883, 30)
client.loop_start()
try:
    if not ready.wait(25):
        raise RuntimeError('No complete live preflight status received')
    assert any(m.get('product_name') == 'Bambu Lab X2D' and m.get('sn') == SERIAL for m in info['module'])
    allowed_previous_names = ('RightHalf', '') if (args.retry_after_drying or args.retry_after_lan_mode) else ('RightHalf',)
    assert state['gcode_state'] in ('FINISH', 'IDLE') and state['subtask_name'] in allowed_previous_names
    assert state.get('print_error', 0) == 0
    if args.retry_after_lan_mode:
        fun = state.get('fun')
        assert fun is not None and not (int(fun, 16) & 0x20000000), 'Printer still requires signed commands'
        record['authentication_preflight'] = {'fun': fun, 'mqtt_signature_required': False}
        # Accept only the exact old authentication alert (including its timestamps).
        # Any new or different HMS alert blocks the attempt.
        assert all(h in historical_auth_hms for h in state.get('hms', [])), 'New or unrelated HMS alert'
        record['historical_auth_hms_preflight'] = state.get('hms', [])
    else:
        assert not state.get('hms')
    assert state.get('nozzle_target_temper', 0) == 0 and state.get('bed_target_temper', 0) == 0
    ams = next(a for a in state['ams']['ams'] if a['id'] == '0')
    record['ams_drying_preflight'] = {k: ams.get(k) for k in
                                     ('dry_time', 'dry_setting', 'dry_sf_reason', 'temp', 'info')}
    if args.retry_after_drying or args.retry_after_lan_mode:
        assert ams.get('dry_time') == 0, 'AMS drying has not ended'
    tray = next(t for t in ams['tray'] if t['id'] == '1')
    assert tray['tray_type'] == 'PLA' and tray['tray_info_idx'] == 'GFA01'
    assert tray['tray_color'] == 'FFFFFFFF' and tray['remain'] > 2
    nozzle = next(n for n in state['device']['nozzle']['info'] if n['id'] == 0)
    assert abs(nozzle['diameter'] - 0.4) < 1e-6
    record['preflight'] = summary()
    record['ams_verified'] = {k: tray[k] for k in ('id', 'tray_type', 'tray_info_idx', 'tray_color', 'remain')}
    request = {'print': {'sequence_id': sequence, 'command': 'project_file',
        'param': 'Metadata/plate_1.gcode', 'url': 'file://' + remote,
        'md5': hashlib.md5(data).hexdigest(), 'subtask_name': NAME,
        'project_id': '0', 'profile_id': '0', 'task_id': '0', 'subtask_id': '0',
        'bed_type': 'textured_plate', 'timelapse': False, 'bed_leveling': True,
        'flow_cali': True, 'vibration_cali': False, 'layer_inspect': True, 'use_ams': True,
        'ams_mapping': [1], 'ams_mapping2': [{'ams_id': 0, 'slot_id': 1}]}}
    record['request'] = request
    record['status'] = 'start_command_attempting'
    # Claim the receipt before sending to prevent accidental replay after interruption.
    with RECEIPT.open('x') as file:
        json.dump(record, file, ensure_ascii=False, indent=2)
    result = client.publish(f'device/{SERIAL}/request', json.dumps(request), qos=1, retain=False)
    result.wait_for_publish(timeout=10)
    assert result.is_published()
    record['print_command_sent'] = True
    record['status'] = 'waiting_for_printer_confirmation'
    save()
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        changed.wait(1)
        changed.clear()
        if any(str(a.get('result')).lower() in ('fail', 'failed', 'error') for a in acknowledgements):
            record['status'] = 'printer_rejected_start'
            break
        if state.get('subtask_name') == NAME and state.get('gcode_state') in ('PREPARE', 'RUNNING', 'PAUSE'):
            record['status'] = 'printer_start_confirmed' if state['gcode_state'] != 'PAUSE' else 'printer_paused'
            break
    save()
    print(json.dumps(record, ensure_ascii=False, indent=2))
    if record['status'] != 'printer_start_confirmed':
        raise SystemExit(2)
finally:
    client.disconnect()
    client.loop_stop()
