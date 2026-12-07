"""python -m unittest discover -s tests"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import khb_check  # noqa: E402
import khb_expr as E  # noqa: E402


class ExprTest(unittest.TestCase):
    def ev(self, s, **env):
        return E.evaluate(s, env)

    def test_precedence(self):
        self.assertEqual(self.ev("1+2*3"), 7)
        self.assertEqual(self.ev("(1+2)*3"), 9)
        self.assertEqual(self.ev("10-4-3"), 3)
        self.assertEqual(self.ev("-2*3"), -6)

    def test_floor_div_mod(self):
        self.assertEqual(self.ev("7/2"), 3)
        self.assertEqual(self.ev("-7/2"), -4)
        self.assertEqual(self.ev("-7%3"), 2)
        self.assertEqual(self.ev("7%-3"), -2)
        with self.assertRaises(E.ExprError):
            self.ev("1/0")

    def test_logic_and_ternary(self):
        self.assertIs(self.ev("1 < 2 && !(3 == 4)"), True)
        self.assertEqual(self.ev("f % 2 == 0 ? 10 : 20", f=3), 20)
        self.assertEqual(self.ev("a ? 1 : b ? 2 : 3", a=0, b=1), 2)

    def test_functions(self):
        self.assertEqual(self.ev("min(3, 1, 2)"), 1)
        self.assertEqual(self.ev("max(3, 1, 2)"), 3)
        self.assertEqual(self.ev("clamp(15, 0, 10)"), 10)
        self.assertEqual(self.ev("abs(-4)"), 4)

    def test_hash_is_fixed(self):
        # 仕様（FNV-1a）の値。Java 版でも同じ値になること
        self.assertEqual(E.fnv_hash([]), 0x811C9DC5 & 0x7FFFFFFF)
        self.assertEqual(E.fnv_hash([0]), 0x4B95F515)
        self.assertEqual(self.ev("hash(1, 2, 3)"), E.fnv_hash([1, 2, 3]))
        self.assertGreaterEqual(E.fnv_hash([-1]), 0)

    def test_errors(self):
        for bad in ["1+", "foo(1)", "1 2", "a", "(1"]:
            with self.assertRaises(E.ExprError, msg=bad):
                self.ev(bad)
        with self.assertRaises(E.ExprError):
            self.ev("2147483647+1")


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "examples" / "office_tower.khb.json").read_text(encoding="utf-8"))

    def check(self, doc):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.khb.json"
            p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            return khb_check.check_file(p)

    def test_examples_pass(self):
        for p in sorted((ROOT / "examples").glob("*.khb.json")):
            rep = khb_check.check_file(p)
            self.assertEqual(rep.errors, [], p.name)

    def test_component_cycle(self):
        d = copy.deepcopy(self.doc)
        d["components"]["window"]["ops"].append({"op": "use", "component": "typical_floor", "at": [0, 0, 0]})
        rep = self.check(d)
        self.assertTrue(any("自分自身" in e for e in rep.errors), rep.errors)

    def test_rotated_component_out_of_bounds(self):
        d = copy.deepcopy(self.doc)
        d["components"]["typical_floor"]["ops"][-1]["at"] = [16, 1, 9]
        rep = self.check(d)
        self.assertTrue(any("反対の角" in e for e in rep.errors), rep.errors)

    def test_arg_out_of_range(self):
        d = copy.deepcopy(self.doc)
        d["components"]["typical_floor"]["params"]["floor"]["max"] = 10
        rep = self.check(d)
        self.assertTrue(any("範囲 0〜10 の外" in e for e in rep.errors), rep.errors)

    def test_repeat_var_shadowing(self):
        d = copy.deepcopy(self.doc)
        d["ops"][8]["var"] = "floors"
        rep = self.check(d)
        self.assertTrue(any("重なっている" in e for e in rep.errors), rep.errors)

    def test_converted_needs_derived_from(self):
        d = copy.deepcopy(self.doc)
        d["meta"]["origin"] = "converted"
        rep = self.check(d)
        self.assertTrue(any("derivedFrom" in e for e in rep.errors), rep.errors)


class BibleTest(unittest.TestCase):
    """docs/khb-bible.md が最新で、中の JSON がそのまま検査を通ること"""

    def test_bible_is_up_to_date(self):
        import build_bible
        self.assertEqual((ROOT / "docs" / "khb-bible.md").read_text(encoding="utf-8"), build_bible.build(),
                         "python tools/build_bible.py を実行する")

    def test_bible_examples_pass(self):
        import re
        text = (ROOT / "docs" / "khb-bible.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```json khb\n(.*?)\n```", text, re.S)
        self.assertGreaterEqual(len(blocks), 2)
        for b in blocks:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "t.khb.json"
                p.write_text(b, encoding="utf-8")
                rep = khb_check.check_file(p)
                self.assertEqual(rep.errors, [])

    def test_bible_snippets_are_json(self):
        import re
        text = (ROOT / "docs" / "khb-bible.md").read_text(encoding="utf-8")
        for b in re.findall(r"```json\n(.*?)\n```", text, re.S):
            if "..." in b:
                continue  # 説明用の省略がある断片
            try:
                json.loads(b)
            except json.JSONDecodeError:
                # 「キー: 値」の断片（"palette": {...} など）は {} で包めば JSON になること
                try:
                    json.loads("{" + b + "}")
                except json.JSONDecodeError:
                    # 複数行の op（1 行に 1 つ）
                    for line in b.splitlines():
                        json.loads(line)


if __name__ == "__main__":
    unittest.main()
