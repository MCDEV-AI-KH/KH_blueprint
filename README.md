# KH_blueprint

MCDEV-AI-KH の **建物・ワールド部品のデータ形式「KHB（KH Blueprint）」** と、そのツール。

- 対象: Minecraft 26.1.2（NeoForge 26.1.2.130 の MOD から読む想定）
- 状態: **仕様の下書き（KHB 1）**。コンパイラ・プレビュー・配置 MOD はこれから

## 2 つのファイル

- **`.khb.json`（ソース形式）** … AI や人が書く。JSON のテキストで、パレット・図形・文字の平面図・部品・繰り返し・パラメータで建物を表す。git で差分が読める
- **`.khb`（コンパイル形式）** … MOD が読む。gzip した NBT に、パレットと詰めたブロック配列が入る

```
tower.khb.json ──(コンパイラ)──▶ tower.khb ──(MOD)──▶ ワールドに配置
       │
       └──(検査ツール・プレビュー)──▶ エラー一覧 / 平面図 PNG
```

## AI に建物を作らせる

**[docs/khb-bible.md](docs/khb-bible.md)（KHB バイブル）を丸ごと AI に渡す。** 依頼のひな形・直してもらうときのひな形も入っている。良い建物にするためのノウハウは [docs/building-playbook.md](docs/building-playbook.md)（建物づくりの手引き）にあるので、一緒に渡す。

## 中身

- [docs/design.md](docs/design.md) … 要件と、形式を決めた理由
- [docs/spec/source-format.md](docs/spec/source-format.md) … `.khb.json` の仕様
- [docs/spec/binary-format.md](docs/spec/binary-format.md) … `.khb` の仕様
- [docs/khb-bible.md](docs/khb-bible.md) … AI に渡す 1 冊（自動生成。元は `docs/khb-bible.src.md`、`python tools/build_bible.py` で作る）
- [docs/authoring-guide.md](docs/authoring-guide.md) … AI が建物を書くときの手順とチェックリスト
- [docs/building-playbook.md](docs/building-playbook.md) … 建物づくりの手引き（寸法・内装・外観・確認のノウハウと、良いプロンプトのひな形）。バイブルと一緒に AI に渡す
- [schema/khb.schema.json](schema/khb.schema.json) … JSON Schema
- [examples/](examples/) … 例
- [tools/khb_check.py](tools/khb_check.py) … 検査ツール（[tools/khb_expr.py](tools/khb_expr.py) は式の計算。コンパイラと共用）

## 検査

```
pip install jsonschema
python tools/khb_check.py examples/*.khb.json
python -m unittest discover -s tests
```
