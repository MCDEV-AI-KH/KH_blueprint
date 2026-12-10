# 外装の品質基準（内装なしの建物）

臨海副都心の「赤枠」の建物は内装を作らず、外装を **藍の杜タワー（`examples/aizome_tower.khb.json`）の考え方** で作る。
この文書はその基準と、外装の型（`templates/facades/*.facade.json`）の書き方。
建物づくり全般のノウハウは [`docs/building-playbook.md`](../../docs/building-playbook.md) が正で、ここはそれを「街の量産」向けに絞ったもの。

## 1. 2段構え

| 枠 | 対象 | 作り方 | 品質 |
|---|---|---|---|
| **型（自動）** | ほとんどの建物 | PLATEAU の形と高さ ＋ 外装の型（`voxelize.py`） | 下の 2 章を満たす下地 |
| **ランドマーク（手づくり）** | 高さ150m以上、または街の目印になる建物 | 1棟ずつ KHB（`.khb.json`）で外装を作り込む。形と高さは PLATEAU に合わせる | 藍の杜タワーの外観と同じ水準 |

型だけでは藍の杜タワーと同じ水準にはならない。型は「平らな壁・同じ色の連続・のっぺりした屋上」を無くすための下地で、目に入る建物はランドマーク枠で作り込む。丁目ごとにランドマーク候補を一覧にしてから建てる（計画の各工程で）。

## 2. 型が守ること

1. **寸法は実寸**（1ブロック=1m）。階高は オフィス 4・住宅 3・基壇 5〜6。内装のある建物の階高（6）は使わない（実際の高さで階数が半分に見えてしまう）
2. **三層に分ける**: 基壇（1〜2階、背の高いガラス・石・看板帯）／中層（基準階の繰り返し）／頂部（機械室の帯・最上階の変化）。低い建物は頂部から省く
3. **平らな壁を作らない**: 窓は 1 マス奥に凹ませ（`"recess": true`）、柱・フィン・腰壁を前に出す。窓の割り（`bay`）ごとに縦の線、階ごとに横の線が出るようにする
4. **角を立てる**: 角のマスは `corner` のブロック（柱・フィンの色）にする
5. **夜の明かり**: 窓の奥に、明かり（シーランタン・グロウストーン）と消灯（黒）を混ぜて置く。点灯率は 20〜50%、3×3 マスのかたまりで変える
6. **屋上**: パラペット（1〜2段）と、設備の箱（大きい屋上は複数）。屋上の床は平らな一色でよいが、何もない屋上にはしない
7. **色違い**: 型ごとに `themes` を3〜5用意し、建物IDから決まる乱数で選ぶ。隣り合う建物が同じ型・同じ色にならないかを丁目ごとに数える（今後 `write_world.py --report` の一覧で確認）
8. **つながるブロックを使わない**: 板ガラス・柵・鉄格子・塀は、ワールドに直接書くと隣とつながらず細い棒になる（手引き 7 章）。型では色付きガラス（ブロック）とコンクリートで表す
9. **ブロックエンティティを使わない**（チェスト・看板・ベッドなど）。書き込みが単純になり、読み込みも軽い
10. **実在の建物は特徴だけ**: 名前・ロゴ・完全な複製は入れない（手引き 5 章）

## 3. 型の書き方（`*.facade.json`）

```json
{
  "facade": 1,
  "meta": {"id": "kh:facade/office_mid", "name": "...", "authors": ["Claude Code"], "license": "CC0-1.0", "origin": "original"},
  "match": {"usage": ["401", "402"], "min_h": 20, "max_h": 100, "priority": 20},
  "floor_h": 4,
  "bay": 3,
  "palette": {"W": {"block": "@wall"}, "G": {"block": "@glass", "window": true, "recess": true}},
  "zones": [
    {"name": "1階", "floors": 1, "floor_h": 5, "rows": ["BBB", "PGG", "PGG", "PGG", "PDG"]},
    {"name": "基準階", "floors": "*", "rows": ["WWW", "PGG", "PGG", "WWW"]},
    {"name": "最上階", "floors": 1, "from_top": true, "rows": ["BBB", "PGG", "PGG", "WWW"]}
  ],
  "parapet": {"h": 1, "block": "@band"}, "roof": "minecraft:gray_concrete", "roof_items": "hvac", "corner": "@pillar",
  "themes": {"default": {"wall": "minecraft:light_gray_concrete", "glass": "minecraft:light_blue_stained_glass"}},
  "interior": {"lit_ratio": 0.4, "lit": "minecraft:glowstone", "dark": "minecraft:black_concrete"}
}
```

- `match`: 用途コード（PLATEAU `bldg:usage`: 401 業務、402 商業、403 宿泊、404 商業系複合、411 住宅、412 共同住宅、413 店舗等併用住宅、414 店舗等併用共同住宅、421 官公庁、422 文教厚生、431 運輸倉庫、441 工場、453 供給処理 など）と高さ[m]。`priority` の大きい型から順に当てはめ、どれにも合わなければ `generic`
- `zones[].rows`: 1階分の外壁の立面。**上の行が上**。行の数 = その階の階高、文字の数 = `bay`。壁に沿った位置 `x`（南北の面）か `z`（東西の面）を `bay` で割った余りで列を選ぶ
- `floors`: 階数か `"*"`（残り全部）。`from_top: true` は上から数える
- `palette`: 1文字 → ブロック。`@名前` は `themes` から引く。`window` は奥に明かりを置く、`recess` は 1 マス奥に置く
- `roof_items`: `"hvac"`（大きい設備を複数）、`"small"`（小さい箱を1つ）、`null`
- 型を足したら `python city/tests/test_facades.py` で行の長さと文字を検査し、`tools/preview.py` で画像を見る

## 4. 今ある型（2026-12-08）

| 型 | 対象 | 色違い |
|---|---|---|
| office_tower | 業務・商業 100m以上 | default / cyan / dark / silver / blue_grid |
| office_mid | 業務・商業 20〜100m | default / brick / stone / white / charcoal / glass_box |
| residential_tower | 共同住宅 60m以上（藍の杜タワーの白い帯とスリット） | default / light / warm / white_frame / blue_glass / dark_glass |
| apartment_mid | 共同住宅 10〜60m | default / white / tile / gray / charcoal / blue_glass |
| shop_low | 商業・店舗 20m未満 | default / blue / yellow / green / orange |
| warehouse | 倉庫・工場・供給処理 | default / white / cyan |
| house | 住宅 12m未満 | default / beige / dark / white / gray |
| generic | その他 | default / white / sand |

## 5. 街の色の割合（写真から）

ゆうさんが撮った写真 3 枚（2026-12-08）の **全体の色合い** から、外壁に見える面の色の系統の目標を決めた。写真は色の参考だけに使い、形・高さ・位置はデータ（PLATEAU）を優先する。写真そのものはリポジトリに入れない。

| 地域 | 計画の区分 | 写真から読んだこと | 目標（白・灰・ガラス・ベージュ・れんが・濃色） |
|---|---|---|---|
| inland（内陸） | D・E ほか | 三田から見た街並み。白〜明るい灰が大半、ベージュと茶れんがが少し、濃い灰の中層、超高層は青灰のガラス | 42・16・14・12・8・8 % |
| bay（湾岸の住宅） | A・B・C・G | 晴海をレインボーブリッジから。白いバルコニーの帯と白い枠、灰〜青のガラス。ベージュ・れんがはほぼ無い | 50・15・25・3・0・7 % |
| shiba（芝浦・海岸のオフィス） | F | 芝の橋から北向き。青く映るガラスのカーテンウォールに細い白い格子、灰色の石の基壇 | 20・20・45・5・3・7 % |

- 設定: `config/world.json` の `color_mix`（目標と、計画の区分 → 地域）
- 型の色違いの出やすさ: `theme_weights`（既定）と `area_weights.<地域>`（地域ごと）
- 色違いは `"char:X"` で文字ごと差し替えられる（例: 湾岸の白い枠のタワーは、窓の上の行を白い床の縁にする）
- 数え方: `tools/color_mix.py`。`write_world.py` が置くたびに、東西南北から水平に見て最初に当たるブロックを系統ごとに数え、目標と ±8% 以上ずれた系統に印を付ける。ずれたら重みを直す

![写真の色合いを入れた色違い（左から芝浦の青い格子、湾岸の白い枠、芝浦のガラスの中層、湾岸の白い中層）](images/sample_photo_themes.png)

## 6. まだできていないこと

- 斜めの壁は階段状になり、窓の割りが乱れる（壁の向きに沿った座標で割るのが次の改良）
- LOD2 の屋根は面ごとの高さだけ使っている（勾配屋根は段々になる）
- 地面は丁目ごとに一定の高さ。道路・歩道・公園・水路は未着手
- 夜景の見え方、ガラスの色の組み合わせはゲーム内で確かめていない
