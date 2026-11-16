"""Archive the owner's photos unchanged and make observation-only callouts."""
from pathlib import Path
import hashlib
import json
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SOURCE = Path('/home/minpeter/.t3/userdata/attachments')
IDS = [
    'd6f94a1e-7a91-486b-9642-45e8c51a24fa',
    'b279b5ee-d7f0-4e94-a177-1d3298e173ec',
    'c17bfee8-c0a3-4240-ace3-50376700eaf5',
    'f72b2bce-5da7-4589-af02-3e4e1d6dad3c',
    '41e1503b-01bf-4dda-bb26-88746e3761be',
    '90454a6c-0c77-4e23-b723-33e41b1dad3e',
    'af42b701-2829-4ba5-a2e5-940f93b0771b',
    '176e0b5f-1591-431a-8d4b-b87a19c0aeb6',
    'f0d05b77-c05b-45d7-96ff-91ddde44bf96',
    'd50ac760-6972-4ac4-bcbc-0a5cb6aa87fb',
    '7235c4a4-5658-4a4f-8777-997ab2d7ff7a',
    '1d890e09-f381-41f3-ae25-f655f0ef1cd5',
]
(ROOT / 'originals').mkdir(exist_ok=True)
entries = []
for number, suffix in zip(range(880, 868, -1), IDS):
    name = f'IMG_{number:04d}.jpg'
    source_name = f'82011287-ab9d-4619-9819-ff55d09680ac-{suffix}.jpg'
    target = ROOT / 'originals' / name
    if not target.exists():
        shutil.copyfile(SOURCE / source_name, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if (SOURCE / source_name).exists():
        assert digest == hashlib.sha256((SOURCE / source_name).read_bytes()).hexdigest()
    combo = 'stock_translucent_top_printed_white_bottom' if 874 <= number <= 877 else 'printed_white_top_and_bottom'
    entries.append({'file': f'originals/{name}', 'attachment': source_name, 'sha256': digest,
                    'photo_interpretation': combo})
(ROOT / 'manifest.json').write_text(json.dumps({
    'received_date': '2026-11-15',
    'capture_date': None,
    'physical_build': None,
    'top_version': None,
    'bottom_version': None,
    'installed_pcb_plate_gaskets': 'present_in_both_combinations_user_confirmed',
    'detached_upper_visual_condition': 'appears_unwarped_user_reported_not_measured',
    'empty_printed_housing_fit': 'not_yet_reported',
    'user_reported_fit': {
        'stock_top_printed_bottom': 'closes_well',
        'printed_top_printed_bottom': 'does_not_close_fully_or_lifts',
        'printed_top_stock_bottom': 'not_yet_reported',
        'stock_top_stock_bottom': 'not_retested_in_this_exchange',
    },
    'diagnostic_status': 'possible_combined_deviations_not_top_only_diagnosis',
    'files': entries,
}, ensure_ascii=False, indent=2) + '\n')

font_path = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font = ImageFont.truetype(font_path, 29)
small = ImageFont.truetype(font_path, 23)
canvas = Image.new('RGB', (1500, 1400), '#f2f4f7')
d = ImageDraw.Draw(canvas)

def photo(name, box, position, size, mark):
    im = Image.open(ROOT / 'originals' / name).crop(box).resize(size, Image.Resampling.LANCZOS)
    canvas.paste(im, position)
    x0, y0, x1, y1 = mark
    d.rounded_rectangle((x0, y0, x1, y1), 10, outline='#ffbf47', width=5)

# Full-width context: long recessed gasket seat between the two catches.
photo('IMG_0878.jpg', (0, 410, 2000, 1200), (20, 70), (1460, 577), (430, 382, 655, 461))
d.text((24, 18), '① 볼캐치 사이의 길쭉한 홈 — 가스켓 자리', font=font, fill='#172238')
d.text((24, 652), 'IMG_0878 · 이 홈의 음영을 곧바로 조립 틈으로 해석할 수는 없음', font=small, fill='#34445b')

# Different crop scales: location callouts only, not dimensional comparison.
photo('IMG_0871.jpg', (300, 650, 1250, 1250), (20, 760), (710, 448), (350, 866, 395, 990))
photo('IMG_0876.jpg', (150, 500, 1250, 1250), (770, 760), (710, 484), (1117, 1078, 1205, 1225))
d.text((24, 710), '② 우리 상판 + 우리 하판', font=font, fill='#172238')
d.text((774, 710), '③ 투명 정품 상판 + 우리 하판', font=font, fill='#172238')
d.text((24, 1260), '사용자 확인: ② 덜 닫히거나 뜸 / ③ 잘 닫힘 · 표시는 분할선 위치이며 원인 확정이 아님', font=small, fill='#34445b')
d.text((24, 1310), '우리 상판 + 정품 하판은 아직 미확인. 사진에서 높이·간극 수치를 측정하지 않음.', font=small, fill='#34445b')
canvas.save(ROOT / 'observations.png')

html = '''<!doctype html><html lang="ko"><meta charset="utf-8">
<style>
body{margin:0;color:var(--foreground);font-family:var(--font-sans)}
img{width:100%;height:auto;display:block;border-radius:var(--radius)}
p{font-size:13px;line-height:1.6;color:var(--muted-foreground);margin:10px 0}
</style>
<img src="''' + str(ROOT / 'observations.png') + '''" alt="사진에서 확인할 가스켓 홈과 볼캐치 위아래의 분할선">
<p>두 조합 모두 기판·보강판·가스켓이 들어 있었다고 사용자가 확인했습니다. 표시한 분할선이 원인이라는 뜻은 아닙니다. 다음 분해 기회에 내부 조립체를 뺀 출력 상·하판의 닫힘을 먼저 확인합니다.</p>
</html>'''
(ROOT / 'view.html').write_text(html)
print('Archived 12 originals; hashes match. Wrote observations.png and view.html.')
