"""建物（と陸地）をワールドのリージョンファイルに直接書き込む。

    # 丁目を1つ置く（PLATEAU を取得・抽出したあと）
    python city/tools/write_world.py --world "C:/Users/<you>/AppData/Roaming/.minecraft/saves/Rinkai" --chome 102_006002

    # 自作の試験データ（city/tests/fixtures/sample_bldg.gml）を試験区画に置く
    python city/tools/write_world.py --world <ワールド> --gml city/tests/fixtures/sample_bldg.gml --land-box 2990 4990 3340 5130

手順（building-playbook.md 7 章に合わせる）:
  1. ゲームがワールドを開いていないか確かめる（session.lock と level.dat の更新時刻）
  2. 触るリージョンファイルを <ワールド>/../backup/<名前>-before-<ラベル>-<時刻>/ に退避
  3. 陸地（丁目の範囲の水を海底から地表まで埋める）→ 建物の順に書く
  4. 書いたブロックを読み戻して照合し、結果を表示
--dry-run なら書かずに、触るリージョン・チャンク数・ブロック数だけ出す。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import anvil  # noqa: E402
import coords  # noqa: E402
import voxelize  # noqa: E402
import color_mix  # noqa: E402


def region_dir(world: Path) -> Path:
    d = world / "dimensions" / "minecraft" / "overworld" / "region"   # 26.1 以降
    return d if d.exists() else world / "region"


def check_closed(world: Path, force: bool):
    ld = world / "level.dat"
    if ld.exists() and time.time() - ld.stat().st_mtime < 60 and not force:
        sys.exit("level.dat が 60 秒以内に更新されています。ゲームを閉じてから実行してください（--force で無視）")
    lock = world / "session.lock"
    if lock.exists():
        try:
            with open(lock, "r+b"):
                pass
        except OSError:
            sys.exit("session.lock が使用中です。ゲームを閉じてから実行してください")


class Edits:
    """ワールド座標の (x, y, z, ブロック) をチャンクごとに貯める。"""

    def __init__(self):
        self.by_chunk = defaultdict(list)   # (cx, cz) -> [(lx, y, lz, states)] 配列のかたまり

    def add(self, x, y, z, states):
        x = np.asarray(x); y = np.asarray(y); z = np.asarray(z); states = np.asarray(states, dtype=object)
        cx, cz = x >> 4, z >> 4
        key = cx * 1_000_003 + cz
        order = np.argsort(key, kind="stable")
        x, y, z, states, cx, cz, key = (a[order] for a in (x, y, z, states, cx, cz, key))
        cut = np.flatnonzero(np.diff(key)) + 1
        for s, e in zip(np.r_[0, cut], np.r_[cut, len(key)]):
            self.by_chunk[(int(cx[s]), int(cz[s]))].append((x[s:e] & 15, y[s:e], z[s:e] & 15, states[s:e]))

    def regions(self):
        return sorted({(cx >> 5, cz >> 5) for cx, cz in self.by_chunk})

    def count(self):
        return sum(len(p[0]) for v in self.by_chunk.values() for p in v)


def add_vox(ed: Edits, vox):
    b = vox.blocks
    ys, zs, xs = np.nonzero(b)
    pal = np.array(vox.palette, dtype=object)
    x0, y0, z0 = vox.origin
    ed.add(xs + x0, ys + y0, zs + z0, pal[b[ys, zs, xs]])


def add_land(ed: Edits, geom, top_tp: float):
    """geom（ワールド座標の shapely 形）の中の水を、海底から標高 top_tp の地表まで埋める。"""
    import shapely
    cfg = coords.config()["terrain"]
    minx, minz, maxx, maxz = geom.bounds
    xs = np.arange(int(np.floor(minx)), int(np.ceil(maxx)))
    zs = np.arange(int(np.floor(minz)), int(np.ceil(maxz)))
    X, Z = np.meshgrid(xs, zs)
    m = shapely.contains_xy(geom, X + 0.5, Z + 0.5)
    X, Z = X[m], Z[m]
    y_bot = cfg["layers"][1]["to_y"] + 1          # 砂利の上
    y_top = coords.tp_to_top_y(top_tp)
    for y in range(y_bot, y_top + 1):
        st = cfg["land_top"] if y == y_top else cfg["land_fill"]
        ed.add(X, np.full(len(X), y), Z, np.full(len(X), st, dtype=object))
    return len(X)


def apply(world: Path, ed: Edits, label: str, dry: bool):
    rd = region_dir(world)
    regs = ed.regions()
    print(f"リージョン {len(regs)}・チャンク {len(ed.by_chunk)}・ブロック {ed.count():,}")
    if dry:
        for rx, rz in regs:
            print("  ", f"r.{rx}.{rz}.mca", "あり" if (rd / f"r.{rx}.{rz}.mca").exists() else "なし（新しく作る）")
        return None
    bk = world.parent / "backup" / f"{world.name}-before-{label}-{time.strftime('%Y%m%d-%H%M%S')}"
    bk.mkdir(parents=True, exist_ok=True)
    for rx, rz in regs:
        p = rd / f"r.{rx}.{rz}.mca"
        if p.exists():
            shutil.copy2(p, bk / p.name)
    print("退避:", bk)
    template = None
    for p in sorted(rd.glob("r.*.mca")):          # ひな形のチャンクを探す
        r = anvil.Region(p)
        if r.chunks:
            template = r.get(*next(iter(r.chunks)))
            break
    if template is None:
        sys.exit("ワールドに作られたチャンクがありません。一度ゲームでワールドを開いてください")
    checks = []
    for rx, rz in regs:
        p = rd / f"r.{rx}.{rz}.mca"
        reg = anvil.Region(p)
        for (cx, cz), parts in ed.by_chunk.items():
            if (cx >> 5, cz >> 5) != (rx, rz):
                continue
            lx, lz = cx & 31, cz & 31
            nbt = reg.get(lx, lz) or anvil.clone_template(template, cx, cz)
            ce = anvil.ChunkEdit(nbt)
            for px, py, pz, st in parts:
                ce.set_many(px, py, pz, st)
                checks.append((cx * 16 + int(px[-1]), int(py[-1]), cz * 16 + int(pz[-1]), st[-1]))
            ce.commit()
            reg.put(lx, lz, nbt)
        reg.save(p)
    # 読み戻して照合。同じマスに後から書いたもの（陸地の上に建物の空気など）があれば、最後の値と比べる
    bad = 0
    for x, y, z, _ in checks[:: max(1, len(checks) // 200)]:
        st = None
        for px, py, pz, sts in ed.by_chunk[(x >> 4, z >> 4)]:
            hit = np.flatnonzero((px == (x & 15)) & (py == y) & (pz == (z & 15)))
            if len(hit):
                st = sts[hit[-1]]
        reg = anvil.Region(rd / f"r.{x >> 9}.{z >> 9}.mca")
        got = anvil.ChunkEdit(reg.get((x >> 4) & 31, (z >> 4) & 31)).get(x & 15, y, z & 15)
        if got != anvil.state_key(anvil.state_entry(st)):
            bad += 1
            print("  不一致", x, y, z, st, got)
    print("照合:", "OK" if bad == 0 else f"{bad} 件の不一致")
    return bk


def load_buildings(chome_ids):
    p = CITY / "data/plateau/buildings.jsonl"
    with open(p, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("chome") in chome_ids:
                yield r


def chome_geoms(ids):
    from shapely.geometry import shape
    from shapely import transform
    gj = json.loads((CITY / "data/chome_boundaries_wgs84.geojson").read_text(encoding="utf-8"))
    out = {}
    for f in gj["features"]:
        if f["properties"]["id"] in ids:
            out[f["properties"]["id"]] = transform(shape(f["geometry"]), lambda c: np.column_stack(coords.lonlat_to_world(c[:, 0], c[:, 1])))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True, type=Path)
    ap.add_argument("--chome", help="丁目ID（カンマ区切り）。data/chome_plan.json の id")
    ap.add_argument("--gml", nargs="*", help="CityGML を直接読む（試験用）")
    ap.add_argument("--land-box", nargs=4, type=float, metavar=("X1", "Z1", "X2", "Z2"), help="--gml のときに陸地にする範囲")
    ap.add_argument("--area", default="inland", choices=["inland", "bay", "shiba"], help="--gml のときの地域（色の目標）")
    ap.add_argument("--no-land", action="store_true", help="陸地を埋めない")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--report", type=Path, help="置いた建物の一覧（型・色・座標）を JSON に書く")
    a = ap.parse_args()
    ed = Edits()
    recs = []
    if a.chome:
        ids = a.chome.split(",")
        recs = list(load_buildings(set(ids)))
        # 退避フォルダ名が Windows のパス長の上限を超えないよう、丁目が多いときは最初と最後だけにする
        label = "chome-" + (ids[0] if len(ids) == 1 else f"{ids[0]}-to-{ids[-1]}-{len(ids)}")
        if not a.no_land:
            for cid, g in chome_geoms(set(ids)).items():
                gs = [r["ground_tp"] for r in recs if r.get("chome") == cid and r.get("ground_tp") is not None]
                tp = float(np.median(gs)) if gs else voxelize.DEFAULT_GROUND_TP
                n = add_land(ed, g, tp)
                print(f"陸地 {cid}: {n:,} マス、地表 標高 {tp:.1f}m（Y={coords.tp_to_top_y(tp)}）")
    elif a.gml:
        # 試験データは地域を --area で指定
        import plateau_extract
        for g in a.gml:
            recs += [dict(r, area=a.area) for r in plateau_extract.iter_buildings(g)]
        label = "gml"
        if a.land_box and not a.no_land:
            from shapely.geometry import box
            gs = [r["ground_tp"] for r in recs if r.get("ground_tp") is not None]
            add_land(ed, box(*a.land_box), float(np.median(gs)) if gs else voxelize.DEFAULT_GROUND_TP)
    else:
        sys.exit("--chome か --gml を指定してください")
    if not a.dry_run:
        check_closed(a.world, a.force)
    report = []
    voxes = []
    for r in recs:
        v = voxelize.build(r)
        add_vox(ed, v)
        voxes.append(v)
        report.append({"id": r["id"], "template": v.template, "theme": v.theme, "origin": v.origin,
                       "size_xyz": [int(v.blocks.shape[2]), int(v.blocks.shape[0]), int(v.blocks.shape[1])]})
    print(f"建物 {len(recs)} 棟")
    if voxes:
        areas = [voxelize.area_of(r) for r in recs]
        color_mix.report(voxes, max(set(areas), key=areas.count))
    apply(a.world, ed, label, a.dry_run)
    if a.report:
        a.report.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=int), encoding="utf-8")


if __name__ == "__main__":
    main()
