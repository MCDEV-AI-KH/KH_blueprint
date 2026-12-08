"""外装の型の検査。python city/tests/test_facades.py"""
import json
from pathlib import Path

CITY = Path(__file__).resolve().parents[1]


def test_templates():
    ps = sorted((CITY / "templates/facades").glob("*.facade.json"))
    assert ps
    for p in ps:
        t = json.loads(p.read_text(encoding="utf-8"))
        assert t["facade"] == 1
        for k in ("id", "name", "authors", "license", "origin"):
            assert k in t["meta"], (p.name, k)
        assert sum(z["floors"] == "*" for z in t["zones"]) == 1, p.name
        for z in t["zones"]:
            assert len(z["rows"]) == z.get("floor_h", t["floor_h"]), (p.name, z["name"])
            for r in z["rows"]:
                assert len(r) == t["bay"] and all(c in t["palette"] for c in r), (p.name, r)
        refs = {v["block"][1:] for v in t["palette"].values() if v["block"].startswith("@")}
        for k in ("corner", "roof"):
            if isinstance(t.get(k), str) and t[k].startswith("@"):
                refs.add(t[k][1:])
        if t.get("parapet", {}).get("h"):
            b = t["parapet"]["block"]
            if b.startswith("@"):
                refs.add(b[1:])
        for k in refs:
            assert k in t["themes"]["default"], (p.name, k)
        bad = ("pane", "fence", "iron_bars", "_wall", "chest", "sign", "bed")
        blocks = [v["block"] for v in t["palette"].values()] + [b if isinstance(b, str) else b["block"] for th in t["themes"].values() for b in th.values()]
        for b in blocks:
            assert b.startswith("@") or not any(x in b for x in bad), (p.name, b)
        print("ok", p.name)


if __name__ == "__main__":
    test_templates()
