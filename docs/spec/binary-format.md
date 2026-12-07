# コンパイル形式 `.khb`（KHB 1）

MOD が読む形式。コンパイラが `.khb.json` から作る。人や AI が直接書くものではない。

## 1. ファイル

- **gzip で圧縮した NBT**（ビッグエンディアン）。ルートは名前が空の Compound
- Minecraft の `NbtIo.readCompressed(path, NbtAccounter.unlimitedHeap())` でそのまま読める
- 拡張子は `.khb`

## 2. ルート

- `Format`（String）: 必ず `"khb"`
- `Version`（Int）: 形式のバージョン。KHB 1 では `1`
- `DataVersion`（Int）: コンパイルの対象にした Minecraft のデータバージョン（26.1.2 の値。コンパイラが入れる）
- `Meta`（Compound）: [3](#3-meta)
- `Size`（IntArray `[sx, sy, sz]`）: 1 辺 1〜1024、`sx*sy*sz` は 16,777,216 まで
- `Ground`（Int）: 地面の高さ（ソースの `ground`）
- `Anchor`（IntArray `[x, y, z]`）: 配置の基準点
- `Palette`（List of Compound）: [4](#4-palette)
- `Bits`（Int）: 1 ブロックあたりのビット数
- `Blocks`（LongArray）: [5](#5-blocks)
- `BlockEntities`（List of Compound）: [6](#6-blockentities・entities)
- `Entities`（List of Compound）: [6](#6-blockentities・entities)
- `Markers`（List of Compound）: [7](#7-markers)
- `Params`（Compound）: コンパイルに使った params の値（int は Int、bool は Byte 0/1）
- `Theme`（String）: コンパイルに使ったテーマ（テーマが無ければ省く）
- `SourceSha256`（String）: ソース（`.khb.json` のバイト列）の SHA-256（16 進・小文字）
- `Source`（String・任意）: ソースそのもの。あると、将来 MOD の中で params を変えて作り直せる

## 3. Meta

ソースの `meta` と同じ内容。

- `Id`、`Name`、`License`、`Origin`（String）
- `Authors`（List of String）
- `DerivedFrom`、`Description`、`Created`（String・あれば）
- `Tags`（List of String・あれば）

## 4. Palette

- 1 つの要素はバニラの blockstate と同じ書き方: `{Name: "minecraft:oak_stairs", Properties: {facing: "east", half: "bottom"}}`
  - `NbtUtils.readBlockState(HolderGetter<Block>, CompoundTag)` で読める
  - プロパティが無ければ `Properties` を省く
- **0 番は必ず void**: `{Name: "khb:void"}`。この位置には何も置かない（ワールドをそのまま残す）
- 空気で上書きする位置は `minecraft:air`（0 番とは別）
- 同じ状態は 1 回だけ入れる。並び順は決めない

## 5. Blocks

- パレットの番号を、`Bits` ビットずつ long に詰めた配列
  - `Bits = max(1, ceil(log2(パレットの数)))`
  - 1 つの long に `floor(64 / Bits)` 個入れる。**値は long をまたがない**。下位ビットから順に入れる
  - これは Minecraft の `SimpleBitStorage(bits, size, long[])` と同じ。そのまま読める
  - 長さは `ceil(体積 / floor(64 / Bits))`
- 並び順（何番目か）: `index = (y * sz + z) * sx + x`（**y → z → x**。下の階から、北から、西から）

## 6. BlockEntities・Entities

- BlockEntities: `{Pos: IntArray [x, y, z], Nbt: Compound}`。`Nbt` に `id` を入れる。位置は Blocks のブロックと合っていること
- Entities: `{Pos: List of Double [x, y, z], Nbt: Compound}`。`Nbt` に `id` を入れる
- どちらも回転・反転を済ませた値

## 7. Markers

- `{Name: String, Type: String, Pos: IntArray}`
- あれば `Facing`（String）、`Size`（IntArray）、`Data`（String。ソースの `data` を JSON の文字列にしたもの）

## 8. 読む側（配置 MOD）の決まり

- `Format` が `"khb"` でない、または `Version` が知らない値なら読まない
- `DataVersion` が今の Minecraft と違うときは、ブロックの名前が変わっている可能性がある。読めないブロックは警告して void として扱う（DataFixer を通すのは将来の課題）
- 置くときは、配置する人が選んだ回転・反転を、位置とブロックの両方にかける（[source-format.md の 8](source-format.md#8-回転と反転) と同じ規則）
- void（0 番）は置かない。`minecraft:air` は置く（中を空ける）
- 置いたあと、つながるブロック（板ガラス・フェンス・壁など）の形を周りに合わせて更新する（ソースで `north` などを書かなかったものもつながるように）

## 9. 大きすぎる建物

- 1 辺 1024・体積 16,777,216 を超えるものは、KHB 1 では 1 ファイルにしない。分けて、`markers` でつなぎ目を示す（つなぎ方の決まりは将来）
