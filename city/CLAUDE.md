# CLAUDE.md（city/ — 臨海副都心をワールドに作る）

KH_blueprint のうち、**東京の湾岸〜銀座・丸の内を丁目単位でワールドに作る** ための道具と設定。
リポジトリ全体のルール（`../CLAUDE.md`）も守る。特に「他人の作品を入れない」「マージは Claude がしない」。

## 最初に読むもの

1. [HANDOFF.md](HANDOFF.md) … いまの状態と、次にやること（PC で続けるときはここから）
2. [docs/world-setup.md](docs/world-setup.md) … ワールドの作り方・高さ・座標
3. [docs/facade-standard.md](docs/facade-standard.md) … 外装の品質基準と型の書き方
4. [docs/data-sources.md](docs/data-sources.md) … PLATEAU の取得と出典
5. 建物づくりのノウハウ: [../docs/building-playbook.md](../docs/building-playbook.md)（ワールドに書くときは 7 章）

## 決まっていること（ゆうさん確認済み）

- 範囲: `data/chome_plan.json` の `cls` が `red`/`amb` の 104 丁目は内装なしの建物、`far` の 70 丁目は遠景（20階以上の建物だけ）
- 1ブロック=1m、平面直角IX系、原点 X=−7168・Y=−37888 → `config/world.json`
- ワールドは超平坦（岩盤1・砂利1・水20）。**海面 = 標高0m = Y-42**
- 配置は MOD ではなく、リージョンファイルを直接書く（`tools/write_world.py`）

## 道具（`tools/`）

| ファイル | すること |
|---|---|
| `coords.py` | 緯度経度 ⇄ ワールド座標、標高 → Y |
| `fetch_plateau.py` | PLATEAU の建物 CityGML を取得し `data/plateau/manifest.json` に記録 |
| `plateau_extract.py` | CityGML → `data/plateau/buildings.jsonl`（1行1棟）と `stats/chome_buildings.csv` |
| `voxelize.py` | 1棟を外装の型でブロックの塊にする |
| `anvil.py` | リージョンファイルの読み書き。単体で実行するとチャンクの形を表示 |
| `write_world.py` | 陸地と建物をワールドに書く（退避・照合つき） |
| `preview.py` | ブロックの塊やワールドの範囲を等角図の PNG にする |

## 守ること

- **ワールドに書く前に**: ゲームを閉じる。`write_world.py` は自動で退避するが、初回は `--dry-run` で触る範囲を確かめる
- 書いたら `preview.py` で画像を見て、**ゲーム内で見ていないものは「未確認」と報告する**（ゆうさんが確認する）
- 型（`templates/facades/`）を変えたら `python city/tests/test_facades.py`
- 道具を変えたら `python city/tests/test_coords.py` と `python city/tests/test_pipeline.py`
- 取得したデータ（`data/plateau/raw/` など）は git に入れない
- Windows では日本語の出力に `PYTHONIOENCODING=utf-8` を付ける
