"""Reslice the unchanged mating coupon in white PLA at 5% infill; never contact a printer."""
import json
import os
from pathlib import Path
import resource
import subprocess

OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent
BASE = SOURCE / 'slicing'
INSTALL = Path.home() / '.cache/bambu-studio/2.8.2.61'
env = os.environ.copy()
env['LD_LIBRARY_PATH'] = f'{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin'
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
command = [
    'xvfb-run', '-a', str(INSTALL / 'squashfs-root/bin/bambu-studio'),
    '--datadir', str(Path.home() / '.cache/maru60-coupon-pla-infill5-slicer'),
    '--load-settings', f'{BASE}/machine.json;{OUT}/process-coupon-infill5.json',
    '--load-filaments', str(OUT / 'filament-white-pla.json'),
    '--arrange', '1', '--orient', '0',
    '--slice', '0', '--outputdir', str(OUT),
    '--export-3mf', 'maru60-luban32-coupon-white-pla-infill5.gcode.3mf',
    str(SOURCE / 'maru60-luban32-coupon-pair.3mf'),
]
with (OUT / 'slice.log').open('w') as log:
    process = subprocess.run(command, env=env, cwd=OUT, stdout=log, stderr=subprocess.STDOUT)
(OUT / 'command.json').write_text(json.dumps({'argv': command, 'returncode': process.returncode}, indent=2) + '\n')
print('Slicer exit:', process.returncode, flush=True)
raise SystemExit(process.returncode)
