# CLAUDE.md（KH_blueprint）

MCDEV-AI-KH の **建物・ワールド部品のデータ形式 KHB** と、そのツールのリポジトリ。
MOD 本体ではない（将来、KHB を読み込んで配置する MOD は別に作る）。

## 最初に読むもの

- 形式の仕様: [docs/spec/source-format.md](docs/spec/source-format.md)（`.khb.json`）、[docs/spec/binary-format.md](docs/spec/binary-format.md)（`.khb`）
- 建物を書くとき: **[docs/khb-bible.md](docs/khb-bible.md)**（AI 向けの 1 冊）、[docs/building-playbook.md](docs/building-playbook.md)（建物づくりの手引き: 寸法・内装・外観・確認のノウハウ）、[docs/authoring-guide.md](docs/authoring-guide.md)
- 新しいノウハウや指摘が分かったら、手引き（building-playbook.md）に足す
- なぜこの形にしたか: [docs/design.md](docs/design.md)
- 開発ルール（ブランチ・コミット・PR・マージ）: DevDocuments の `rules/`。**マージはゆうか堀場。Claude は `gh pr merge` を実行しない。**

## 守ること

- **他人の作品を入れない**。建物はゼロから作ったものか、自分たちが作ったものの変換だけ。`meta.origin` と `meta.license` を必ず書く。
- 仕様を変えたら、**仕様書・JSON Schema（`schema/khb.schema.json`）・検査ツール（`tools/khb_check.py`）・例（`examples/`）・バイブル（`docs/khb-bible.src.md` → `python tools/build_bible.py`）を同じ PR でそろえる**。`docs/khb-bible.md` は直接直さない。
- 形式の互換性を壊す変更（キーの意味を変える・消す）は `khb` のバージョンを上げ、`docs/design.md` の「変更履歴」に書く。
- 例や建物を足したら `python tools/khb_check.py <ファイル>` を通す。

## この環境のクセ

- Windows。Python の出力に日本語があるときは `PYTHONIOENCODING=utf-8` を付ける。
- Claude Code は Minecraft を起動できない。ゲーム内確認はゆうが行う。
