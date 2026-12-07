"""docs/khb-bible.src.md から docs/khb-bible.md を作る。

`{{example:<ファイル名>}}` を examples/ のファイルの中身に置き換える。
例を直したら、このスクリプトを実行してバイブルも更新する（テストで食い違いを検出する）。

    python tools/build_bible.py          # 書き出す
    python tools/build_bible.py --check  # 最新か確かめるだけ（違えば終了コード 1）
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "khb-bible.src.md"
OUT = ROOT / "docs" / "khb-bible.md"
PLACEHOLDER = re.compile(r"\{\{example:([A-Za-z0-9_.-]+)\}\}")


def build() -> str:
    src = SRC.read_text(encoding="utf-8")
    src = src.replace(
        "> **このファイルは自動生成。直すときは `docs/khb-bible.src.md` を直して `python tools/build_bible.py` を実行する。**",
        "<!-- このファイルは自動生成。直すときは docs/khb-bible.src.md を直して python tools/build_bible.py を実行する -->",
    )

    def sub(m):
        return (ROOT / "examples" / m.group(1)).read_text(encoding="utf-8").strip()

    return PLACEHOLDER.sub(sub, src)


def main(argv):
    text = build()
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("docs/khb-bible.md が古い。python tools/build_bible.py を実行する")
            return 1
        print("docs/khb-bible.md は最新")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"書き出した: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
