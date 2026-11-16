"""Mark corrected GPU renders and the archived before image at identical camera positions."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
BEFORE = OUT.parent / 'bottom-catch-screws-20261115'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font = lambda size: ImageFont.truetype(FONT, size)
INK, GREEN, RED, BLUE, ORANGE, PAPER = '#17283d', '#087745', '#cc382d', '#2366bb', '#bd6a16', '#f2f5f8'
geo = json.loads((OUT / 'geometry.json').read_text())

im = Image.open(OUT / 'overview.png').convert('RGB')
w, h = im.size
canvas = Image.new('RGB', (w, h + 160), PAPER)
canvas.paste(im, (0, 80)); d = ImageDraw.Draw(canvas)
d.text((34, 14), '수정 후 하판 전체 · 정품 볼캐치 나사 8개 중앙 정렬', font=font(42), fill=INK)
projection = json.loads((OUT / 'overview-projection.json').read_text())
for name, site in projection['sites'].items():
    for x, y in site['screws']:
        y += 80
        d.ellipse((x-10, y-10, x+10, y+10), fill=GREEN, outline='white', width=3)
    x, y = site['center']; y += 80
    d.rounded_rectangle((x-32, y+22, x+32, y+68), radius=8, fill=PAPER)
    d.text((x-22, y+23), name, font=font(30), fill=INK)
pts = projection['sites']['BL']['pocket_corners']
xs = [p[0] for p in pts]; ys = [p[1]+80 for p in pts]
d.rounded_rectangle((min(xs)-20,min(ys)-20,max(xs)+20,max(ys)+20), radius=10, outline=ORANGE, width=7)
d.text((34, h+98), 'BL 표시 부위를 아래에서 확대 · 네 곳 모두 안쪽으로 1.575 mm 이동', font=font(32), fill=INK)
canvas.save(OUT / 'overview-marked.png')

for corrected, folder in ((False, BEFORE), (True, OUT)):
    im = Image.open(folder / 'plan.png').convert('RGB')
    assert im.size == (2200, 1400), im.size
    crop_y0, crop_y1, header, footer = 350, 1080, 85, 85
    canvas = Image.new('RGB', (2200, crop_y1-crop_y0+header+footer), PAPER)
    canvas.paste(im.crop((0,crop_y0,2200,crop_y1)), (0,header))
    d = ImageDraw.Draw(canvas)
    p = json.loads((folder / 'plan-projection.json').read_text())['sites']['BL']
    offset = header-crop_y0
    shift = lambda q: (q[0],q[1]+offset)

    def label(x, y, text, color=INK, size=32):
        f = font(size); b = d.textbbox((0,0),text,font=f)
        d.rounded_rectangle((x-9,y-4,x+b[2]+9,y+b[3]+8),radius=7,fill=PAPER)
        d.text((x,y),text,font=f,fill=color)

    def line(key, color, width=4):
        d.line(tuple(map(shift,p[key])),fill=color,width=width)

    line('outer_line',ORANGE)
    if not corrected:
        line('body_centerline',BLUE)
    line('screw_centerline',GREEN if corrected else RED)
    a,b=map(shift,p['dimension_edge'])
    d.line((a,b),fill=INK,width=3)
    for x,y in (a,b): d.line((x-9,y,x+9,y),fill=INK,width=3)
    label(a[0]+22,(a[1]+b[1])/2-23,'4.000 mm' if corrected else '2.425 mm')
    row_y=shift(p['screw_centerline'][0])[1]
    ref_y=shift(p['body_centerline'][0])[1]
    out_y=shift(p['outer_line'][0])[1]
    label(950,out_y-100,'↑ 하판 바깥쪽',ORANGE,35)
    if corrected:
        old = json.loads((BEFORE/'plan-projection.json').read_text())['sites']['BL']
        (x0,old_y),(x1,_) = sorted(map(shift,old['screw_centerline']))
        for x in range(round(x0),round(x1),30):
            d.line((x,old_y,min(x+16,x1),old_y),fill=RED,width=3)
        ax=1350
        d.line((ax,old_y,ax,row_y),fill=GREEN,width=4)
        d.polygon([(ax,row_y),(ax-10,row_y-17),(ax+10,row_y-17)],fill=GREEN)
        label(1030,old_y-64,'안쪽 1.575 mm 이동',GREEN)
        label(1440,ref_y+58,'나사열 = 볼캐치 중심선',GREEN)
        title='수정 후 · 편심 0 mm'
        note='초록 실선: 현재 중심선 · 빨강 점선: 수정 전 위치 · Ø3.2 구멍 끝 → 바깥면 2.400 mm'
    else:
        label(1400,row_y-90,'나사열 · 외곽 편심 1.575 mm',RED)
        label(1450,ref_y+58,'볼캐치 중심선',BLUE)
        title='수정 전 · 외곽 편심 1.575 mm'
        note='빨강: 기존 나사열 · 파랑: 볼캐치 중심선 · Ø3.2 구멍 끝 → 바깥면 0.825 mm'
    a,b=sorted(map(shift,p['screws']));py=ref_y+145
    d.line((a[0],py,b[0],py),fill=INK,width=3)
    for x,y in (a,b):
        d.line((x,row_y+90,x,py+12),fill=INK,width=2)
        d.line((x-5,py-8,x+5,py+8),fill=INK,width=3)
    label(900,py-24,'나사 간격 25.50 mm')
    label(940,ref_y+220,'↓ 키보드 내부',BLUE,35)
    d.text((34,14),title,font=font(42),fill=INK)
    d.text((34,canvas.height-66),note,font=font(31),fill=INK)
    canvas.save(OUT / ('after-marked.png' if corrected else 'before-marked.png'))

html = '''<!doctype html><html lang="ko"><meta charset="utf-8"><style>
body{margin:0;color:var(--foreground);font-family:var(--font-sans)}
img{display:block;width:100%;height:auto;border-radius:var(--radius)}
[hidden]{display:none!important}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 9px}
button{font:inherit;font-size:13px;padding:8px 12px;color:var(--foreground);background:var(--secondary);border:1px solid var(--border);border-radius:8px;cursor:pointer}
button[aria-pressed=true]{background:var(--accent);border-color:var(--primary)}
p{font-size:13px;line-height:1.6;color:var(--muted-foreground);margin:10px 0}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}
.metric{padding:16px;background:var(--card);border-radius:var(--radius)}
.metric small{display:block;color:var(--muted-foreground);font-size:12px}.metric b{font-size:18px;font-variant-numeric:tabular-nums}
@media(max-width:450px){.metrics{grid-template-columns:1fr}.metric{display:flex;justify-content:space-between;align-items:center}.metric b{font-size:17px}}
</style>
<img src="__OUT__/overview-marked.png" alt="수정 후 하판 전체. 네 볼캐치 자리의 나사 8개를 중앙 정렬">
<div class="tabs" role="group" aria-label="수정 전후 비교">
<button data-view="after" aria-pressed="true">수정 후 · 중앙</button><button data-view="before" aria-pressed="false">수정 전 · 외곽</button><button data-view="detail" aria-pressed="false">수정 후 · 비스듬히</button>
</div>
<img data-image="after" src="__OUT__/after-marked.png" alt="수정 후 나사열이 볼캐치 중심선과 일치. 구멍 끝에서 바깥면까지 2.4 mm">
<img data-image="before" src="__OUT__/before-marked.png" alt="수정 전 나사열은 바깥쪽으로 1.575 mm 편심" hidden>
<img data-image="detail" src="__OUT__/detail.png" alt="중앙으로 옮긴 나사와 인서트의 경사 렌더" hidden>
<div class="metrics">
<div class="metric"><small>외곽 편심</small><b>1.575 → 0 mm</b></div>
<div class="metric"><small>BL 구멍 끝 → 바깥면</small><b>0.825 → 2.400 mm</b></div>
<div class="metric"><small>나사 사이 간격</small><b>25.50 mm</b></div>
</div>
<p>정품 나사열이 중앙이라는 사용자 확인을 반영했어. 네 곳 모두 나사 2개씩 안쪽으로 1.575 mm 옮겼고, 금색은 CANOT 인서트의 기준 외형이야. 전체 하판과 확대 장면은 수정된 CAD를 llm-labs GPU로 렌더링했어.</p>
<script>document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-view]').forEach(t=>t.setAttribute('aria-pressed',String(t===b)));document.querySelectorAll('[data-image]').forEach(i=>i.hidden=i.dataset.image!==b.dataset.view)});</script></html>'''
(OUT/'view.html').write_text(html.replace('__OUT__',str(OUT)))
print('Annotated before/after and wrote view.html')
