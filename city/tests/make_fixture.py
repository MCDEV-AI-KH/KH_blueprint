"""テスト用の CityGML（PLATEAU と同じ形の、自作の架空の建物 8 棟）を作る。

本物の PLATEAU はクラウド環境から取れないので、読み取り→変換→書き込みの流れをこれで確かめる。
置き場所は海の上の試験区画（ワールド X 3000〜3330, Z 5000〜5200）。実在の建物ではない。

    python city/tests/make_fixture.py   → city/tests/fixtures/sample_bldg.gml
"""
import sys
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import coords  # noqa: E402

G = 4.0  # 地面の標高
# (id, usage, 外形 [x,z]（時計回りでも反時計回りでもよい）, 高さ, LOD2 の段 [(外形, 高さ)])
B = [
    ("t_office_tower", "401", [(3000, 5000), (3044, 5000), (3044, 5034), (3000, 5034)], 170,
     [([(3000, 5000), (3044, 5000), (3044, 5014), (3000, 5014)], 140), ([(3000, 5014), (3044, 5014), (3044, 5034), (3000, 5034)], 170)]),
    ("t_res_tower", "412", [(3070, 5000), (3102, 5000), (3102, 5010), (3112, 5010), (3112, 5032), (3070, 5032)], 120, None),
    ("t_office_mid", "401", [(3130, 5000), (3170, 5000), (3170, 5026), (3130, 5026)], 45, None),
    ("t_apartment", "412", [(3190, 5000), (3236, 5000), (3236, 5016), (3190, 5016)], 28, None),
    ("t_shop", "402", [(3250, 5000), (3264, 5000), (3264, 5012), (3250, 5012)], 13, None),
    ("t_warehouse", "431", [(3000, 5070), (3066, 5070), (3066, 5114), (3000, 5114)], 18, None),
    ("t_house", "411", [(3090, 5070), (3099, 5070), (3099, 5079), (3090, 5079)], 7, None),
    ("t_unknown", None, [(3120, 5070), (3150, 5060), (3160, 5090), (3130, 5100)], 16, None),
]


def ll(x, z, h):
    lon, lat = coords.world_to_lonlat(x, z)
    return f"{lat:.9f} {lon:.9f} {h:.2f}"


def ring(pts, h):
    pts = list(pts) + [pts[0]]
    return "<gml:Polygon><gml:exterior><gml:LinearRing><gml:posList>" + " ".join(ll(x, z, h) for x, z in pts) + \
        "</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon>"


def wall(a, b, h0, h1):
    (x1, z1), (x2, z2) = a, b
    return "<gml:Polygon><gml:exterior><gml:LinearRing><gml:posList>" + " ".join(
        [ll(x1, z1, h0), ll(x2, z2, h0), ll(x2, z2, h1), ll(x1, z1, h1), ll(x1, z1, h0)]) + \
        "</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon>"


def solid(pts, h0, h1):
    s = [ring(pts, h0), ring(pts[::-1], h1)] + [wall(pts[i], pts[(i + 1) % len(pts)], h0, h1) for i in range(len(pts))]
    return "<gml:Solid><gml:exterior><gml:CompositeSurface>" + "".join(
        f"<gml:surfaceMember>{p}</gml:surfaceMember>" for p in s) + "</gml:CompositeSurface></gml:exterior></gml:Solid>"


out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<core:CityModel xmlns:core="http://www.opengis.net/citygml/2.0" xmlns:bldg="http://www.opengis.net/citygml/building/2.0" xmlns:gml="http://www.opengis.net/gml">']
for bid, use, pts, h, steps in B:
    out.append(f'<core:cityObjectMember><bldg:Building gml:id="{bid}">')
    if use:
        out.append(f'<bldg:usage codeSpace="../../codelists/Building_usage.xml">{use}</bldg:usage>')
    out.append(f'<bldg:measuredHeight uom="m">{h}</bldg:measuredHeight>')
    out.append(f'<bldg:storeysAboveGround>{int(h // 3.5)}</bldg:storeysAboveGround>')
    out.append(f'<bldg:lod1Solid>{solid(pts, G, G + h)}</bldg:lod1Solid>')
    for sp, sh in steps or []:
        out.append(f'<bldg:boundedBy><bldg:RoofSurface><bldg:lod2MultiSurface><gml:MultiSurface><gml:surfaceMember>{ring(sp, G + sh)}</gml:surfaceMember></gml:MultiSurface></bldg:lod2MultiSurface></bldg:RoofSurface></bldg:boundedBy>')
    out.append('</bldg:Building></core:cityObjectMember>')
out.append('</core:CityModel>')
p = CITY / "tests/fixtures/sample_bldg.gml"
p.write_text("\n".join(out), encoding="utf-8", newline="\n")  # Windows でも LF（git の差分を出さない）
print(p)
