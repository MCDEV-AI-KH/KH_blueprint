# ソース形式 `.khb.json`（KHB 1）

AI や人が書く形式。UTF-8 の JSON。拡張子は `.khb.json`。
検査は `schema/khb.schema.json`（JSON Schema）と `tools/khb_check.py`。

- [1. 全体](#1-全体)
- [2. 座標](#2-座標)
- [3. meta（情報・権利）](#3-meta情報権利)
- [4. params と式](#4-params-と式)
- [5. palette と themes](#5-palette-と-themes)
- [6. ops（組み立て）](#6-ops組み立て)
- [7. components（部品）](#7-components部品)
- [8. 回転と反転](#8-回転と反転)
- [9. markers・entities](#9-markersentities)
- [10. エラーになるもの](#10-エラーになるもの)

## 1. 全体

```json
{
  "$schema": "../schema/khb.schema.json",
  "khb": 1,
  "meta": { "id": "kh:small_house", "name": "小さな家", "authors": ["Claude Code"],
            "license": "CC-BY-4.0", "origin": "original" },
  "params": { "floors": { "type": "int", "default": 2, "min": 1, "max": 5 } },
  "size": [9, "4*floors+3", 7],
  "ground": 1,
  "palette": { "W": "@wall", "F": "minecraft:oak_planks", "g": "minecraft:glass_pane" },
  "themes": { "default": { "wall": "minecraft:white_concrete" } },
  "components": { },
  "ops": [ { "op": "fill", "from": [0, 0, 0], "to": [8, 0, 6], "block": "F" } ],
  "markers": [ { "name": "entrance", "type": "entrance", "pos": [4, 1, 0], "facing": "north" } ]
}
```

- 必須: `khb`（いまは `1`）、`meta`、`size`、`palette`、`ops`
- 任意: `$schema`、`params`、`ground`、`anchor`、`themes`、`defaultTheme`、`components`、`markers`、`entities`、`notes`
- 知らないキーはエラー（書き間違いに気づけるように）。メモは `notes`（全体）や `note`（各 op）に書く

## 2. 座標

- 建物の中だけの座標（ローカル座標）。整数。最小は `[0, 0, 0]`
- **+X = 東、+Y = 上、+Z = 南**（Minecraft と同じ）
- **正面（道路側・入口側）は北（z = 0 の面）**。文字の平面図では **上の行が北**
- `size: [sx, sy, sz]`: 建物の大きさ。座標は `0 ≤ x < sx`、`0 ≤ y < sy`、`0 ≤ z < sz`
  - 1 辺は 1〜1024、体積は 16,777,216 まで（[binary-format.md](binary-format.md) と同じ）
- `ground`: 地面の高さ（既定 0）。`y < ground` は地下（基礎・地下室）。`y = ground` が 1 階の床
- `anchor: [x, y, z]`: 配置するときに、プレイヤーが指した位置に合わせる点（既定 `[0, ground, 0]`）
- 範囲は `from` と `to` の **両端を含む**。順番は逆でもよい
- 座標の 1 つ 1 つに、数の代わりに式（文字列）を書ける。例: `[0, "4*i+1", "sz-1"]`

## 3. meta（情報・権利）

- `id`（必須）: `名前空間:名前`。小文字・数字・`_`・`/`。例 `kh:aizome_tower`
- `name`（必須）: 表示名（日本語でよい）
- `authors`（必須）: 作った人・AI の配列。例 `["Claude Code", "ゆう"]`
- `license`（必須）: ライセンス。例 `"CC-BY-4.0"`、`"MCDEV-AI-KH"`（Organization 内だけで使う）
- `origin`（必須）: 出どころ
  - `"original"`: ゼロから作った
  - `"converted"`: **自分たちが作った** 別の形式（自作の ngto など）から変換した。`derivedFrom` に元を書く
  - 他人の作品から作ったもの（変換・改変も含む）は KHB にしない
- `derivedFrom`: 元のファイル・作品（`origin` が `converted` のとき必須）
- `description`、`tags`（例 `["residential", "highrise"]`）、`minecraft`（例 `"26.1.2"`）、`created`（`YYYY-MM-DD`）

## 4. params と式

### 4.1 params

建物の作り方を変える値。コンパイル時（将来は配置時）に変えられる。

```json
"params": {
  "floors":  { "type": "int",  "default": 20, "min": 1, "max": 60, "description": "基準階の数" },
  "lights":  { "type": "bool", "default": true }
}
```

- 名前は `[a-z][a-z0-9_]*`。予約語（`sx` `sy` `sz` `true` `false` と関数名）は使えない
- `int` は `min`・`max` を書くこと（AI が大きすぎる値を入れないように）

### 4.2 式

整数を書けるところ（座標・`size`・`count` など）と、`if` に書ける。

- 値: 整数、`true` / `false`、params の名前、`repeat` の変数、`sx` `sy` `sz`（いまの範囲の大きさ。部品の中では部品の大きさ）
- 演算子（優先順位の高い順）:
  1. `( )`、関数呼び出し
  2. 単項 `-` `!`
  3. `*` `/` `%`
  4. `+` `-`
  5. `<` `<=` `>` `>=`
  6. `==` `!=`
  7. `&&`
  8. `||`
  9. `条件 ? 値 : 値`
- `/` は **小さい方に切り捨て**、`%` は **割る数と同じ符号**（Java の `Math.floorDiv` / `Math.floorMod`、Python の `//` / `%`）。0 で割るとエラー
- 関数: `min(a, b, ...)`、`max(a, b, ...)`、`abs(a)`、`clamp(v, lo, hi)`、`hash(a, b, ...)`
  - `hash` は決まった疑似乱数（同じ引数なら必ず同じ値、0〜2147483647）。照明のつく部屋をばらつかせるときなどに使う
  - 計算: 32bit FNV-1a。初期値 `0x811C9DC5`。引数ごとに、32bit 整数のリトルエンディアン 4 バイトを順に `h = (h XOR byte) * 0x01000193 mod 2^32`。最後に `h AND 0x7FFFFFFF`
- 整数は 32bit 符号付き。あふれたらエラー
- `if` では、真偽値か整数（0 以外は真）を使う

## 5. palette と themes

### 5.1 palette

ブロックに短い名前（キー）を付ける。

```json
"palette": {
  "W": "@wall",
  "F": "minecraft:oak_planks",
  "s": "minecraft:oak_stairs[facing=north,half=bottom]",
  "L": "kh_modern_blocks:ceiling_light",
  "sign": { "state": "minecraft:oak_sign[rotation=8]", "nbt": "{front_text:{messages:['藍の杜','','','']}}" }
}
```

- キー
  - **1 文字**（`plan` で使える）: 空白・`.`・`~`・`"`・`\` 以外の 1 文字
  - **名前**（`plan` では使えない）: `[a-z][a-z0-9_]*`
- 予約（定義しなくても使える・上書きできない）
  - `.` = **空気**（空気で上書きする。地形を掘る・中を空ける）
  - `~` = **void**（何もしない。前に置いたブロックや、配置先のワールドをそのまま残す）
- 値
  - blockstate の文字列: `名前空間:ブロック[プロパティ=値,...]`。プロパティを省くとそのブロックの既定の状態
  - `"@役割"`: テーマで決まるブロック（5.2）
  - `{"state": ..., "nbt": "SNBT"}`: ブロックエンティティのデータ付き（看板の文字・チェストの中身など）。`nbt` は Minecraft の SNBT
- `ops` の `block` には、palette のキー・`.`・`~`・`"@役割"`・blockstate の文字列（`:` を含む）を直接書いてもよい。ただし何度も使うブロックは palette にまとめる

### 5.2 themes

```json
"themes": {
  "default": { "wall": "minecraft:white_concrete", "frame": "minecraft:light_gray_concrete" },
  "brick":   { "wall": "minecraft:bricks",          "frame": "minecraft:stone_bricks" }
},
"defaultTheme": "default"
```

- 役割の名前は `[a-z][a-z0-9_]*`。値は blockstate の文字列か `{state, nbt}`
- **どのテーマも、使っている役割を全部定義する**こと
- `defaultTheme` を省くと、最初に書いたテーマが既定

## 6. ops（組み立て）

`ops` は **上から順に実行** し、**後から書いたものが上書き** する（`~` は上書きしない）。
一度も書かれなかった位置は void（ワールドをそのまま残す）。

どの op にも書けるもの:
- `"if": 式` … 偽なら、この op（中身も）を飛ばす
- `"note": "..."` … メモ（無視される）

### 6.1 `set` … 点

```json
{ "op": "set", "at": [4, 1, 0], "block": "." }
{ "op": "set", "points": [[1, 2, 0], [7, 2, 0]], "block": "L" }
```

### 6.2 `fill` … 箱

```json
{ "op": "fill", "from": [0, 1, 0], "to": [8, 4, 6], "block": "W", "mode": "walls" }
```

`mode`:
- `"solid"`（既定）: 中まで全部
- `"hollow"`: 外側の 6 面だけ（中は触らない）
- `"walls"`: 側面の 4 面だけ（床・天井なし）
- `"outline"`: 12 本の辺だけ（柱と梁の枠）

### 6.3 `replace` … 範囲の中で置き換え

```json
{ "op": "replace", "from": [0, 1, 0], "to": [8, 4, 0], "match": ["W"], "block": "g" }
```

- `match` に書いたブロックのある位置だけ置き換える。`"~"` を入れると、まだ何も書かれていない位置も対象

### 6.4 `line` … 線

```json
{ "op": "line", "from": [0, 5, 0], "to": [8, 9, 0], "block": "F" }
```

- `n = max(|dx|, |dy|, |dz|)` として、`i = 0..n` で `from + round(d * i / n)` に置く（`round` は 0.5 を 0 から遠い方へ）

### 6.5 `plan` … 文字の平面図

```json
{
  "op": "plan",
  "at": [0, 1, 0],
  "legend": { "d": "minecraft:oak_door[facing=south,half=lower]" },
  "layers": [
    ["WWWWdWWWW",
     "W.......W",
     "WWWWWWWWW"],
    { "rows": ["WgWW.WWgW",
               "W.......W",
               "WWWWWWWWW"], "repeat": 2 }
  ]
}
```

- **層は下から上**。`layers[0]` が `y = at.y`、次が `y = at.y + 1` …
- 層の中の **行は北から南**（`rows[0]` が `z = at.z`）。行の中の **文字は西から東**（1 文字目が `x = at.x`）
- 層は「行の配列」か `{"rows": [...], "repeat": 回数}`（同じ層を回数ぶん積む。式も可）
- 1 つの `plan` の中では、**全部の行が同じ長さ、全部の層が同じ行数**
- 文字は `legend`（この plan だけの凡例）→ `palette` → 予約（`.` `~`）の順に探す。1 文字のキーだけ使える
- 中を空気にしたいところは `.`、触らないところは `~`

### 6.6 `use` … 部品を置く

```json
{ "op": "use", "component": "window", "at": [2, 2, 0], "rotate": 0, "mirror": "none", "args": { "w": 3 } }
```

- `at`: **回転・反転したあとの部品の、いちばん小さい角**（西・下・北の角）
- `rotate`: `0` / `90` / `180` / `270`（上から見て時計回り）。`mirror`: `"none"` / `"x"` / `"z"`。くわしくは [8](#8-回転と反転)
- `args`: 部品の params に渡す値（式も可）。省いた params は部品の `default`
- 部品は自分の大きさの外には書けない。はみ出すとエラー

### 6.7 `repeat` … 繰り返し

```json
{ "op": "repeat", "var": "f", "count": "floors", "step": [0, 4, 0],
  "ops": [ { "op": "use", "component": "typical_floor", "at": [0, 5, 0] } ] }
```

- `count` 回、中の `ops` を実行する。`var`（既定 `i`）は `0, 1, ..., count-1`
- `step`: 1 回ごとにずらす量。`k` 回目は中の座標に `step * k` を足す
- 入れ子にするときは、`var` の名前を変える

### 6.8 `group` … まとめる

```json
{ "op": "group", "offset": [0, 10, 0], "if": "lights", "ops": [ ... ] }
```

- 中の `ops` の座標に `offset`（既定 `[0, 0, 0]`）を足す。`if` でまとめて切り替えるときにも使う

## 7. components（部品）

```json
"components": {
  "window": {
    "size": ["w", 3, 1],
    "params": { "w": { "type": "int", "default": 3, "min": 1, "max": 9 } },
    "palette": { "g": "minecraft:light_blue_stained_glass_pane" },
    "ops": [
      { "op": "fill", "from": [0, 0, 0], "to": ["w-1", 2, 0], "block": "@frame", "mode": "outline" },
      { "op": "fill", "from": [1, 1, 0], "to": ["w-2", 1, 0], "block": "g", "if": "w >= 3" }
    ]
  }
}
```

- 名前は `[a-z][a-z0-9_]*`
- `size`（必須）、`ops`（必須）、`params`、`palette`、`markers`、`note`
- 部品の中の座標は **部品の中だけの座標**（いちばん小さい角が `[0, 0, 0]`）
- `palette` は全体の palette に **上書きして足す**（部品の中だけ有効）。テーマは全体と同じ
- 部品の中で、親の params や `repeat` の変数は **見えない**。必要なら `args` で渡す
- 部品の中で別の部品を使える。自分自身を（間接的にも）使うのはエラー
- 部品の `markers` は、置いたときに回転・反転して全体の markers に加わる。名前は `<部品名>#<その部品を置いた順番（0 から）>/<元の名前>` になる（例 `unit#3/door`）。コンパイラが付ける

## 8. 回転と反転

### 8.1 位置

部品の大きさを `[sx, sy, sz]` とする。

1. 反転
   - `"x"`: `x → sx-1-x`（東西が入れかわる。Minecraft の `Mirror.FRONT_BACK`）
   - `"z"`: `z → sz-1-z`（南北が入れかわる。Minecraft の `Mirror.LEFT_RIGHT`）
2. 回転（上から見て時計回り。Minecraft の `Rotation`）
   - `90`（`CLOCKWISE_90`、北 → 東）: `(x, z) → (sz-1-z, x)`、大きさは `[sz, sy, sx]`
   - `180`（`CLOCKWISE_180`）: `(x, z) → (sx-1-x, sz-1-z)`
   - `270`（`COUNTERCLOCKWISE_90`、北 → 西）: `(x, z) → (z, sx-1-x)`、大きさは `[sz, sy, sx]`
3. `at` を足す

### 8.2 ブロックの向き

位置と同じ「反転 → 回転」を、ブロックの状態にもかける。結果は Minecraft の `BlockState#mirror` → `BlockState#rotate` と同じでなければならない。
よく出てくるもの:

- `facing`（north / east / south / west）: 回る。`up` / `down` はそのまま
- `axis`: 90°・270° で `x ↔ z`
- `rotation`（看板・旗など 0〜15）: 90° ごとに +4
- `north` / `east` / `south` / `west`（フェンス・板ガラス・壁のつながり）: 値が方向ごと入れかわる
- 階段の `shape`: 反転で `left ↔ right`
- ドアの `hinge`: 反転で `left ↔ right`
- レールの `shape`: 方向が回る

Python のコンパイラは上の規則を表で持つ。表に無い向きのプロパティを見つけたら警告する。MOD はバニラの関数を使う。

## 9. markers・entities

### 9.1 markers

配置 MOD やほかの道具に、意味のある位置を伝える。

```json
"markers": [
  { "name": "entrance", "type": "entrance", "pos": [4, 1, 0], "facing": "north" },
  { "name": "road", "type": "connector:road", "pos": [0, 0, 0], "size": [9, 1, 1], "facing": "north" }
]
```

- `name`（必須・建物の中で一意）、`type`（必須・自由な文字列。例 `entrance` / `spawn` / `connector:road`）、`pos`（必須）
- `facing`: `north` / `east` / `south` / `west` / `up` / `down`
- `size`: 範囲のとき（`pos` がいちばん小さい角）
- `data`: 自由な追加情報（JSON のオブジェクト）

### 9.2 entities

```json
"entities": [ { "id": "minecraft:armor_stand", "pos": [4.5, 1.0, 3.5], "nbt": "{Invisible:1b}" } ]
```

- `pos` は小数（ブロックの角が整数）。`nbt` は SNBT
- KHB 1 では最小限にする（額縁・防具立て程度）

## 10. エラーになるもの

検査ツールとコンパイラは、次をエラーにする。

- スキーマに合わない（知らないキー・型の違い・必須の抜け）
- `size` の外に書いた（部品の中なら部品の大きさの外）
- palette・legend・テーマに無いキー、使っている役割を定義していないテーマ
- `plan` の行の長さ・行数がそろっていない。`plan` で 2 文字以上のキーを使った
- 式の書き間違い、知らない名前、0 で割った、params の `min`・`max` の外
- 無い部品を使った、部品が自分自身を使った
- `markers` の名前の重なり
- `meta.origin` が `converted` なのに `derivedFrom` が無い

警告（エラーにはしない）:
- blockstate の名前・プロパティが、対象の Minecraft に無いかもしれない（検査ツールは書き方だけを見る。中身はコンパイラ・MOD が確認する）
