"""PLATEAU の CityGML（bldg）から、建物ごとの形と属性を取り出す。

出力: data/plateau/buildings.jsonl（1行1棟）と stats/chome_buildings.csv（丁目ごとの集計）

    python city/tools/plateau_extract.py                          # manifest.json の全ファイル
    python city/tools/plateau_extract.py path/to/a.gml ...        # ファイルを指定

1棟の記録:
  id, chome（丁目ID。範囲外は null）, name, usage, cls, storeys, storeys_below,
  measured_h（m）, ground_tp / top_tp（標高 m）, lod（持っている最大 LOD）,
  footprint: ワールド座標 [x, z] の外周リング（穴は holes）, roofs: LOD2 の屋根面 [[x, z, 標高], ...] の配列
"""
from __future__ import annotations

import csv
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import coords  # noqa: E402

NS = {
    "gml": "http://www.opengis.net/gml",
    "bldg": "http://www.opengis.net/citygml/building/2.0",
    "core": "http://www.opengis.net/citygml/2.0",
}
B = "{%s}" % NS["bldg"]
G = "{%s}" % NS["gml"]


def _poslist(el):
    """gml:posList / gml:pos → [(lat, lon, h), ...]（EPSG:6697 は 緯度・経度・標高 の順）"""
    pl = el.find(".//gml:posList", NS)
    if pl is not None:
        v = list(map(float, pl.text.split()))
    else:
        v = [float(t) for p in el.findall(".//gml:pos", NS) for t in p.text.split()]
    return [tuple(v[i:i + 3]) for i in range(0, len(v) - 2, 3)]


def _polygons(el):
    """要素の下の gml:Polygon を (外周, [穴]) の配列で返す。座標は (lat, lon, h)。"""
    out = []
    for p in el.iter(G + "Polygon"):
        ext = p.find("gml:exterior", NS)
        if ext is None:
            continue
        holes = [_poslist(i) for i in p.findall("gml:interior", NS)]
        out.append((_poslist(ext), holes))
    return out


def _to_world(ring):
    import numpy as np
    a = np.array(ring)
    x, z = coords.lonlat_to_world(a[:, 1], a[:, 0])
    return [[round(float(px), 2), round(float(pz), 2)] for px, pz in zip(x, z)]


def _text(el, path):
    t = el.find(path, NS)
    return t.text.strip() if t is not None and t.text else None


def _num(s):
    try:
        v = float(s)
        # PLATEAU は「不明」を 9999（や -9999）で書く。階数 9999 を本物と数えないよう None にする
        return None if abs(v) >= 9999 else v
    except (TypeError, ValueError):
        return None


def parse_building(b):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    parts = [b] + b.findall(".//bldg:BuildingPart", NS)
    zs, foot, roofs, lod = [], [], [], 0
    for p in parts:
        s1 = p.find("bldg:lod1Solid", NS)
        if s1 is not None:
            lod = max(lod, 1)
            polys = _polygons(s1)
            pz = [pt[2] for r, _ in polys for pt in r]
            if pz:
                zs += pz
                zmin = min(pz)
                for r, h in polys:  # 底面 = 全頂点が最低の高さにある面
                    if all(abs(pt[2] - zmin) < 0.05 for pt in r):
                        foot.append(Polygon(_to_world(r), [_to_world(x) for x in h]).buffer(0))
        f0 = p.find("bldg:lod0FootPrint", NS)
        if f0 is None:
            f0 = p.find("bldg:lod0RoofEdge", NS)
        if not foot and f0 is not None:
            foot += [Polygon(_to_world(r), [_to_world(x) for x in h]).buffer(0) for r, h in _polygons(f0)]
        for rs in p.findall("bldg:boundedBy/bldg:RoofSurface", NS):
            lod = max(lod, 2)
            for r, _ in _polygons(rs):
                w = _to_world(r)
                roofs.append([[x, z, round(pt[2], 2)] for (x, z), pt in zip(w, r)])
        if p.find("bldg:lod2Solid", NS) is not None:
            lod = max(lod, 2)
    if not foot:
        return None
    fp = unary_union(foot)
    mh = _num(_text(b, "bldg:measuredHeight"))
    ground = min(zs) if zs else None
    top = max(zs) if zs else None
    if roofs:
        top = max(top or -1e9, max(pt[2] for r in roofs for pt in r))
    geoms = list(getattr(fp, "geoms", [fp]))
    return {
        "id": b.get(G + "id"),
        "name": _text(b, "gml:name"),
        "usage": _text(b, "bldg:usage"),
        "cls": _text(b, "bldg:class"),
        "storeys": _num(_text(b, "bldg:storeysAboveGround")),
        "storeys_below": _num(_text(b, "bldg:storeysBelowGround")),
        "measured_h": mh,
        "ground_tp": round(ground, 2) if ground is not None else None,
        "top_tp": round(top, 2) if top is not None else None,
        "lod": lod,
        "area_m2": round(fp.area, 1),
        "footprint": [{"outer": [list(map(lambda v: round(v, 2), c)) for c in g.exterior.coords],
                       "holes": [[list(map(lambda v: round(v, 2), c)) for c in i.coords] for i in g.interiors]}
                      for g in geoms],
        "roofs": roofs,
    }


def iter_buildings(path):
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == B + "Building":
            rec = parse_building(el)
            el.clear()
            if rec:
                yield rec


class ChomeIndex:
    def __init__(self):
        from shapely.geometry import shape
        from shapely.strtree import STRtree
        from shapely import transform
        gj = json.loads((CITY / "data/chome_boundaries_wgs84.geojson").read_text(encoding="utf-8"))
        self.props, gs = [], []
        for f in gj["features"]:
            g = transform(shape(f["geometry"]), lambda c: __import__("numpy").column_stack(
                coords.lonlat_to_world(c[:, 0], c[:, 1])))
            gs.append(g); self.props.append(f["properties"])
        self.geoms = gs
        self.tree = STRtree(gs)

    def find(self, pt):
        for i in self.tree.query(pt):
            if self.geoms[i].contains(pt):
                return self.props[i]
        return None


def main():
    from shapely.geometry import Polygon
    files = [Path(p) for p in sys.argv[1:]]
    if not files:
        mf = json.loads((CITY / "data/plateau/manifest.json").read_text(encoding="utf-8"))
        files = [CITY / r["path"] for r in mf["files"] if r.get("path")]
    idx = ChomeIndex()
    out = CITY / "data/plateau/buildings.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    stat = defaultdict(lambda: {"n": 0, "lod2": 0, "h20": 0, "maxh": 0.0, "area": 0.0})
    n = 0
    with open(out, "w", encoding="utf-8") as w:
        for f in files:
            for r in iter_buildings(f):
                if r["id"] in seen:   # メッシュの境目で重複することがある
                    continue
                seen.add(r["id"])
                pt = Polygon(r["footprint"][0]["outer"]).representative_point()
                c = idx.find(pt)
                r["chome"] = c["id"] if c else None
                w.write(json.dumps(r, ensure_ascii=False) + "\n")
                n += 1
                if c:
                    s = stat[c["id"]]
                    h = r["measured_h"] or ((r["top_tp"] or 0) - (r["ground_tp"] or 0))
                    s["n"] += 1; s["lod2"] += r["lod"] >= 2; s["area"] += r["area_m2"]
                    s["h20"] += (r["storeys"] or 0) >= 20 or h >= 60
                    s["maxh"] = max(s["maxh"], h)
    print(f"{n} 棟 → {out}")
    props = {p["id"]: p for p in idx.props}
    sp = CITY / "stats/chome_buildings.csv"
    sp.parent.mkdir(parents=True, exist_ok=True)
    with open(sp, "w", encoding="utf-8-sig", newline="") as w:
        cw = csv.writer(w)
        cw.writerow(["id", "name", "city", "cls", "grp", "ha", "days_plan", "buildings", "lod2", "over20f_or_60m", "max_height_m", "footprint_m2"])
        for i, p in props.items():
            s = stat.get(i, {"n": 0, "lod2": 0, "h20": 0, "maxh": 0, "area": 0})
            cw.writerow([i, p["name"], p["city"], p["cls"], p["grp"], p["ha"], p["days"], s["n"], s["lod2"], s["h20"], round(s["maxh"], 1), round(s["area"])])
    print("集計 →", sp)


if __name__ == "__main__":
    main()
