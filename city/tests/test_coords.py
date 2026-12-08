"""座標の検算。python -m pytest city/tests か python city/tests/test_coords.py で動く。"""
import json
import sys
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import coords  # noqa: E402


def test_origin_roundtrip():
    lon, lat = coords.world_to_lonlat(0, 0)
    x, z = coords.lonlat_to_world(lon, lat)
    assert abs(x) < 0.01 and abs(z) < 0.01


def test_axes():
    # 東へ行くと +X、南へ行くと +Z
    x1, z1 = coords.lonlat_to_world(139.75, 35.65)
    x2, z2 = coords.lonlat_to_world(139.76, 35.64)
    assert x2 > x1 and z2 > z1


def test_heights():
    assert coords.tp_to_top_y(0) == -43      # 水面のブロック
    assert coords.tp_to_floor_y(0) == -42
    assert coords.tp_to_top_y(3) == -40
    assert coords.y_to_tp(-42) == 0


def test_matches_chome_plan():
    """chome_plan.json（計画スレッドが作った）の範囲と、境界ポリゴンの変換結果が合う。"""
    from shapely.geometry import shape
    plan = {u["id"]: u for u in json.loads((CITY / "data/chome_plan.json").read_text(encoding="utf-8"))["units"]}
    gj = json.loads((CITY / "data/chome_boundaries_wgs84.geojson").read_text(encoding="utf-8"))
    for f in gj["features"][:40]:
        u = plan[f["properties"]["id"]]
        c = shape(f["geometry"]).representative_point()
        x, z = coords.lonlat_to_world(c.x, c.y)
        b = u["bb"]
        assert b[0] - 3 <= x <= b[2] + 3 and b[1] - 3 <= z <= b[3] + 3, (u["name"], x, z, b)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
