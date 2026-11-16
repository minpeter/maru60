"""Add Korean dimensions using camera-projected CAD coordinates."""
from pathlib import Path
import json
import math
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
BG = '#f3f5f8'
INK = '#16263a'
MUTED = '#5b6a7c'
BLUE = '#156098'
ORANGE = '#9b431b'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
BOLD = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'

def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size, index=1)

canvas = Image.new('RGBA', (2200, 1160), BG)
raw = Image.open(OUT / 'section-raw.png').convert('RGBA')
canvas.alpha_composite(raw, (0, 100))
d = ImageDraw.Draw(canvas)
points = json.loads((OUT / 'projection.json').read_text())
p = {name: (xy[0], xy[1]+100) for name, xy in points.items()}

def text(xy, s, size=34, color=INK, bold=False, anchor='lt'):
    d.text(xy, s, font=font(size, bold), fill=color, anchor=anchor)

def arrow(a, b, color=INK, width=4, head=11):
    d.line([a,b], fill=color, width=width)
    for end, other in [(a,b),(b,a)]:
        dx,dy = other[0]-end[0], other[1]-end[1]
        length = math.hypot(dx,dy)
        ux,uy = dx/length,dy/length
        nx,ny = -uy,ux
        d.polygon([end,(end[0]+head*ux+head*.45*nx,end[1]+head*uy+head*.45*ny),
                   (end[0]+head*ux-head*.45*nx,end[1]+head*uy-head*.45*ny)],fill=color)

def dashed(a,b,color=MUTED):
    length=math.dist(a,b)
    for s in range(0,int(length),22):
        t0,t1=s/length,min((s+12)/length,1)
        d.line([(a[0]+(b[0]-a[0])*t0,a[1]+(b[1]-a[1])*t0),
                (a[0]+(b[0]-a[0])*t1,a[1]+(b[1]-a[1])*t1)],fill=color,width=2)

text((100,55),'상·하판 결합 시 가스켓 홈 단면',62,bold=True)
text((103,145),'v7.15 상판 + Maru 하판  ·  앞쪽 가스켓 홈의 실제 CAD 절단면',31,color=MUTED)
text((1020,455),'상판',43,color=BLUE,bold=True,anchor='mm')
text((1020,790),'하판',43,color=ORANGE,bold=True,anchor='mm')

dashed(p['right_mate'],p['left_mate'])
arrow(p['total_upper'],p['total_lower'])
for k in ('upper','lower'):
    x,y=p['total_'+k]
    d.line([(x-19,y),(x+19,y)],fill=INK,width=3)
tx,ty=p['total_upper']
text((tx+39,ty+60),'4.44 mm',47,bold=True,anchor='lm')

arrow(p['parts_upper'],p['parts_mate'],color=BLUE,head=10)
arrow(p['parts_mate'],p['parts_lower'],color=ORANGE,head=7)
px,py=p['parts_upper']
text((px-25,py+45),'3.39',34,color=BLUE,bold=True,anchor='rm')
lx,ly=p['parts_lower']
segment_y=(p['parts_mate'][1]+ly)/2
d.line([(lx-8,segment_y),(lx-65,ly+48),(lx-148,ly+48)],fill=ORANGE,width=3)
text((lx-158,ly+48),'1.05',34,color=ORANGE,bold=True,anchor='rm')

sx,sy=p['shoulder_mate']
d.ellipse((sx-5,sy-5,sx+5,sy+5),fill=INK)
d.line([(sx,sy),(sx-100,sy+115),(sx-100,sy+170)],fill=INK,width=3)
text((sx-100,sy+185),'결합면',32,bold=True,anchor='mt')

d.line([(100,960),(2100,960)],fill='#d3dbe3',width=2)
text((100,990),'3.39 + 1.05 = 4.44 mm',44,bold=True)
text((100,1062),'보강판·가스켓을 생략해 홈을 표시했습니다. 두 케이스는 완전히 밀착된 위치입니다.',30,color=MUTED)
canvas.convert('RGB').save(OUT / 'gasket-seat-section.png')

html = '''<!doctype html><html lang="ko"><meta charset="utf-8">
<style>
img{display:block;width:100%;height:auto;border-radius:var(--radius)}
p{font:13px/1.6 var(--font-sans);color:var(--muted-foreground);margin:10px 0 0}
</style>
<img src="PATH" alt="실제 CAD 단면: 파란 상판과 주황 하판의 가스켓 접촉면 사이 4.44 mm. 결합면 위 3.39 mm, 아래 1.05 mm.">
<p>파랑: 상판 · 주황: 하판 · 점선: 결합면의 연장선. CAD 설계 치수이며 출력 실측값은 아닙니다.</p>
</html>'''.replace('PATH',str(OUT / 'gasket-seat-section.png'))
(OUT / 'view.html').write_text(html)
print(OUT / 'gasket-seat-section.png')
