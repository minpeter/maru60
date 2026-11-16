"""Draw the actual before/after coupon section at equal horizontal/vertical scale."""
import json
from pathlib import Path

from shapely.geometry import Polygon
import trimesh

OUT = Path(__file__).resolve().parent


def profile(path):
    data = json.loads(path.read_text())
    part = next(p for p in data['parts'] if p['name'] == 'upper')
    mesh = trimesh.Trimesh(vertices=part['vertices'], faces=part['faces'], process=False)
    section = mesh.section(plane_origin=[data['center'][0], 0, 0], plane_normal=[1, 0, 0])
    return Polygon(max(section.discrete, key=len)[:, 1:]).simplify(1e-6)


old = profile(OUT.parent / 'luban32-fit-coupon-20261115/geometry.json')
new = profile(OUT / 'geometry.json')
removed = old.difference(new)
assert new.difference(old).area < 1e-5


def polygon(poly, color, stroke):
    points = ' '.join(f'{105+(y-82)*61:.3f},{385-(z-3.5)*61:.3f}' for y, z in poly.exterior.coords)
    return f'<polygon points="{points}" fill="{color}" stroke="{stroke}" stroke-width="2"/>'


svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 460" role="img" aria-label="수정 단면: 주황색 턱이 제거되어 받침면이 내부로 이어짐">
<style>text{{font-family:Arial,'Noto Sans CJK KR',sans-serif;fill:#223144}}.label{{font-size:19px}}.small{{font-size:15px;fill:#536175}}</style>
<rect width="900" height="460" fill="#f1f4f7"/>
<defs><clipPath id="cut"><rect x="55" y="75" width="770" height="310"/></clipPath></defs>
<text x="35" y="35" class="label">수정 후 중앙 단면 · 주황색은 제거된 부분</text>
<text x="35" y="58" class="small">실제 쿠폰 메시에서 절단 · 가로·세로 같은 축척 · 단위 mm</text>
<g clip-path="url(#cut)">{polygon(new, '#d6dee7', '#637589')}{polygon(removed, '#ffd5ad', '#d27019')}
<path d="M166.3294 293.5H667.42" stroke="#176ba0" stroke-width="5"/></g>
<text x="94" y="105" class="label">외벽</text>
<text x="300" y="263" class="label">금속 받침면이 안쪽 끝까지 이어짐</text>
<text x="570" y="165" class="label">높이 1.30 mm 턱 제거</text>
<path d="M630 180L646.6 207.2" stroke="#b95005" stroke-width="2"/>
<text x="35" y="424" class="small">포켓 양끝의 지지부는 남기고 금속이 들어가는 안쪽 턱을 열었어.</text>
</svg>'''
(OUT / 'section-change.svg').write_text(svg)
print('Removed section area:', removed.area)
