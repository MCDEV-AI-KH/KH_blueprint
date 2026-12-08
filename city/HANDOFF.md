# 引き継ぎ（2026-12-08 時点）

クラウドの Claude Code で「準備5日」のうち、道具と設定を作った。ここから PC の Claude Code で続ける。

## できていること

| 準備 | 状態 | 場所 |
|---|---|---|
| 1. 座標 | 済み。島国型の地形（海面 Y-42）に合わせた。検算テストあり | `config/world.json`, `tools/coords.py`, `tests/test_coords.py` |
| 2. PLATEAU 取得 | **スクリプトのみ**。クラウド環境から配信元に届かなかった（403） | `tools/fetch_plateau.py`, `tools/plateau_extract.py` |
| 3. 外装の型 | 8種類×色違い3〜6。ゆうさんの写真3枚から地域ごとの色の割合を決めた（内陸・湾岸・芝浦） | `templates/facades/`, `docs/facade-standard.md` |
| 4. ブロックに変換 | 済み。LOD1 の形＋LOD2 の屋根の高さ、凹ませた窓、夜の明かり、パラペット、屋上設備 | `tools/voxelize.py` |
| 5. 試し配置 | **仮のワールドでのみ確認**（自作の架空の建物 8 棟を書き込み、読み戻して照合 OK） | `tools/write_world.py`, `tools/anvil.py`, `tests/test_pipeline.py`, `docs/images/` |

未確認: 本物の 26.1.2 のワールドに書いたときに、ゲームが正しく読むか。本物の PLATEAU での変換結果。

## PC で次にやること（順番どおり）

```bash
cd KH_blueprint
pip install -r city/requirements.txt
set PYTHONIOENCODING=utf-8            # PowerShell なら $env:PYTHONIOENCODING="utf-8"

# テスト（数十秒）
python city/tests/test_coords.py
python city/tests/test_facades.py
python city/tests/test_pipeline.py

# 1) PLATEAU の一覧と棟数（数MB）→ 全部取得
python city/tools/fetch_plateau.py --list-only
python city/tools/fetch_plateau.py

# 2) 建物を取り出し、丁目ごとの棟数を集計 → stats/chome_buildings.csv
python city/tools/plateau_extract.py
#    → 棟数・LOD2 の有無・20階以上の数を見て、計画の日数を見直す（rinkai-plan の schedule.csv）

# 3) ワールドを作る（docs/world-setup.md の手順。ゆうさんがゲームで作る）
#    作ったら一度入って出る。チャンクの形を確かめる:
python city/tools/anvil.py "<ワールド>/dimensions/minecraft/overworld/region/r.0.0.mca"
#    → 列が bedrock, gravel, water×20, air… になっていること。DataVersion を HANDOFF に書き足す

# 4) 試し配置（湊2丁目: 4.1ha、リージョン r.4.-3 の1枚だけ）
python city/tools/write_world.py --world "<ワールド>" --chome 102_006002 --dry-run
python city/tools/write_world.py --world "<ワールド>" --chome 102_006002 --report city/out/minato2.json
python city/tools/preview.py --world "<ワールド>" --box 2143 -1505 2470 -1295 --out city/out/minato2.png
#    → ゆうさんにゲームで見てもらう。指摘は docs/facade-standard.md と building-playbook.md に足す
```

試し配置で確かめること:
- ワールドが開けるか、書いた範囲のチャンクが壊れていないか（壊れたら `<ワールド>/../backup/` から戻す）
- 明るさが計算し直されているか（暗い・真っ黒なチャンクがないか）
- 高さが合っているか（湾岸の地面が海面から 2〜5 ブロック上か）
- 窓の凹み・夜の明かり・屋上・色違いの見え方

## そのあと

- 試し配置の指摘を型に反映 → 計画の A 臨海（台場・青海・有明）から丁目ごとに進める
- ランドマーク枠（150m以上・目印の建物）を丁目ごとに一覧にし、KHB で作り込む（`docs/facade-standard.md` 1 章）
- **中央防波堤（海の森・令和島）** が範囲に加わった（ゆうさん 2026-12-08、臨海の直後に6日）。丁目の境界データに無いので、`fetch_plateau.py` の対象メッシュと陸地の範囲に足す必要がある
- 道路・歩道・公園・水路（地面の作り分け）は未着手。地面は丁目ごとに一定の高さ
- 計画一式（範囲・日程・地図）は project files の `rinkai-plan/`（計画スレッドの成果物）。そちらの README の「高さ T.P.0m = Y63」は古く、**Y-42 が正**

## 決めたこと・確認待ち

- 地形: 岩盤1・砂利1・水20（ゆうさん 2026-12-08）
- 地下を広げるデータパック: 使わない方向で確認中（`docs/world-setup.md` 4 章）
