"""Similarity-aligned photo comparison; deliberately no mm metrology."""
from pathlib import Path
import math
import json
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font = ImageFont.truetype(FONT, 28)
small = ImageFont.truetype(FONT, 22)
title = ImageFont.truetype(FONT, 32)

# Manually selected visible bottom edge of the metal catch base, on 1200x1600
# downsampled originals. Align only rotation/translation/uniform image scale.
# These are display landmarks, not a calibrated plane or physical measurements.
landmarks = {
    876: {'left': [91, 833], 'right': [995, 747]},
    872: {'left': [286, 818], 'right': [968, 824]},
}
def align(n):
    im = Image.open(OUT/'originals'/f'IMG_{n:04d}.jpg')
    im.thumbnail((1200,1600))
    a,b = landmarks[n]['left'],landmarks[n]['right']
    dx,dy = b[0]-a[0],b[1]-a[1]
    length = math.hypot(dx,dy); c,s=dx/length,dy/length
    scale=570/length
    # Source a maps to (55,355), source b to (625,355).
    coeff=(c/scale,-s/scale,a[0]-(c*55-s*355)/scale,
           s/scale,c/scale,a[1]-(s*55+c*355)/scale)
    result=im.transform((680,465),Image.Transform.AFFINE,coeff,Image.Resampling.BICUBIC)
    def point(x,y):
        u,v=x-a[0],y-a[1]
        return (55+scale*(c*u+s*v),355+scale*(-s*u+c*v))
    return result,point

canvas=Image.new('RGB',(1440,1230),'#f2f4f7');d=ImageDraw.Draw(canvas)
d.text((24,14),'같은 하판 분할선이 보이는 두 조합의 볼캐치',font=title,fill='#172238')
d.text((24,62),'아래 금속판의 길이·기울기만 맞춤 · 원근/깊이 보정이나 mm 측정은 하지 않음',font=small,fill='#43536a')
for i,n in enumerate([876,872]):
    x=20+i*720;y=174
    im,point=align(n);canvas.paste(im,(x,y))
    label='정품 투명 상판 + 출력 하판' if n==876 else '출력 상판 + 출력 하판'
    d.text((x+4,105),label,font=font,fill='#172238')
    d.text((x+4,143),f'IMG_{n:04d} · '+('잘 닫힘' if n==876 else '덜 닫히거나 뜸')+' — 사용자 보고',font=small,fill='#43536a')
    if n==872:
        # A: projected space below tongue. B: gap above right barrel.
        for tag,src in [('A',(622,775)),('B',(755,636))]:
            px,py=point(*src);px+=x;py+=y
            d.ellipse((px-29,py-17,px+29,py+17),outline='#ffbf47',width=4)
            d.text((px+34,py-25),tag,font=font,fill='#ffbf47',stroke_width=1,stroke_fill='#172238')
    d.line((x+55,y+355,x+625,y+355),fill='#37b6e6',width=2)
d.text((24,656),'A · 걸쇠 끝 아래   B · 금속판과 볼캐치 위쪽에 보이는 간격',font=font,fill='#172238')
d.text((24,699),'두 조합 모두 내부 부품 장착 상태. 가스켓 압축·내부 간섭과 숨은 벽 접촉 모두 가능.',font=small,fill='#43536a')

# Independent close-up of the printed strike's uneven-looking mounting edge.
im=Image.open(OUT/'originals'/'IMG_0873.jpg');im.thumbnail((1200,1600))
im=im.crop((300,500,930,860)).resize((700,400),Image.Resampling.LANCZOS)
canvas.paste(im,(20,786))
d.rounded_rectangle((330,844,540,875),radius=7,outline='#ffbf47',width=4)
d.text((750,790),'C · 걸쇠 장착부 주변의 요철',font=font,fill='#172238')
d.text((750,839),'IMG_0873 · 출력 상판 + 출력 하판',font=small,fill='#43536a')
lines=['금속판 위 경계가 고르지 않아 보임.','장착면 요철·들뜸은 확인할 후보지만,','이 사진만으로 금속판 휨이나','인서트 돌출을 확정하지는 않음.','','분할선은 정품 상판 조합에도 존재해','분할선 자체만을 원인으로 삼기 어려움.']
for j,line in enumerate(lines): d.text((750,888+j*37),line,font=small,fill='#43536a')
canvas.save(OUT/'detailed-comparison.png')
(OUT/'photo-comparison-method.json').write_text(json.dumps({
    'method':'2D similarity transform from manual catch-base endpoints; NOT perspective rectification',
    'reference_image_max_size':[1200,1600],
    'landmarks':landmarks,
    'physical_gap_measurements':None,
    'limits':['unknown camera pose','unknown applied force','not all metal surfaces coplanar','hidden contact faces not visible'],
},indent=2)+'\n')

html='''<!doctype html><html lang="ko"><meta charset="utf-8"><style>
body{margin:0;color:var(--foreground);font-family:var(--font-sans)}
img{display:block;width:100%;height:auto;border-radius:var(--radius)}
p{font-size:13px;line-height:1.6;color:var(--muted-foreground);margin:10px 0}
.probe{margin-top:16px;padding:16px;background:var(--card);border-radius:var(--radius)}
.probe strong{display:block;margin-bottom:10px}.line{display:grid;grid-template-columns:180px 1fr 65px;gap:10px;align-items:center;margin:10px 0;font-size:13px}
.track{height:12px;background:var(--secondary);border-radius:4px;overflow:hidden}.bar{height:100%;background:var(--chart-1)}
.sub{font-size:12px;color:var(--muted-foreground);line-height:1.5}
@media(max-width:500px){.line{grid-template-columns:140px 1fr 55px;font-size:12px}}
</style><img src="'''+str(OUT/'detailed-comparison.png')+'''" alt="정품 상판 조합과 출력 상판 조합의 볼캐치 비교">
<div class="probe"><strong>수평 방향의 명목 여유 비교 · CAD 기준</strong>
<div class="line"><span>하우징 직선 외곽 / 한쪽</span><div class="track"><div class="bar" style="width:87.5%"></div></div><span>0.35 mm</span></div>
<div class="line"><span>볼캐치 포켓 바깥벽 쪽</span><div class="track"><div class="bar" style="width:67.5%;background:var(--chart-2)"></div></div><span>약 0.27</span></div>
<div class="sub">정중앙의 명목 외형을 기준으로 한 여유. 실제 출력물의 측정값이 아닙니다. 보관된 v7.15 메시에서 단순화한 볼캐치 게이지를 바깥벽 쪽으로 0.30 mm 옮기면 네 위치 모두 간섭합니다. 실제 금속의 곡면·장착 상태는 별도 확인이 필요합니다.</div></div>
<p>사용자 후속 확인: 두 조합 모두 기판·보강판·가스켓이 들어 있었습니다. 사진으로 확인된 접촉 지점은 아직 없으며, 포켓 간섭을 단독 1순위로 두지 않습니다. 가스켓 압축·내부 간섭의 영향을 먼저 분리해야 합니다.</p></html>'''
(OUT/'detailed-view.html').write_text(html)
print('Wrote comparison PNG, method JSON, and HTML.')
