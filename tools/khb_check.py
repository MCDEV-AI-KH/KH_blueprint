"""KHB ソース形式（.khb.json）の検査ツール。

使い方:
    python tools/khb_check.py <ファイル.khb.json> [...]

1. JSON Schema（schema/khb.schema.json）に合っているか（jsonschema が入っていれば）
2. 名前・キー・平面図の形・部品の参照など、スキーマでは見られないこと
3. params を「既定値」「全部最小」「全部最大」にして組み立てを実際にたどり、
   はみ出し・0 で割る・範囲外の引数などが無いか

エラーがあれば終了コード 1。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import khb_expr as E  # noqa: E402

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "khb.schema.json"
BLOCKSTATE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+(\[[a-z0-9_]+=[a-z0-9_]+(,[a-z0-9_]+=[a-z0-9_]+)*\])?$")
ROLE = re.compile(r"^@([a-z][a-z0-9_]*)$")
RESERVED_KEYS = {".", "~"}
MAX_AXIS = 1024
MAX_VOLUME = 16_777_216
MAX_STEPS = 2_000_000


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, path, msg):
        line = f"{path}: {msg}"
        if line not in self.errors:
            self.errors.append(line)

    def warn(self, path, msg):
        line = f"{path}: {msg}"
        if line not in self.warnings:
            self.warnings.append(line)


def rotated_size(size, rotate):
    sx, sy, sz = size
    return (sz, sy, sx) if rotate in (90, 270) else (sx, sy, sz)


class Checker:
    def __init__(self, doc, rep: Report):
        self.doc = doc
        self.rep = rep
        self.root_palette = doc.get("palette", {})
        self.components = doc.get("components", {})
        self.themes = doc.get("themes", {})
        self.used_keys: set[tuple[str, str]] = set()  # (scope, key)
        self.steps = 0

    # ---------- 静的な検査 ----------
    def static(self):
        d, rep = self.doc, self.rep
        # テーマ
        roles_defined = None
        for tname, theme in self.themes.items():
            keys = set(theme)
            roles_defined = keys if roles_defined is None else roles_defined
            if keys != roles_defined:
                rep.error(f"themes.{tname}", f"役割がほかのテーマとそろっていない（違い: {sorted(keys ^ roles_defined)}）")
        if "defaultTheme" in d and d["defaultTheme"] not in self.themes:
            rep.error("defaultTheme", f"テーマ {d['defaultTheme']} が無い")
        self.roles = set().union(*[set(t) for t in self.themes.values()]) if self.themes else set()

        # パレット
        self._check_palette(self.root_palette, "palette")
        for cname, comp in self.components.items():
            self._check_palette(comp.get("palette", {}), f"components.{cname}.palette")

        # params
        self._check_params(d.get("params", {}), "params")

        # 部品の参照のループ
        self._check_component_cycles()

        # ops（式の名前・ブロック・平面図）
        root_names = set(d.get("params", {})) | E.SIZE_NAMES
        for k in ("size", "ground", "anchor"):
            if k in d:
                self._static_value(d[k], set(d.get("params", {})), k)
        self._static_ops(d["ops"], root_names, [self.root_palette], "ops", "")
        for cname, comp in self.components.items():
            cp = set(comp.get("params", {}))
            self._check_params(comp.get("params", {}), f"components.{cname}.params")
            self._static_value(comp["size"], cp, f"components.{cname}.size")
            self._static_ops(comp["ops"], cp | E.SIZE_NAMES, [comp.get("palette", {}), self.root_palette],
                             f"components.{cname}.ops", cname)
            self._static_markers(comp.get("markers", []), cp | E.SIZE_NAMES, f"components.{cname}.markers")
        self._static_markers(d.get("markers", []), root_names, "markers")

        # 使っていないパレットのキー
        for key in self.root_palette:
            if ("", key) not in self.used_keys:
                rep.warn(f"palette.{key}", "使われていない")
        for cname, comp in self.components.items():
            for key in comp.get("palette", {}):
                if (cname, key) not in self.used_keys:
                    rep.warn(f"components.{cname}.palette.{key}", "使われていない")

    def _check_palette(self, pal, path):
        for key, val in pal.items():
            if key in RESERVED_KEYS:
                self.rep.error(f"{path}.{key}", "「.」「~」は予約されていて定義できない")
            self._check_block_value(val, f"{path}.{key}")

    def _check_block_value(self, val, path):
        if isinstance(val, dict):
            val = val.get("state", "")
        m = ROLE.match(val)
        if m:
            if not self.themes:
                self.rep.error(path, f"役割 {val} を使っているが themes が無い")
            elif m.group(1) not in self.roles:
                self.rep.error(path, f"役割 {val} がテーマに無い")
        elif not BLOCKSTATE.match(val):
            self.rep.error(path, f"blockstate の書き方が違う: {val}")

    def _check_params(self, params, path):
        for name, p in params.items():
            if name in E.RESERVED:
                self.rep.error(f"{path}.{name}", "予約語は params の名前にできない")
            if p.get("type") == "int":
                if p["min"] > p["max"]:
                    self.rep.error(f"{path}.{name}", "min が max より大きい")
                elif not (p["min"] <= p["default"] <= p["max"]):
                    self.rep.error(f"{path}.{name}", "default が min〜max の外")

    def _check_component_cycles(self):
        deps = {c: set() for c in self.components}

        def collect(ops, out):
            for op in ops:
                if op.get("op") == "use":
                    out.add(op.get("component"))
                if "ops" in op:
                    collect(op["ops"], out)

        for c, comp in self.components.items():
            collect(comp["ops"], deps[c])
        state = {}

        def visit(c, stack):
            if state.get(c) == 1:
                self.rep.error(f"components.{c}", f"部品が自分自身を使っている: {' → '.join(stack + [c])}")
                return
            if state.get(c) == 2 or c not in deps:
                return
            state[c] = 1
            for n in deps[c]:
                visit(n, stack + [c])
            state[c] = 2

        for c in deps:
            visit(c, [])

    def _static_value(self, value, names, path):
        values = value if isinstance(value, list) else [value]
        for v in values:
            if isinstance(v, str):
                try:
                    unknown = E.names(E.parse(v)) - names
                    if unknown:
                        self.rep.error(path, f"式「{v}」に知らない名前: {sorted(unknown)}")
                except E.ExprError as e:
                    self.rep.error(path, str(e))

    def _resolve_ref(self, ref, palettes, scope, path, legend=None):
        if ref in RESERVED_KEYS:
            return
        if legend and ref in legend:
            return
        if ref.startswith("@") or ":" in ref:
            self._check_block_value(ref, path)
            return
        for i, pal in enumerate(palettes):
            if ref in pal:
                owner = scope if (scope and i == 0) else ""
                self.used_keys.add((owner, ref))
                return
        self.rep.error(path, f"palette に無いキー: {ref!r}")

    def _static_ops(self, ops, names, palettes, path, scope):
        for i, op in enumerate(ops):
            p = f"{path}[{i}]"
            kind = op["op"]
            if "if" in op:
                self._static_value(op["if"], names, f"{p}.if")
            for k in ("at", "from", "to", "step", "offset", "count"):
                if k in op:
                    self._static_value(op[k], names, f"{p}.{k}")
            for pt in op.get("points", []):
                self._static_value(pt, names, f"{p}.points")
            if "block" in op:
                self._resolve_ref(op["block"], palettes, scope, f"{p}.block")
            for m in op.get("match", []):
                self._resolve_ref(m, palettes, scope, f"{p}.match")
            if kind == "plan":
                self._static_plan(op, names, palettes, p, scope)
            elif kind == "use":
                cname = op["component"]
                if cname not in self.components:
                    self.rep.error(f"{p}.component", f"部品 {cname} が無い")
                else:
                    cparams = self.components[cname].get("params", {})
                    for a, v in op.get("args", {}).items():
                        if a not in cparams:
                            self.rep.error(f"{p}.args.{a}", f"部品 {cname} にこの params は無い")
                        self._static_value(v, names, f"{p}.args.{a}")
            elif kind == "repeat":
                var = op.get("var", "i")
                if var in names:
                    self.rep.error(f"{p}.var", f"変数名 {var} がほかの名前と重なっている")
                if var in E.RESERVED:
                    self.rep.error(f"{p}.var", f"予約語 {var} は変数名にできない")
                self._static_ops(op["ops"], names | {var}, palettes, f"{p}.ops", scope)
            elif kind == "group":
                self._static_ops(op["ops"], names, palettes, f"{p}.ops", scope)

    def _static_plan(self, op, names, palettes, p, scope):
        legend = op.get("legend", {})
        for k, v in legend.items():
            self._check_block_value(v, f"{p}.legend.{k}")
        width = depth = None
        for li, layer in enumerate(op["layers"]):
            rows = layer["rows"] if isinstance(layer, dict) else layer
            if isinstance(layer, dict) and "repeat" in layer:
                self._static_value(layer["repeat"], names, f"{p}.layers[{li}].repeat")
            if depth is None:
                depth = len(rows)
            elif len(rows) != depth:
                self.rep.error(f"{p}.layers[{li}]", f"行の数が {len(rows)}（最初の層は {depth}）")
            for ri, row in enumerate(rows):
                if width is None:
                    width = len(row)
                elif len(row) != width:
                    self.rep.error(f"{p}.layers[{li}][{ri}]", f"行の長さが {len(row)}（最初の行は {width}）: {row!r}")
                for ch in set(row):
                    if ch.isspace():
                        self.rep.error(f"{p}.layers[{li}][{ri}]", "空白は使えない（空気は「.」、触らないところは「~」）")
                    else:
                        self._resolve_ref(ch, palettes, scope, f"{p}.layers[{li}][{ri}] の文字 {ch!r}", legend)

    def _static_markers(self, markers, names, path):
        seen = set()
        for i, m in enumerate(markers):
            if m["name"] in seen:
                self.rep.error(f"{path}[{i}].name", f"名前 {m['name']} が重なっている")
            seen.add(m["name"])
            self._static_value(m["pos"], names, f"{path}[{i}].pos")
            if "size" in m:
                self._static_value(m["size"], names, f"{path}[{i}].size")

    # ---------- 組み立てをたどる ----------
    def dynamic(self, params, label):
        d = self.doc
        self.label = label
        self.comp_cache = set()
        env = dict(params)
        try:
            size = tuple(E.evaluate_int(v, env) for v in d["size"])
        except E.ExprError as e:
            self.rep.error(f"size（{label}）", str(e))
            return
        for a, n in zip("xyz", size):
            if not (1 <= n <= MAX_AXIS):
                self.rep.error(f"size（{label}）", f"s{a} = {n}。1〜{MAX_AXIS} にする")
                return
        if size[0] * size[1] * size[2] > MAX_VOLUME:
            self.rep.error(f"size（{label}）", f"体積 {size[0] * size[1] * size[2]} が上限 {MAX_VOLUME} を超える")
            return
        env.update(sx=size[0], sy=size[1], sz=size[2])
        try:
            ground = E.evaluate_int(d.get("ground", 0), env)
            if not (0 <= ground <= size[1]):
                self.rep.error(f"ground（{label}）", f"{ground} が 0〜{size[1]} の外")
            if "anchor" in d:
                self._point(d["anchor"], env, (0, 0, 0), size, f"anchor（{label}）")
        except E.ExprError as e:
            self.rep.error(f"ground/anchor（{label}）", str(e))
        self._exec(d["ops"], env, (0, 0, 0), size, "ops")
        for i, m in enumerate(d.get("markers", [])):
            self._marker(m, env, size, f"markers[{i}]")
        for i, ent in enumerate(d.get("entities", [])):
            if not all(0 <= c <= s for c, s in zip(ent["pos"], size)):
                self.rep.error(f"entities[{i}].pos（{label}）", f"{ent['pos']} が建物の外")

    def _point(self, vec, env, off, size, path):
        v = tuple(E.evaluate_int(c, env) + o for c, o in zip(vec, off))
        if not all(0 <= c < s for c, s in zip(v, size)):
            self.rep.error(f"{path}（{self.label}）", f"{list(v)} が範囲 {list(size)} の外")
        return v

    def _marker(self, m, env, size, path):
        try:
            pos = self._point(m["pos"], env, (0, 0, 0), size, f"{path}.pos")
            if "size" in m:
                ms = [E.evaluate_int(c, env) for c in m["size"]]
                if any(c < 1 for c in ms):
                    self.rep.error(f"{path}.size（{self.label}）", "1 以上にする")
                else:
                    self._point([p + c - 1 for p, c in zip(pos, ms)], {}, (0, 0, 0), size, f"{path}.size")
        except E.ExprError as e:
            self.rep.error(path, str(e))

    def _exec(self, ops, env, off, size, path):
        for i, op in enumerate(ops):
            p = f"{path}[{i}]"
            self.steps += 1
            if self.steps > MAX_STEPS:
                self.rep.error(p, f"組み立ての手順が {MAX_STEPS} を超えた（repeat が多すぎる？）")
                return
            try:
                if "if" in op and not E.evaluate_cond(op["if"], env):
                    continue
                self._exec_one(op, env, off, size, p)
            except E.ExprError as e:
                self.rep.error(f"{p}（{self.label}）", str(e))
            if self.steps > MAX_STEPS:
                return

    def _exec_one(self, op, env, off, size, p):
        kind = op["op"]
        if kind == "set":
            for pt in ([op["at"]] if "at" in op else op["points"]):
                self._point(pt, env, off, size, p)
        elif kind in ("fill", "replace", "line"):
            self._point(op["from"], env, off, size, f"{p}.from")
            self._point(op["to"], env, off, size, f"{p}.to")
        elif kind == "plan":
            at = self._point(op["at"], env, off, size, f"{p}.at")
            height = 0
            for li, layer in enumerate(op["layers"]):
                n = E.evaluate_int(layer.get("repeat", 1), env) if isinstance(layer, dict) else 1
                if n < 0:
                    self.rep.error(f"{p}.layers[{li}].repeat（{self.label}）", f"{n} は負")
                height += max(n, 0)
            first = op["layers"][0]
            rows = first["rows"] if isinstance(first, dict) else first
            if height > 0:
                far = [at[0] + len(rows[0]) - 1, at[1] + height - 1, at[2] + len(rows) - 1]
                self._point(far, {}, (0, 0, 0), size, f"{p}（平面図の反対の角）")
        elif kind == "group":
            o = tuple(E.evaluate_int(c, env) for c in op.get("offset", [0, 0, 0]))
            self._exec(op["ops"], env, tuple(a + b for a, b in zip(off, o)), size, f"{p}.ops")
        elif kind == "repeat":
            count = E.evaluate_int(op["count"], env)
            if count < 0:
                self.rep.error(f"{p}.count（{self.label}）", f"{count} は負")
                return
            var = op.get("var", "i")
            for k in range(count):
                inner = dict(env)
                inner[var] = k
                step = tuple(E.evaluate_int(c, inner) for c in op.get("step", [0, 0, 0]))
                o = tuple(a + s * k for a, s in zip(off, step))
                self._exec(op["ops"], inner, o, size, f"{p}.ops")
                if self.steps > MAX_STEPS:
                    return
        elif kind == "use":
            self._use(op, env, off, size, p)

    def _use(self, op, env, off, size, p):
        cname = op["component"]
        comp = self.components.get(cname)
        if comp is None:
            return
        cparams = comp.get("params", {})
        cenv = {}
        for name, spec in cparams.items():
            cenv[name] = E.evaluate(op["args"][name], env) if name in op.get("args", {}) else spec["default"]
            v = cenv[name]
            if spec["type"] == "int":
                if isinstance(v, bool) or not (spec["min"] <= v <= spec["max"]):
                    self.rep.error(f"{p}.args.{name}（{self.label}）",
                                   f"{v!r} が部品 {cname} の範囲 {spec['min']}〜{spec['max']} の外")
            elif not isinstance(v, bool):
                self.rep.error(f"{p}.args.{name}（{self.label}）", "真偽値が必要")
        csize = tuple(E.evaluate_int(c, cenv) for c in comp["size"])
        if any(c < 1 for c in csize):
            self.rep.error(f"components.{cname}.size（{self.label}）", f"{list(csize)}: 1 以上にする")
            return
        at = self._point(op["at"], env, off, size, f"{p}.at")
        rs = rotated_size(csize, op.get("rotate", 0))
        self._point([a + r - 1 for a, r in zip(at, rs)], {}, (0, 0, 0), size, f"{p}（部品 {cname} の反対の角）")
        key = (cname, tuple(sorted(cenv.items())))
        if key in self.comp_cache:
            return
        self.comp_cache.add(key)
        cenv.update(sx=csize[0], sy=csize[1], sz=csize[2])
        self._exec(comp["ops"], cenv, (0, 0, 0), csize, f"components.{cname}.ops")
        for i, m in enumerate(comp.get("markers", [])):
            self._marker(m, cenv, csize, f"components.{cname}.markers[{i}]")


def param_sets(params):
    """既定値・全部最小・全部最大の 3 通り（重複は除く）"""
    sets = []
    for pick in ("default", "min", "max"):
        s = {n: (p[pick] if p["type"] == "int" else p["default"]) for n, p in params.items()}
        label = {"default": "既定値", "min": "params 最小", "max": "params 最大"}[pick]
        if s not in [x for x, _ in sets]:
            sets.append((s, label))
    return sets


def check_file(path: Path) -> Report:
    rep = Report()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        rep.error(str(path), f"JSON として読めない: {e}")
        return rep
    try:
        import jsonschema
    except ImportError:
        rep.warn("(schema)", "jsonschema が入っていないのでスキーマの検査を飛ばした（pip install jsonschema）")
    else:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
            loc = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in err.absolute_path).lstrip(".")
            rep.error(loc or "(root)", f"スキーマ: {err.message}")
        if rep.errors:
            return rep
    checker = Checker(doc, rep)
    checker.static()
    if rep.errors:
        return rep
    for params, label in param_sets(doc.get("params", {})):
        checker.dynamic(params, label)
    return rep


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    failed = False
    for arg in argv:
        path = Path(arg)
        rep = check_file(path)
        status = "NG" if rep.errors else "OK"
        print(f"[{status}] {path}（エラー {len(rep.errors)}・警告 {len(rep.warnings)}）")
        for e in rep.errors:
            print(f"  エラー: {e}")
        for w in rep.warnings:
            print(f"  警告: {w}")
        failed |= bool(rep.errors)
    return 1 if failed else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
