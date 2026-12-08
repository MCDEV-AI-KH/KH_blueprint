"""建物1棟（plateau_extract.py の記録）を、外装の型でブロックの塊にする。内装は作らない。

    from voxelize import load_templates, build
    vox = build(rec)            # rec = buildings.jsonl の1行
    vox.origin  -> (x0, y0, z0)  ワールド座標の最小角
    vox.blocks  -> numpy 配列 [y, z, x]（パレット番号。0 = 触らない、1 = 空気）
    vox.palette -> ["(keep)", "minecraft:air", ...]

型の選び方は templates/facades/*.facade.json の match（用途コード・高さ・priority）。
同じ型でも建物IDから決まる乱数で themes（色違い）を選び、街が単調にならないようにする。
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import coords  # noqa: E402

DEFAULT_GROUND_TP = 3.0
MIN_H = 3


@lru_cache(maxsize=1)
def load_templates():
    ts = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((CITY / "templates/facades").glob("*.facade.json"))]
    return sorted(ts, key=lambda t: -t["match"].get("priority", 0))


def _h(*a) -> int:
    return int(hashlib.md5("|".join(map(str, a)).encode()).hexdigest()[:8], 16)


def height_of(rec) -> float:
    if rec.get("top_tp") is not None and rec.get("ground_tp") is not None:
        return max(rec["top_tp"] - rec["ground_tp"], 0)
    return rec.get("measured_h") or 6.0


def choose(rec):
    h = height_of(rec)
    u = (rec.get("usage") or "")
    for t in load_templates():
        m = t["match"]
        if "usage" in m and u not in m["usage"]:
            continue
        if h < m.get("min_h", -1) or h >= m.get("max_h", 1e9):
            continue
        return t
    return load_templates()[-1]


@lru_cache(maxsize=1)
def _chome_grp():
    p = CITY / "data/chome_plan.json"
    return {u["id"]: u.get("grp") for u in json.loads(p.read_text(encoding="utf-8"))["units"]}


def area_of(rec) -> str:
    """建物の地域（色の目標と色違いの重みを切り替える）。inland = 内陸、bay = 湾岸の住宅、shiba = 芝浦・海岸のオフィス。"""
    if rec.get("area"):
        return rec["area"]
    grp = _chome_grp().get(rec.get("chome"))
    for area, grps in coords.config()["color_mix"]["areas"].items():
        if grp in grps:
            return area
    return "inland"


def _resolve(t, theme, name):
    if isinstance(name, str) and name.startswith("@"):
        k = name[1:]
        return theme.get(k) or t["themes"]["default"][k]
    return name


@dataclass
class Vox:
    origin: tuple
    blocks: np.ndarray
    palette: list = field(default_factory=lambda: ["(keep)", "minecraft:air"])
    template: str = ""
    theme: str = ""

    def idx(self, block: str) -> int:
        try:
            return self.palette.index(block)
        except ValueError:
            self.palette.append(block)
            return len(self.palette) - 1


def _rowmap(t, H):
    """建物の高さ H（ブロック）→ 下から y ごとの (ゾーン番号, 行の文字列, 階番号)。"""
    zones = t["zones"]
    fh = lambda z: z.get("floor_h", t["floor_h"])
    bottom = [z for z in zones if not z.get("from_top") and z["floors"] != "*"]
    star = [z for z in zones if z["floors"] == "*"]
    top = [z for z in zones if z.get("from_top")]
    star = star[0] if star else zones[-1]
    need = lambda zs: sum(fh(z) * z["floors"] for z in zs)
    while top and need(bottom) + need(top) + fh(star) > H:   # 低い建物は頂部から省く
        top = top[:-1]
    while bottom and need(bottom) + need(top) > H:
        bottom = bottom[:-1]
    seq = []
    for z in bottom:
        seq += [(zones.index(z), z, k) for _ in range(z["floors"]) for k in range(fh(z))]
    mid = H - len(seq) - need(top)
    f = fh(star)
    seq += [(zones.index(star), star, k % f) for k in range(mid)]
    for z in reversed(top):
        seq += [(zones.index(z), z, k) for _ in range(z["floors"]) for k in range(fh(z))]
    out, floor = [], 0
    for i, (zi, z, k) in enumerate(seq):
        if i and k == 0:
            floor += 1
        out.append((zi, z["rows"][fh(z) - 1 - k], floor))
    return out


def _shift(a, dz, dx, fill):
    o = np.full_like(a, fill)
    nz, nx = a.shape
    o[max(dz, 0):nz + min(dz, 0), max(dx, 0):nx + min(dx, 0)] = a[max(-dz, 0):nz + min(-dz, 0), max(-dx, 0):nx + min(-dx, 0)]
    return o


DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 北・南・西・東 (dz, dx)


def build(rec, template=None, theme_name=None) -> Vox:
    import shapely
    from shapely.geometry import Polygon, MultiPolygon

    t = template or choose(rec)
    seed = rec.get("id", "")
    if not theme_name:
        tnames = sorted(t["themes"])
        w = t.get("area_weights", {}).get(area_of(rec)) or t.get("theme_weights", {})
        ws = np.cumsum([float(w.get(n, 1)) for n in tnames])
        r = (_h(seed, "theme") % 100000) / 100000 * ws[-1]
        theme_name = tnames[int(np.searchsorted(ws, r, side="right"))]
    theme = t["themes"][theme_name]

    polys = [Polygon(p["outer"], p.get("holes") or []) for p in rec["footprint"]]
    fp = MultiPolygon(polys).buffer(0) if len(polys) > 1 else polys[0].buffer(0)
    minx, minz, maxx, maxz = fp.bounds
    x0, z0 = int(np.floor(minx)), int(np.floor(minz))
    nx, nz = int(np.ceil(maxx)) - x0, int(np.ceil(maxz)) - z0
    nx, nz = max(nx, 1), max(nz, 1)
    X, Z = np.meshgrid(np.arange(nx) + x0 + 0.5, np.arange(nz) + z0 + 0.5)
    inside = shapely.contains_xy(fp, X, Z)
    if not inside.any():
        c = fp.representative_point()
        inside[min(int(c.y) - z0, nz - 1), min(int(c.x) - x0, nx - 1)] = True

    ground_tp = rec.get("ground_tp")
    ground_tp = DEFAULT_GROUND_TP if ground_tp is None else ground_tp
    gy = coords.tp_to_floor_y(ground_tp)
    # 各マスの屋根の標高
    top = np.full((nz, nx), np.nan)
    for r in rec.get("roofs") or []:
        a = np.array(r)
        if len(a) < 3:
            continue
        rp = Polygon(a[:, :2]).buffer(0.3)
        m = inside & shapely.contains_xy(rp, X, Z)
        if not m.any():
            continue
        A = np.column_stack([a[:, 0], a[:, 1], np.ones(len(a))])
        coef, *_ = np.linalg.lstsq(A, a[:, 2], rcond=None)
        hh = np.clip(coef[0] * X + coef[1] * Z + coef[2], a[:, 2].min(), a[:, 2].max())
        top = np.where(m, np.fmax(top, hh), top)
    default_top = ground_tp + max(height_of(rec), MIN_H)
    top = np.where(np.isnan(top), default_top, top)
    hcell = np.where(inside, np.maximum(np.round(top - ground_tp), MIN_H), 0).astype(int)  # ブロック数
    H = int(hcell.max())
    ph = t.get("parapet", {}).get("h", 0) or 0
    extra = ph + 3  # パラペットと屋上の設備
    vox = Vox((x0, gy, z0), np.zeros((H + extra, nz, nx), np.uint16), template=t["meta"]["id"], theme=theme_name)
    AIR = 1
    # 色違いが "char:X" で文字ごと差し替えることがある（例: 湾岸の白い枠のタワーは上の行を白い床の縁にする）
    pal = {c: dict(theme.get("char:" + c, v)) for c, v in t["palette"].items()}
    pal = {c: dict(v, block=_resolve(t, theme, v["block"])) for c, v in pal.items()}
    corner_b = vox.idx(_resolve(t, theme, t.get("corner"))) if t.get("corner") else None
    lit_b = vox.idx(t["interior"]["lit"]); dark_b = vox.idx(t["interior"]["dark"])
    ratio = t["interior"]["lit_ratio"]
    roof_b = vox.idx(_resolve(t, theme, t["roof"]))
    par_b = vox.idx(_resolve(t, theme, t["parapet"]["block"])) if ph else None
    chars = sorted(pal)
    cidx = {c: vox.idx(pal[c]["block"]) for c in chars}
    rec_flag = np.array([pal[c].get("recess", False) for c in chars] + [False])
    win_flag = np.array([pal[c].get("window", False) for c in chars] + [False])
    cblk = np.array([cidx[c] for c in chars] + [AIR])
    rows = _rowmap(t, H)
    sint = _h(seed, "lights") & 0x7FFFFFFF
    bay = t["bay"]
    gx = np.broadcast_to(np.arange(nx)[None, :] + x0, (nz, nx)).astype(np.int64)
    gz = np.broadcast_to(np.arange(nz)[:, None] + z0, (nz, nx)).astype(np.int64)
    for y in range(H):
        zi, row, floor = rows[y]
        solid = hcell > y
        if not solid.any():
            continue
        out = [~_shift(solid, dz, dx, False) for dz, dx in DIRS]
        ns, ew = out[0] | out[1], out[2] | out[3]
        d1 = solid & (ns | ew)
        corner = d1 & ns & ew
        u = np.where(ns, gx, gz) % bay
        rowc = np.array([chars.index(ch) for ch in row])
        c1 = np.where(d1, rowc[u], -1)
        # 1つ内側・2つ内側へ文字を伝える
        def inward(prev, mask):
            o = np.full(prev.shape, -1)
            for dz, dx in DIRS:
                s = _shift(prev, dz, dx, -1)
                o = np.where((o < 0) & (s >= 0), s, o)
            return np.where(mask, o, -1)
        d2 = solid & ~d1 & np.logical_or.reduce([_shift(d1, dz, dx, False) for dz, dx in DIRS])
        c2 = inward(c1, d2)
        d3 = solid & ~d1 & ~d2 & np.logical_or.reduce([_shift(d2, dz, dx, False) for dz, dx in DIRS])
        c3 = inward(c2, d3)
        lay = np.where(solid, AIR, 0).astype(np.uint16)
        hv = ((gx // 3) * 73856093 ^ (gz // 3) * 19349663 ^ (floor + 1) * 83492791 ^ sint) & 0x7FFFFFFF
        lit = (hv * 2654435761 % 4294967296) % 1000 < ratio * 1000
        light = np.where(lit, lit_b, dark_b)
        # 1層目
        k1 = np.where(c1 >= 0, c1, len(chars))
        lay = np.where(d1, np.where(rec_flag[k1], AIR, cblk[k1]), lay)
        if corner_b is not None and zi == [i for i, z in enumerate(t["zones"]) if z["floors"] == "*"][0]:
            lay = np.where(corner, corner_b, lay)
        # 2層目
        k2 = np.where(c2 >= 0, c2, len(chars))
        lay = np.where(d2 & rec_flag[k2], cblk[k2], lay)
        lay = np.where(d2 & ~rec_flag[k2] & win_flag[k2], light, lay)
        # 3層目（凹ませた窓の奥の明かり）
        k3 = np.where(c3 >= 0, c3, len(chars))
        lay = np.where(d3 & rec_flag[k3] & win_flag[k3], light, lay)
        # 屋根（このマスの一番上）
        roof = solid & (hcell == y + 1) & ~d1
        lay = np.where(roof, roof_b, lay)
        vox.blocks[y] = lay
        # パラペット（この高さで屋根になる外周）
        if ph:
            edge_top = d1 & (hcell == y + 1)
            for k in range(1, ph + 1):
                vox.blocks[y + k] = np.where(edge_top, par_b, vox.blocks[y + k])
    _roof_items(vox, t, hcell, H, seed)
    return vox


def _roof_items(vox, t, hcell, H, seed):
    kind = t.get("roof_items")
    if not kind:
        return
    topmask = hcell == H
    # 外周から3マス以上内側
    m = topmask.copy()
    for _ in range(3):
        m &= np.logical_and.reduce([_shift(m, dz, dx, False) for dz, dx in DIRS])
    zs, xs = np.nonzero(m)
    if len(zs) == 0:
        return
    n = 1 if kind == "small" else max(1, min(6, len(zs) // 150))
    b1, b2 = vox.idx("minecraft:light_gray_concrete"), vox.idx("minecraft:iron_block")
    for i in range(n):
        j = _h(seed, "roof", i) % len(zs)
        cz, cx = zs[j], xs[j]
        w = 2 if kind == "small" else 3
        for dz in range(w):
            for dx in range(w):
                if 0 <= cz + dz < m.shape[0] and 0 <= cx + dx < m.shape[1] and m[cz + dz, cx + dx]:
                    vox.blocks[H, cz + dz, cx + dx] = b1
                    vox.blocks[H + 1, cz + dz, cx + dx] = b2 if kind != "small" else b1
