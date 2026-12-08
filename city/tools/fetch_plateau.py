"""PLATEAU の建物データ（CityGML, bldg）を取得する。

1. data/chome_boundaries_wgs84.geojson の全丁目を覆う3次メッシュを求める
2. PLATEAU VIEW のデータカタログ API に、メッシュごとの CityGML の URL を問い合わせる
   https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:<メッシュ>?types=bldg
   （仕様: https://docs.plateauview.mlit.go.jp/api/rest/operations/datacatalogcitygmlconditions/ ）
3. 一覧を data/plateau/manifest.json に保存し（URL・年度・棟数・LOD別の数）、ファイルを
   data/plateau/raw/<市区町村コード>/ に落とす。sha256 も manifest に書く

使い方（PC で実行。クラウド環境からは配信元に届かなかった）:

    python city/tools/fetch_plateau.py --list-only     # 一覧と棟数だけ（数MB）
    python city/tools/fetch_plateau.py                 # ファイルも取得（再実行すると済みは飛ばす）
    python city/tools/fetch_plateau.py --far           # 遠景の丁目も含める（既定は red/amb の建物側だけ）

PLATEAU のデータは「PLATEAU Policy」に基づき出典を書けば加工・利用できる（docs/data-sources.md）。
取得したファイルは大きいので git には入れない（.gitignore 済み）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import meshcode  # noqa: E402

API = "https://api.plateauview.mlit.go.jp/datacatalog/citygml/"
OUT = CITY / "data" / "plateau"
UA = {"User-Agent": "kh-city-tools/0.1"}


def target_meshes(include_far: bool):
    from shapely.geometry import shape
    gj = json.loads((CITY / "data/chome_boundaries_wgs84.geojson").read_text(encoding="utf-8"))
    ms = set()
    for f in gj["features"]:
        if not include_far and f["properties"]["cls"] == "far":
            continue
        g = shape(f["geometry"])
        for m in meshcode.mesh3_cover(*g.bounds):
            from shapely.geometry import box
            if g.intersects(box(*meshcode.mesh3_bounds(m))):
                ms.add(m)
    return sorted(ms)


def get_json(url: str, tries: int = 4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  再試行 {i + 1}: {e}", file=sys.stderr)
            time.sleep(2 * (i + 1))


def _cities(resp):
    """API の返り値は 1 都市のオブジェクトか、その配列か、{"cities": [...]}。どれでも読む。"""
    if isinstance(resp, list):
        return resp
    if isinstance(resp, dict) and "cities" in resp:
        return resp["cities"]
    return [resp]


def build_manifest(meshes):
    files = {}
    # 2次メッシュ（6桁）単位でまとめて問い合わせ、3次メッシュで絞る
    by2 = sorted({m[:6] for m in meshes})
    want = set(meshes)
    for m2 in by2:
        url = API + "m:" + m2 + "?" + urllib.parse.urlencode({"types": "bldg"})
        print("問い合わせ", url)
        for c in _cities(get_json(url)):
            for f in (c.get("files") or {}).get("bldg", []):
                code = str(f.get("code", ""))
                if code[:8] not in want:
                    continue
                key = f["url"]
                files[key] = {
                    "cityCode": c.get("cityCode"), "cityName": c.get("cityName"), "year": c.get("year"),
                    "spec": c.get("spec"), "mesh": code, "url": f["url"], "fileSize": f.get("fileSize"),
                    "features": f.get("features"), "maxLod": f.get("maxLod"),
                    "lod": {k: f.get(k) for k in ("lod0", "lod1", "lod2", "lod3", "lod4")},
                }
        time.sleep(0.5)
    return sorted(files.values(), key=lambda r: (r["cityCode"] or "", r["mesh"]))


def download(rec):
    name = Path(urllib.parse.urlparse(rec["url"]).path).name
    dst = OUT / "raw" / str(rec["cityCode"]) / name
    rec["path"] = str(dst.relative_to(CITY)).replace("\\", "/")
    if dst.exists() and rec.get("sha256"):
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(rec["url"], headers=UA), timeout=300) as r, open(tmp, "wb") as w:
        h = hashlib.sha256()
        while chunk := r.read(1 << 20):
            h.update(chunk); w.write(chunk)
    tmp.replace(dst)
    rec["sha256"] = h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list-only", action="store_true")
    ap.add_argument("--far", action="store_true")
    a = ap.parse_args()
    meshes = target_meshes(a.far)
    print(f"対象の3次メッシュ: {len(meshes)}")
    OUT.mkdir(parents=True, exist_ok=True)
    mf_path = OUT / "manifest.json"
    old = {}
    if mf_path.exists():
        old = {r["url"]: r for r in json.loads(mf_path.read_text(encoding="utf-8"))["files"]}
    recs = build_manifest(meshes)
    for r in recs:
        if r["url"] in old:
            r.update({k: old[r["url"]][k] for k in ("sha256", "path") if k in old[r["url"]]})
    tot = sum(r["features"] or 0 for r in recs)
    lod2 = sum((r["lod"]["lod2"] or 0) for r in recs)
    print(f"ファイル {len(recs)}・建物 {tot} 棟（うち LOD2 {lod2} 棟）")
    if not a.list_only:
        for i, r in enumerate(recs, 1):
            print(f"[{i}/{len(recs)}] {r['cityName']} {r['mesh']}")
            download(r)
            mf_path.write_text(json.dumps({"meshes": meshes, "files": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    mf_path.write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d"), "meshes": meshes, "files": recs},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print("保存:", mf_path)


if __name__ == "__main__":
    main()
