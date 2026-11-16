"""Retry the explicitly rejected start once through Bambu's official SDK.

Requires LD_PRELOAD=.../bind_printer_lan.so for this printer's network route.
Native output is discarded; a sanitized receipt is written before process exit.
"""
import argparse
import ctypes as C
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import threading
import time

ROOT = Path(__file__).resolve().parent
CACHE = Path.home() / '.cache/maru60-printer-session'
REPORT = ROOT / 'print-start-certified-receipt.json'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--secret-file', type=Path, required=True)
args = parser.parse_args()
if REPORT.exists():
    raise SystemExit('Official attempt receipt exists; refusing duplicate start')
previous = json.loads((ROOT / 'print-start-receipt.json').read_text())
assert previous['status'] == 'printer_rejected_start'
assert previous['acknowledgements'][-1]['reason'] == 'mqtt message verify failed'
assert hashlib.sha256((ROOT / previous['file']).read_bytes()).hexdigest() == previous['sha256']
secret = args.secret_file.read_text().strip()
record = {'user_authorization': '출력걸자', 'transport': 'official Bambu network SDK 02.08.02.54',
          'sha256': previous['sha256'], 'remote_path': previous['remote_path'],
          'roundtrip_verified': True, 'ams_slot': 2, 'filament': 'Bambu PLA Matte / white',
          'print_command_sent': False, 'status': 'initializing', 'connection_events': [], 'acknowledgements': []}
state, info = {}, {}
connected, ready, changed = threading.Event(), threading.Event(), threading.Event()
sequence = str(int(time.time()) % 1000000000)
serial = b'20P4BJ682000371'
name = previous['request']['print']['subtask_name']

def save():
    record['updated_at'] = datetime.now(timezone.utc).isoformat()
    record['printer_status'] = {k: state.get(k) for k in ('gcode_state', 'subtask_name', 'gcode_file',
        'mc_percent', 'mc_remaining_time', 'stg_cur', 'layer_num', 'print_error', 'hms',
        'bed_temper', 'bed_target_temper', 'nozzle_temper', 'nozzle_target_temper')}
    tmp = REPORT.with_suffix('.tmp')
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2).replace(secret, '[redacted]') + '\n')
    tmp.replace(REPORT)

@C.CFUNCTYPE(None, C.c_int)
def on_connected(code):
    record['connection_events'].append(code)
    if code == 0:
        connected.set()

@C.CFUNCTYPE(None, C.c_int, C.c_int, C.c_char_p)
def on_progress(stage, code, text):
    record.setdefault('sdk_progress', []).append({'stage': stage, 'code': code})
    save()

@C.CFUNCTYPE(None, C.c_char_p)
def on_message(raw):
    try:
        payload = json.loads(raw.decode())
        if isinstance(payload.get('print'), dict):
            update = payload['print']
            state.update(update)
            if update.get('command') == 'project_file' :
                record['acknowledgements'].append({k: update[k] for k in
                    ('sequence_id', 'command', 'result', 'reason', 'code', 'err_code', 'job_id') if k in update})
        if isinstance(payload.get('info'), dict):
            info.update(payload['info'])
        if state.get('gcode_state') and state.get('ams') and info.get('module'):
            ready.set()
        changed.set()
    except (ValueError, UnicodeDecodeError):
        value = raw.decode(errors='replace')
        if value in ('wait_info','update_studio','update_fixed_studio'):
            record.setdefault('network_notices',[]).append(value)

with REPORT.open('x') as file:
    json.dump(record, file)
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 1)
os.dup2(null, 2)
os.close(null)
exit_code = 2
try:
    sdk = C.CDLL(str(CACHE / 'official_sender.so'))
    sdk.official_init.argtypes = [C.c_char_p, C.c_char_p, C.c_char_p, type(on_message), type(on_connected)]
    sdk.official_init.restype = C.c_void_p
    sdk.official_connect.argtypes = [C.c_void_p, C.c_char_p, C.c_char_p, C.c_char_p]
    sdk.official_send.argtypes = [C.c_void_p, C.c_char_p, C.c_char_p]
    sdk.official_prepare_cert.argtypes = [C.c_void_p, C.c_char_p]
    sdk.official_start_file.argtypes = [C.c_void_p] + [C.c_char_p] * 7 + [type(on_progress)]
    directory = CACHE / 'official-coupon-state'
    directory.mkdir(mode=0o700, exist_ok=True)
    certs = Path.home() / '.cache/bambu-studio/2.8.2.61/squashfs-root/resources/cert'
    agent = sdk.official_init(str(CACHE/'network-plugin/libbambu_networking.so').encode(),
                              str(directory).encode(), str(certs).encode(), on_message, on_connected)
    assert agent, 'Official agent initialization failed'
    record['connect_rc'] = sdk.official_connect(agent, serial, b'192.168.0.13', secret.encode())
    save()
    assert record['connect_rc'] == 0 and connected.wait(20), 'Official printer connection failed'
    for query in ({'pushing': {'sequence_id': '0', 'command': 'pushall'}},
                  {'info': {'sequence_id': '1', 'command': 'get_version'}}):
        assert sdk.official_send(agent, serial, json.dumps(query).encode()) == 0
    assert ready.wait(25), 'No complete live status from official module'
    record['certificate_check_rc'] = sdk.official_prepare_cert(agent, serial)
    save()
    assert record['certificate_check_rc'] == 0, 'Official certificate initialization failed'
    assert any(m.get('product_name') == 'Bambu Lab X2D' and m.get('sn') == serial.decode() for m in info['module'])
    assert state['gcode_state'] in ('FINISH', 'IDLE') and state['subtask_name'] in ('RightHalf', name)
    assert not state.get('print_error')
    # The previous unsigned request raised this documented protocol error.
    # It is not a heater/motion/material fault; retain it in the receipt.
    assert all((h['attr'], h['code']) == (83887360, 65543) for h in state.get('hms', []))
    record['preexisting_hms'] = state.get('hms', [])
    assert state.get('nozzle_target_temper', 0) == state.get('bed_target_temper', 0) == 0
    tray = next(t for a in state['ams']['ams'] if a['id'] == '0' for t in a['tray'] if t['id'] == '1')
    assert tray['tray_type'] == 'PLA' and tray['tray_info_idx'] == 'GFA01' and tray['tray_color'] == 'FFFFFFFF'
    record['ams_verified'] = {k: tray[k] for k in ('id', 'tray_type', 'tray_info_idx', 'tray_color', 'remain')}
    request = previous['request']
    request['print']['sequence_id'] = sequence
    record['intended_print_options'] = request['print']
    record['note'] = 'The official start_sdcard_print API constructs its own request and sequence ID.'
    record['status'] = 'start_command_attempting'
    save()
    record['start_api_called'] = True
    record['api'] = 'bambu_network_start_sdcard_print'
    save()
    record['send_rc'] = sdk.official_start_file(agent, serial, b'192.168.0.13', secret.encode(),
        str(ROOT / previous['file']).encode(), previous['remote_path'].encode(),
        hashlib.md5((ROOT / previous['file']).read_bytes()).hexdigest().encode(), name.encode(), on_progress)
    record['print_command_sent'] = record['send_rc'] == 0
    record['status'] = 'waiting_for_printer_confirmation'
    save()
    assert record['send_rc'] == 0, 'Official send call rejected command'
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        changed.wait(1)
        changed.clear()
        if any(str(a.get('result')).lower() in ('fail', 'failed', 'error') for a in record['acknowledgements']):
            record['status'] = 'printer_rejected_start'
            break
        if state.get('subtask_name') == name and state.get('gcode_state') in ('PREPARE', 'RUNNING', 'PAUSE'):
            record['status'] = 'printer_start_confirmed' if state['gcode_state'] != 'PAUSE' else 'printer_paused'
            exit_code = 0 if record['status'] == 'printer_start_confirmed' else 2
            break
except Exception as error:
    record['error'] = (type(error).__name__ + ': ' + str(error)).replace(secret, '[redacted]')
finally:
    save()
    # Avoid the vendor module's known crash during global destruction.
    os._exit(exit_code)
