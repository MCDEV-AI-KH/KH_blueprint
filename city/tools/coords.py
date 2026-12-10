"""座標の変換（緯度経度・平面直角IX系・ワールド座標・標高→Y）。

設定は city/config/world.json。コマンドとしても使える:

    python city/tools/coords.py 35.6255 139.7755          # 緯度 経度 → ワールド X Z
    python city/tools/coords.py --tp 3.5                   # 標高 3.5m の地面の一番上のブロック Y
    python city/tools/coords.py --world 1930 3659          # ワールド X Z → 緯度 経度
"""
from __future__ import annotations

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]
CONFIG = CITY / "config" / "world.json"


@lru_cache(maxsize=1)
def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def _transformer(src: int, dst: int):
    from pyproj import Transformer
    return Transformer.from_crs(src, dst, always_xy=True)


def _o():
    c = config()["crs"]
    return c["origin_x_m"], c["origin_y_m"]


# ---- 平面直角 ⇄ ワールド -------------------------------------------------
def plane_to_world(e, n):
    """平面直角IX系 (E, N)[m] → ワールド (x, z)（実数）。numpy 配列も可。"""
    x0, y0 = _o()
    return e - x0, y0 - n


def world_to_plane(x, z):
    x0, y0 = _o()
    return x + x0, y0 - z


# ---- 緯度経度（JGD2011 = EPSG:6668/6697, WGS84 とは実用上同じ） --------------
def lonlat_to_world(lon, lat):
    e, n = _transformer(6668, config()["crs"]["epsg"]).transform(lon, lat)
    return plane_to_world(e, n)


def world_to_lonlat(x, z):
    e, n = world_to_plane(x, z)
    return _transformer(config()["crs"]["epsg"], 6668).transform(e, n)


# ---- 高さ ------------------------------------------------------------------
def tp_to_top_y(h_m: float) -> int:
    """標高 h[m]（T.P.）の面の、一番上のブロックの Y。例: 0m → -43（水面のブロック）。"""
    return config()["terrain"]["tp0_y"] - 1 + int(round(h_m))


def tp_to_floor_y(h_m: float) -> int:
    """標高 h[m] に立つときの足もとの Y（= 一番上のブロックの1つ上）。"""
    return tp_to_top_y(h_m) + 1


def y_to_tp(y: int) -> float:
    """ブロック Y の下面の標高[m]。"""
    return float(y - config()["terrain"]["tp0_y"])


# ---- リージョン・チャンク ------------------------------------------------------
def block_to_chunk(x: int, z: int):
    return x >> 4, z >> 4


def block_to_region(x: int, z: int):
    return x >> 9, z >> 9


def region_name(x: int, z: int) -> str:
    rx, rz = block_to_region(int(math.floor(x)), int(math.floor(z)))
    return f"r.{rx}.{rz}.mca"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lat", nargs="?", type=float)
    ap.add_argument("lon", nargs="?", type=float)
    ap.add_argument("--tp", type=float, help="標高[m] → 一番上のブロックの Y")
    ap.add_argument("--world", nargs=2, type=float, metavar=("X", "Z"), help="ワールド X Z → 緯度経度")
    a = ap.parse_args()
    if a.tp is not None:
        print(f"T.P.{a.tp}m → 一番上のブロック Y={tp_to_top_y(a.tp)}（立つ高さ Y={tp_to_floor_y(a.tp)}）")
    if a.world:
        lon, lat = world_to_lonlat(*a.world)
        print(f"ワールド X={a.world[0]:.0f} Z={a.world[1]:.0f} → 緯度 {lat:.6f} 経度 {lon:.6f}")
    if a.lat is not None and a.lon is not None:
        x, z = lonlat_to_world(a.lon, a.lat)
        print(f"緯度 {a.lat} 経度 {a.lon} → ワールド X={x:.1f} Z={z:.1f}（{region_name(x, z)}）")


if __name__ == "__main__":
    main()
