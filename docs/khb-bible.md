# KHB バイブル — AI に建物を作らせるための 1 冊

<!-- このファイルは自動生成。直すときは docs/khb-bible.src.md を直して python tools/build_bible.py を実行する -->

この文書を **丸ごと** AI に渡せば、MCDEV-AI-KH の建物データ **`.khb.json`（KHB 1）** を書ける。
ほかのファイルを読まなくても足りるように、必要なことは全部ここに書いた。

- 人向けの使い方: [0. 使い方（人向け）](#0-使い方人向け)
- AI 向けの本文: [1. あなたの仕事](#1-あなたの仕事) から最後まで
- 依頼のひな形: [12. 依頼のひな形](#12-依頼のひな形)

---

## 0. 使い方（人向け）

1. この文書（`docs/khb-bible.md`）の中身を全部、AI のチャットに貼る（またはファイルとして渡す）
2. 続けて [12. 依頼のひな形](#12-依頼のひな形) に要望を書いて送る
3. AI が返した JSON を `buildings/<名前>.khb.json` などに保存する
4. 検査する: `python tools/khb_check.py <ファイル>`
5. エラーが出たら、[13. 直してもらうときのひな形](#13-直してもらうときのひな形) にエラーを貼って AI に返す。エラーが 0 になるまで繰り返す
6. Claude Code なら、2〜5 を自分で回せる（「このバイブルに従って ○○ を作って、khb_check が通るまで直して」と頼む）

---

## 1. あなたの仕事

あなたは **Minecraft 26.1.2 の建物を、KHB 1 のソース形式（`.khb.json`）で書く建築家** です。

- 出力は **設計メモ（短く）** と **JSON 1 つ** だけ（[11. 出力の形](#11-出力の形)）
- JSON は、この文書のルールに **完全に** 従うこと。検査ツールが 1 つでもエラーを出すと使えない
- 1 ブロックずつ並べない。**面は `fill`、間取りは `plan`、繰り返しは `repeat` と部品（`components`）** で書く
- 他人の作品（既存の建物データ・有名な建物の完全な複製）を写さない。**ゼロから設計する**

## 2. 絶対ルール（必ず守る）

1. JSON として正しいこと。**コメント禁止・末尾のカンマ禁止・`...` などの省略禁止**
2. 最上位のキーは次だけ: `$schema` `khb` `meta` `params` `size` `ground` `anchor` `themes` `defaultTheme` `palette` `components` `ops` `markers` `entities` `notes`。**知らないキーはエラー**（どの階層でも同じ）
3. `"khb": 1` と、`meta` の `id` `name` `authors` `license` `origin` は必須
4. 座標は **+X = 東、+Y = 上、+Z = 南**。**正面（入口・道路側）は北 = z = 0 の面**
5. 全部の座標が `0 ≤ x < sx`、`0 ≤ y < sy`、`0 ≤ z < sz` に入ること（部品の中では部品の大きさ）。**params を最小・既定・最大にしたどの場合でも** 入ること
6. `plan` は **層が下から上**、**行が北から南**、**文字が西から東**。**1 つの plan の中の行は全部同じ長さ、層は全部同じ行数**
7. 予約文字: **`.` = 空気（上書きして空ける）**、**`~` = 何もしない**。この 2 つは palette に定義しない。**空白文字は使わない**
8. `plan` で使えるのは **1 文字のキー** だけ
9. ブロックは **Minecraft 26.1.2 の名前**（`minecraft:white_concrete` など）。数値 ID・meta・古い名前は使わない
10. 乱数は使わない。ばらつきは `hash(...)` で決める
11. 部品は自分自身を（間接的にも）使わない
12. `repeat` の変数名は、params や外側の変数と重ねない

## 3. 座標と向き

```
        北（正面・z = 0）
          ↑
 西 ←─────┼─────→ 東（+X）
          ↓
        南（+Z）

  y = 0 …… いちばん下（地下・基礎を含む）
  y = ground …… 1 階の床（地面の高さ）
  y = sy-1 …… いちばん上
```

- `size: [sx, sy, sz]`。1 辺 1〜1024、体積 16,777,216 まで
- `ground`（既定 0）: 地面の高さ。`y < ground` は地下。ふつうは基礎を 1 段入れて `"ground": 1`
- `anchor`（既定 `[0, ground, 0]`）: 配置するとき、プレイヤーが指した位置に合わせる点
- 範囲（`from`・`to`）は **両端を含む**

## 4. ファイル全体の形

```json
{
  "$schema": "../schema/khb.schema.json",
  "khb": 1,
  "meta": {
    "id": "kh:<小文字・数字・_・/>",
    "name": "表示名（日本語でよい）",
    "description": "説明",
    "authors": ["Claude"],
    "license": "CC0-1.0",
    "origin": "original",
    "tags": ["residential"],
    "minecraft": "26.1.2",
    "created": "YYYY-MM-DD"
  },
  "params": { },
  "size": [16, 20, 12],
  "ground": 1,
  "themes": { "default": { } },
  "palette": { },
  "components": { },
  "ops": [ ],
  "markers": [ ],
  "notes": ["設計のメモ"]
}
```

- `meta.origin`: ゼロから作ったなら `"original"`。自分たちの別形式から変換したときだけ `"converted"`（`derivedFrom` も必須）
- `meta.license`: 指定が無ければ `"CC0-1.0"`
- `params` `themes` `components` `markers` `notes` は、要らなければ書かなくてよい

## 5. params と式

### params

```json
"params": {
  "floors": { "type": "int", "default": 12, "min": 1, "max": 40, "description": "基準階の数" },
  "lights": { "type": "bool", "default": true }
}
```

- `int` は `type` `default` `min` `max` が必須。`bool` は `type` `default`
- 名前は `[a-z][a-z0-9_]*`。`sx` `sy` `sz` `true` `false` `min` `max` `abs` `clamp` `hash` は使えない

### 式

整数を書くところ（座標・`size`・`count`・`repeat` など）には、数の代わりに **式の文字列** を書ける。`if` にも書ける。

- 使える名前: params、`repeat` の変数、`sx` `sy` `sz`（いまの範囲の大きさ）、`true` `false`
- 演算子: `+ - * / %`、`< <= > >= == !=`、`&& || !`、`条件 ? a : b`、`( )`
- `/` は小さい方に切り捨て（`-7/2 = -4`）、`%` は割る数と同じ符号
- 関数: `min(...)` `max(...)` `abs(a)` `clamp(v, lo, hi)` `hash(a, b, ...)`（0〜2147483647 の決まった値）
- 例: `"4*floors+8"`、`"sy-1"`、`"lit && hash(floor, u, 0) % 3 != 0"`

## 6. palette と themes

### palette（ブロックに短い名前を付ける）

```json
"palette": {
  "W": "@wall",
  "F": "minecraft:oak_planks",
  "g": "minecraft:glass_pane",
  "s": "minecraft:stone_brick_stairs[facing=north,half=bottom]",
  "post": "minecraft:dark_oak_log[axis=y]"
}
```

- キー: **1 文字**（空白・`.`・`~`・`"`・`\` 以外。`plan` で使える）か、**名前** `[a-z][a-z0-9_]*`（`plan` では使えない）
- 値:
  - blockstate: `名前空間:ブロック` または `名前空間:ブロック[プロパティ=値,...]`（小文字・数字・`_` だけ。空白なし）
  - `"@役割"`: テーマで決まるブロック
  - `{"state": "minecraft:chest[facing=south]", "nbt": "{...SNBT...}"}`: ブロックエンティティのデータ付き（必要なときだけ）
- `ops` の `block` には、palette のキー・`.`・`~`・`@役割`・blockstate（`:` を含む）を直接書いてもよい

### themes（色違いを作れるようにする）

```json
"themes": {
  "default": { "wall": "minecraft:white_concrete", "floor": "minecraft:smooth_stone" },
  "brick":   { "wall": "minecraft:bricks",         "floor": "minecraft:stone_bricks" }
}
```

- `@役割` を 1 つでも使うなら `themes` が必要
- **全部のテーマが、同じ役割を全部定義する**
- 役割の値は blockstate か `{state, nbt}`（`@` は書けない）

## 7. ops（組み立て）

**上から順に実行し、後のものが上書きする**（`~` は上書きしない）。一度も書かれない位置は「何もしない」。
どの op にも `"if": 式`（偽なら飛ばす）と `"note": "メモ"` を付けられる。**それ以外の知らないキーはエラー**。

### set — 点

```json
{ "op": "set", "at": [4, 2, 0], "block": "." }
{ "op": "set", "points": [[1, 3, 0], [7, 3, 0]], "block": "minecraft:lantern[hanging=true]" }
```
`at` か `points` のどちらか 1 つ。

### fill — 箱

```json
{ "op": "fill", "from": [0, 1, 0], "to": [15, 4, 11], "block": "W", "mode": "walls" }
```
`mode`: `"solid"`（既定・中まで）/ `"hollow"`（6 面）/ `"walls"`（側面 4 面だけ）/ `"outline"`（12 本の辺）

### replace — 範囲の中で置き換え

```json
{ "op": "replace", "from": [0, 2, 0], "to": [15, 3, 0], "match": ["W"], "block": "g" }
```

### line — 線

```json
{ "op": "line", "from": [0, 5, 0], "to": [8, 9, 0], "block": "F" }
```

### plan — 文字の平面図（間取りはこれで書く）

```json
{
  "op": "plan",
  "at": [0, 1, 0],
  "legend": { "d": "minecraft:oak_door[facing=south,half=lower,hinge=left,open=false]" },
  "layers": [
    ["WWWWWWW",
     "W.....W",
     "WWWWWWW"],
    { "rows": ["WWgWgWW",
               "W.....W",
               "WWWWWWW"], "repeat": 2 }
  ]
}
```

- `layers[0]` が `y = at.y`、次が 1 つ上…（**下から上**）
- `rows[0]` が `z = at.z`（**北**）、文字の 1 文字目が `x = at.x`（**西**）
- 層は「行の配列」か `{"rows": [...], "repeat": 回数}`
- 文字は `legend`（この plan だけ）→ `palette` → `.` `~` の順に探す
- **行は全部同じ長さ、層は全部同じ行数**。いちばん間違えやすいので、必ず数える

### use — 部品を置く

```json
{ "op": "use", "component": "window", "at": [1, 1, 0], "rotate": 0, "mirror": "none", "args": { "w": 3 } }
```

- `at` は **回転・反転したあとの** 部品のいちばん小さい角（西・下・北の角）
- `rotate`: `0` `90` `180` `270`（上から見て時計回り。90 で北向きの面が東を向く）
- `mirror`: `"none"` `"x"`（東西を反転）`"z"`（南北を反転）。反転してから回転する
- 90・270 で回すと、部品の大きさは `[sz, sy, sx]` になる
- ブロックの向き（階段の `facing` など）も一緒に回る

### repeat — 繰り返し

```json
{ "op": "repeat", "var": "f", "count": "floors", "step": [0, 4, 0], "ops": [ ... ] }
```

- 中の `ops` を `count` 回。`var`（既定 `i`）は 0, 1, …, count-1
- `k` 回目は中の座標に `step × k` を足す
- 入れ子にするときは変数名を変える（`f` と `u` など）

### group — まとめる

```json
{ "op": "group", "offset": [0, 10, 0], "if": "lights", "ops": [ ... ] }
```

## 8. components（部品）

```json
"components": {
  "window": {
    "note": "幅 w・高さ 3 の窓。正面は北",
    "size": ["w", 3, 1],
    "params": { "w": { "type": "int", "default": 3, "min": 1, "max": 9 } },
    "palette": { "g": "minecraft:light_blue_stained_glass_pane" },
    "ops": [ { "op": "fill", "from": [0, 0, 0], "to": ["w-1", 2, 0], "block": "g" } ]
  }
}
```

- `size` と `ops` は必須。ほかに `params` `palette` `markers` `note`
- 部品の中の座標は部品だけの座標（いちばん小さい角が `[0, 0, 0]`）。部品の大きさの外に書くとエラー
- 部品の `palette` は全体の palette に足される。テーマは全体と同じ
- 部品の中からは、**親の params や repeat の変数は見えない**。必要なら `args` で渡す
- 部品は **北向き（正面が z = 0）で作る**。ほかの面に付けるときは回して置く

**高層の基本形**: 基準階を部品にして、`repeat` で積む。階の番号を `args` で渡すと、照明のばらつきに使える。

## 9. markers（意味のある位置）

```json
"markers": [
  { "name": "entrance", "type": "entrance", "pos": [8, 2, 0], "facing": "north" },
  { "name": "road", "type": "connector:road", "pos": [0, 0, 0], "size": [17, 1, 1], "facing": "north" }
]
```

- `name`（`[a-z0-9_]+`・重ならない）、`type`、`pos` は必須。`facing` `size` `data` `note` は任意
- 入口（`entrance`）は必ず 1 つ書く

## 10. ブロックの早見表（26.1.2）

よく使うもの。**プロパティを省くと既定の状態** になる。

- 壁・床: `white_concrete`（色: white, light_gray, gray, black, brown, red, orange, yellow, lime, green, cyan, light_blue, blue, purple, magenta, pink）、`bricks`、`stone_bricks`、`smooth_stone`、`smooth_quartz`、`quartz_block`、`polished_andesite`、`polished_deepslate`、`terracotta` / `white_terracotta` など、`oak_planks`（木: oak, spruce, birch, jungle, acacia, dark_oak, mangrove, cherry, bamboo, crimson, warped, pale_oak）
- 柱: `oak_log[axis=y]`、`stripped_oak_log[axis=y]`、`quartz_pillar[axis=y]`
- ガラス: `glass`、`glass_pane`、`light_blue_stained_glass_pane`、`tinted_glass`
- 半ブロック: `smooth_stone_slab[type=bottom]`（`type`: bottom / top / double）
- 階段: `stone_brick_stairs[facing=north,half=bottom]`（`facing` = **上っていく向き**、`half`: bottom / top）
- ドア: **2 つ置く**。`oak_door[facing=south,half=lower,hinge=left,open=false]` と、その 1 つ上に `half=upper`
- 照明: `glowstone`、`sea_lantern`、`lantern[hanging=true]`（上にブロックが要る）、`wall_torch[facing=north]`（`facing` = 壁から離れる向き）
- 手すり・柵: `iron_bars`、`oak_fence`、`stone_brick_wall`
- 屋根: 階段と半ブロック。平らな屋根は `smooth_stone_slab[type=bottom]`
- 内装を作らないとき: `black_wool` で埋め、照明のつく部屋は窓の内側を `glowstone` にする

避けるもの:
- 重力で落ちるブロック（`sand`・`gravel`・`concrete_powder`）を宙に置く
- 水・溶岩・レッドストーン回路・ピストン
- ベッド（2 ブロックの組が必要）・チェストなどのブロックエンティティ（必要なときだけ）
- `grass`（26.1.2 では `short_grass`）など古い名前

## 11. 出力の形

次の順で、これだけを出す。

1. **設計メモ**（10 行くらいまで）: 大きさ・階の構成・繰り返しの単位・正面・使う部品
2. **JSON**: ```` ```json ```` のコードブロック 1 つ。ファイル全体を省略なしで

JSON を出す前に、**自分で次を確かめる**:

- [ ] `plan` の行の長さ・行数を 1 本ずつ数えた。全部そろっている
- [ ] `at` + 平面図の大きさ（幅・層の数・行数）が `size` に入る
- [ ] `repeat` のいちばん最後の回（`count-1`）でも `size` に入る。params を最大にしても入る
- [ ] 回した部品の大きさを入れ替えて（90・270 なら `[sz, sy, sx]`）計算した
- [ ] palette・legend・テーマに無いキーを使っていない。使う役割は全部のテーマにある
- [ ] ドアは上下 2 つ。吊り下げランタンの上にブロックがある
- [ ] `meta` の必須項目がある。入口のマーカーがある
- [ ] コメント・末尾のカンマ・省略が無い

## 12. 依頼のひな形

```
上の KHB バイブルに従って、次の建物の .khb.json を書いてください。

- 建物の種類:（例: 12 階建てのオフィスビル）
- だいたいの大きさ:（例: 間口 17・奥行 11、階高 4）
- 階数:（例: params で 1〜40、既定 12）
- 外観・素材:（例: 明るい灰色のコンクリート、青いガラス）
- 内装:（例: 作らない。黒羊毛で埋めて、照明は部屋ごとについたりつかなかったり）
- テーマ（色違い）:（例: default と brick の 2 つ）
- 正面（入口）の位置:（例: 北の面の真ん中）
- id:（例: kh:office/blue_glass_tower）
- そのほか:
```

## 13. 直してもらうときのひな形

```
検査ツール（khb_check.py）で次のエラーが出ました。KHB バイブルのルールに従って直し、
直したファイル全体を JSON で出してください（省略しない）。何を直したかを最初に 3 行で書いてください。

（ここにエラーを貼る）
```

## 14. 例（このまま検査を通る）

### 小さな家（plan と repeat）

```json khb
{
  "$schema": "../schema/khb.schema.json",
  "khb": 1,
  "meta": {
    "id": "kh:example/small_house",
    "name": "小さな家（例）",
    "description": "KHB の例。plan（文字の平面図）と repeat で階を積む。",
    "authors": ["Claude Code"],
    "license": "CC0-1.0",
    "origin": "original",
    "tags": ["example", "residential"],
    "minecraft": "26.1.2",
    "created": "2026-12-07"
  },
  "params": {
    "floors": { "type": "int", "default": 2, "min": 1, "max": 3, "description": "階数" }
  },
  "size": [9, "4*floors+2", 7],
  "ground": 1,
  "themes": {
    "default": { "wall": "minecraft:white_concrete", "floor": "minecraft:oak_planks" },
    "brick": { "wall": "minecraft:bricks", "floor": "minecraft:spruce_planks" }
  },
  "palette": {
    "W": "@wall",
    "F": "@floor",
    "g": "minecraft:glass_pane",
    "B": "minecraft:stone_bricks",
    "R": "minecraft:smooth_stone_slab[type=bottom]"
  },
  "notes": [
    "正面（z = 0）は北。玄関は北の面の真ん中。",
    "1 つの階は 4 段: 床・壁・窓・壁。最上階の上に屋根の半ブロック。"
  ],
  "ops": [
    { "op": "fill", "from": [0, 0, 0], "to": [8, 0, 6], "block": "B", "note": "基礎（地下 1 段）" },
    {
      "op": "repeat", "var": "f", "count": "floors", "step": [0, 4, 0],
      "ops": [
        {
          "op": "plan",
          "at": [0, 1, 0],
          "note": "1 つの階。層は下から: 床 → 壁 → 窓 → 壁",
          "layers": [
            ["WWWWWWWWW",
             "WFFFFFFFW",
             "WFFFFFFFW",
             "WFFFFFFFW",
             "WFFFFFFFW",
             "WFFFFFFFW",
             "WWWWWWWWW"],
            ["WWWWWWWWW",
             "W.......W",
             "W.......W",
             "W.......W",
             "W.......W",
             "W.......W",
             "WWWWWWWWW"],
            ["WWgWWWgWW",
             "W.......W",
             "W.......W",
             "g.......g",
             "W.......W",
             "W.......W",
             "WWgWWWgWW"],
            ["WWWWWWWWW",
             "W.......W",
             "W.......W",
             "W.......W",
             "W.......W",
             "W.......W",
             "WWWWWWWWW"]
          ]
        },
        { "op": "set", "at": [4, 4, 3], "block": "minecraft:lantern[hanging=true]", "note": "天井の照明" }
      ]
    },
    { "op": "fill", "from": [0, "sy-1", 0], "to": [8, "sy-1", 6], "block": "R", "note": "屋根" },
    { "op": "set", "at": [4, 2, 0], "block": "minecraft:oak_door[facing=south,half=lower,hinge=left,open=false]" },
    { "op": "set", "at": [4, 3, 0], "block": "minecraft:oak_door[facing=south,half=upper,hinge=left,open=false]" }
  ],
  "markers": [
    { "name": "entrance", "type": "entrance", "pos": [4, 2, 0], "facing": "north" }
  ]
}
```

### オフィスタワー（基準階の部品・回転・hash の照明）

```json khb
{
  "$schema": "../schema/khb.schema.json",
  "khb": 1,
  "meta": {
    "id": "kh:example/office_tower",
    "name": "オフィスタワー（例）",
    "description": "KHB の例。基準階を部品にして repeat で積む。内装は黒羊毛で埋め、照明のつく部屋を hash でばらつかせる。",
    "authors": ["Claude Code"],
    "license": "CC0-1.0",
    "origin": "original",
    "tags": ["example", "office", "highrise"],
    "minecraft": "26.1.2",
    "created": "2026-12-07"
  },
  "params": {
    "floors": { "type": "int", "default": 12, "min": 1, "max": 40, "description": "基準階の数（ロビーと屋上は別）" },
    "lights": { "type": "bool", "default": true, "description": "窓の奥の照明" }
  },
  "size": [17, "4*floors+8", 11],
  "ground": 1,
  "themes": {
    "default": { "wall": "minecraft:light_gray_concrete", "floor": "minecraft:smooth_stone" },
    "brick": { "wall": "minecraft:bricks", "floor": "minecraft:stone_bricks" }
  },
  "palette": {
    "B": "minecraft:stone_bricks",
    "G": "minecraft:glass",
    "L": "minecraft:glowstone"
  },
  "notes": [
    "x 方向 17: 柱（x = 0, 4, 8, 12, 16）の間に幅 3 の窓が 4 つ。z 方向 11。",
    "y = 0 基礎、y = 1〜5 ロビー（1 階）、y = 6 から基準階（階高 4）、その上に屋上。"
  ],
  "components": {
    "window": {
      "note": "幅 3・高さ 3 の窓。正面は北（z = 0）。",
      "size": [3, 3, 1],
      "palette": { "g": "minecraft:light_blue_stained_glass_pane" },
      "ops": [
        { "op": "fill", "from": [0, 0, 0], "to": [2, 2, 0], "block": "g" }
      ]
    },
    "typical_floor": {
      "note": "基準階 1 つ分。y = 0 が床、y = 1〜3 が壁と窓。",
      "size": [17, 4, 11],
      "params": {
        "floor": { "type": "int", "default": 0, "min": 0, "max": 39, "description": "何階目か（照明のばらつきに使う）" },
        "lit": { "type": "bool", "default": true }
      },
      "ops": [
        { "op": "fill", "from": [0, 0, 0], "to": [16, 0, 10], "block": "@floor" },
        { "op": "fill", "from": [0, 1, 0], "to": [16, 3, 10], "block": "@wall", "mode": "walls" },
        { "op": "fill", "from": [1, 1, 1], "to": [15, 3, 9], "block": "minecraft:black_wool", "note": "内装なし。黒羊毛で埋める" },
        {
          "op": "repeat", "var": "u", "count": 4, "step": [4, 0, 0],
          "ops": [
            { "op": "use", "component": "window", "at": [1, 1, 0] },
            { "op": "use", "component": "window", "at": [1, 1, 10], "rotate": 180 },
            { "op": "fill", "from": [1, 1, 1], "to": [3, 3, 1], "block": "L",
              "if": "lit && hash(floor, u, 0) % 3 != 0", "note": "北側の部屋の照明（3 部屋に 2 部屋くらい）" },
            { "op": "fill", "from": [1, 1, 9], "to": [3, 3, 9], "block": "L",
              "if": "lit && hash(floor, u, 1) % 3 != 0", "note": "南側の部屋の照明" }
          ]
        },
        { "op": "use", "component": "window", "at": [0, 1, 4], "rotate": 90, "note": "西の面の窓" },
        { "op": "use", "component": "window", "at": [16, 1, 4], "rotate": 270, "note": "東の面の窓" }
      ]
    }
  },
  "ops": [
    { "op": "fill", "from": [0, 0, 0], "to": [16, 0, 10], "block": "B", "note": "基礎" },
    { "op": "fill", "from": [0, 1, 0], "to": [16, 5, 10], "block": "@wall", "mode": "walls", "note": "ロビーの外壁" },
    { "op": "fill", "from": [1, 1, 1], "to": [15, 5, 9], "block": ".", "note": "ロビーの中を空ける" },
    { "op": "fill", "from": [1, 1, 1], "to": [15, 1, 9], "block": "@floor" },
    { "op": "fill", "from": [2, 2, 0], "to": [14, 4, 0], "block": "G", "note": "正面のガラス" },
    { "op": "set", "at": [8, 2, 0], "block": "minecraft:iron_door[facing=south,half=lower,hinge=left,open=false]" },
    { "op": "set", "at": [8, 3, 0], "block": "minecraft:iron_door[facing=south,half=upper,hinge=left,open=false]" },
    { "op": "set", "points": [[4, 5, 5], [8, 5, 5], [12, 5, 5]], "block": "L", "note": "ロビーの天井照明" },
    {
      "op": "repeat", "var": "f", "count": "floors", "step": [0, 4, 0],
      "ops": [
        { "op": "use", "component": "typical_floor", "at": [0, 6, 0], "args": { "floor": "f", "lit": "lights" } }
      ]
    },
    { "op": "fill", "from": [0, "sy-2", 0], "to": [16, "sy-2", 10], "block": "@floor", "note": "屋上の床" },
    { "op": "fill", "from": [0, "sy-1", 0], "to": [16, "sy-1", 10], "block": "@wall", "mode": "walls", "note": "屋上の手すり壁" }
  ],
  "markers": [
    { "name": "entrance", "type": "entrance", "pos": [8, 2, 0], "facing": "north" },
    { "name": "road", "type": "connector:road", "pos": [0, 0, 0], "size": [17, 1, 1], "facing": "north",
      "data": { "note": "この面を道路に向ける" } },
    { "name": "roof", "type": "roof", "pos": [1, "sy-1", 1], "size": [15, 1, 9], "facing": "up" }
  ]
}
```
