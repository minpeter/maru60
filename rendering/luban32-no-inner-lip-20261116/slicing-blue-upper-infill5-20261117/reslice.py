"""Slice only the corrected upper coupon in blue PLA; no printer connection."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess

OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent / 'maru60-luban32-coupon-upper.3mf'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == 'aac3a22c60dfaf182332e89c4818f13ba6f25a4b3ade5692944ef921464ca374'
INSTALL = Path.home() / '.cache/bambu-studio/2.8.2.61'
env = os.environ.copy()
env['LD_LIBRARY_PATH'] = f'{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin'
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
command = [
    'xvfb-run', '-a', str(INSTALL / 'squashfs-root/bin/bambu-studio'),
    '--datadir', str(Path.home() / '.cache/maru60-blue-upper-infill5-20261117-slicer'),
    '--load-settings', f'{OUT}/machine.json;{OUT}/process-coupon-infill5.json',
    '--load-filaments', str(OUT / 'filament-blue-pla.json'),
    '--arrange', '1', '--orient', '0', '--slice', '0', '--outputdir', str(OUT),
    '--export-3mf', 'maru60-luban32-upper-no-lip-blue-pla-infill5.gcode.3mf', str(SOURCE),
]
with (OUT / 'slice.log').open('w') as log:
    process = subprocess.run(command, env=env, cwd=OUT, stdout=log, stderr=subprocess.STDOUT)
(OUT / 'command.json').write_text(json.dumps({'argv': command, 'returncode': process.returncode}, indent=2) + '\n')
print('Slicer exit:', process.returncode, flush=True)
raise SystemExit(process.returncode)
