"""KHB の式（docs/spec/source-format.md の 4.2）の字句解析・構文解析・評価。

コンパイラと検査ツールで共用する。Java 版を作るときも、この規則に合わせる。
"""
from __future__ import annotations

import re

FUNCTIONS = {"min", "max", "abs", "clamp", "hash"}
CONSTANTS = {"true", "false"}
SIZE_NAMES = {"sx", "sy", "sz"}
RESERVED = FUNCTIONS | CONSTANTS | SIZE_NAMES

INT_MIN, INT_MAX = -(2 ** 31), 2 ** 31 - 1


class ExprError(Exception):
    pass


_TOKEN = re.compile(r"\s*(?:(\d+)|([a-z_][a-z0-9_]*)|(&&|\|\||==|!=|<=|>=|[-+*/%()<>!?:,]))")


def tokenize(src: str):
    pos, out = 0, []
    src = src.rstrip()
    while pos < len(src):
        m = _TOKEN.match(src, pos)
        if not m or m.end() == pos:
            raise ExprError(f"式「{src}」の {pos + 1} 文字目が読めない")
        num, name, op = m.groups()
        if num is not None:
            out.append(("num", int(num)))
        elif name is not None:
            out.append(("name", name))
        else:
            out.append(("op", op))
        pos = m.end()
    out.append(("end", None))
    return out


# 二項演算子の優先順位（大きいほど強い）
_BINARY = {
    "||": 1, "&&": 2,
    "==": 3, "!=": 3,
    "<": 4, "<=": 4, ">": 4, ">=": 4,
    "+": 5, "-": 5,
    "*": 6, "/": 6, "%": 6,
}


class _Parser:
    def __init__(self, src):
        self.src = src
        self.toks = tokenize(src)
        self.i = 0

    def peek(self):
        return self.toks[self.i]

    def take(self):
        t = self.toks[self.i]
        self.i += 1
        return t

    def expect(self, op):
        t = self.take()
        if t != ("op", op):
            raise ExprError(f"式「{self.src}」: 「{op}」が必要")

    def parse(self):
        node = self.ternary()
        if self.peek()[0] != "end":
            raise ExprError(f"式「{self.src}」: 余分なものがある（{self.peek()[1]}）")
        return node

    def ternary(self):
        cond = self.binary(1)
        if self.peek() == ("op", "?"):
            self.take()
            a = self.ternary()
            self.expect(":")
            b = self.ternary()
            return ("?", cond, a, b)
        return cond

    def binary(self, min_prec):
        left = self.unary()
        while True:
            t = self.peek()
            if t[0] != "op" or t[1] not in _BINARY or _BINARY[t[1]] < min_prec:
                return left
            self.take()
            right = self.binary(_BINARY[t[1]] + 1)
            left = ("bin", t[1], left, right)

    def unary(self):
        t = self.peek()
        if t in (("op", "-"), ("op", "!")):
            self.take()
            return ("un", t[1], self.unary())
        return self.primary()

    def primary(self):
        t = self.take()
        if t[0] == "num":
            return ("num", t[1])
        if t[0] == "name":
            if t[1] in CONSTANTS:
                return ("bool", t[1] == "true")
            if self.peek() == ("op", "("):
                if t[1] not in FUNCTIONS:
                    raise ExprError(f"式「{self.src}」: 知らない関数 {t[1]}")
                self.take()
                args = []
                if self.peek() != ("op", ")"):
                    args.append(self.ternary())
                    while self.peek() == ("op", ","):
                        self.take()
                        args.append(self.ternary())
                self.expect(")")
                return ("call", t[1], args)
            return ("var", t[1])
        if t == ("op", "("):
            node = self.ternary()
            self.expect(")")
            return node
        raise ExprError(f"式「{self.src}」: ここに {t[1]!r} は書けない")


_cache: dict[str, tuple] = {}


def parse(src: str):
    if src not in _cache:
        _cache[src] = _Parser(src).parse()
    return _cache[src]


def names(node) -> set[str]:
    """式で使っている変数名（関数名・true/false を除く）"""
    kind = node[0]
    if kind == "var":
        return {node[1]}
    if kind in ("num", "bool"):
        return set()
    if kind == "un":
        return names(node[2])
    if kind == "bin":
        return names(node[2]) | names(node[3])
    if kind == "?":
        return names(node[1]) | names(node[2]) | names(node[3])
    if kind == "call":
        out = set()
        for a in node[2]:
            out |= names(a)
        return out
    raise AssertionError(kind)


def _int(v, src):
    if isinstance(v, bool):
        raise ExprError(f"式「{src}」: 真偽値を数として使っている")
    if not (INT_MIN <= v <= INT_MAX):
        raise ExprError(f"式「{src}」: 32bit 整数の範囲を超えた（{v}）")
    return v


def _truth(v):
    return v if isinstance(v, bool) else v != 0


def fnv_hash(args) -> int:
    h = 0x811C9DC5
    for a in args:
        for b in (a & 0xFFFFFFFF).to_bytes(4, "little"):
            h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h & 0x7FFFFFFF


def _eval(node, env, src):
    kind = node[0]
    if kind == "num":
        return _int(node[1], src)
    if kind == "bool":
        return node[1]
    if kind == "var":
        if node[1] not in env:
            raise ExprError(f"式「{src}」: 知らない名前 {node[1]}")
        return env[node[1]]
    if kind == "un":
        v = _eval(node[2], env, src)
        return _int(-_int(v, src), src) if node[1] == "-" else not _truth(v)
    if kind == "?":
        return _eval(node[2] if _truth(_eval(node[1], env, src)) else node[3], env, src)
    if kind == "call":
        fn = node[1]
        args = [_int(_eval(a, env, src), src) for a in node[2]]
        if fn in ("min", "max"):
            if not args:
                raise ExprError(f"式「{src}」: {fn} に引数が無い")
            return min(args) if fn == "min" else max(args)
        if fn == "abs":
            if len(args) != 1:
                raise ExprError(f"式「{src}」: abs の引数は 1 つ")
            return _int(abs(args[0]), src)
        if fn == "clamp":
            if len(args) != 3:
                raise ExprError(f"式「{src}」: clamp の引数は 3 つ")
            return max(args[1], min(args[2], args[0]))
        if fn == "hash":
            if not args:
                raise ExprError(f"式「{src}」: hash に引数が無い")
            return fnv_hash(args)
        raise AssertionError(fn)
    if kind == "bin":
        op = node[1]
        if op == "&&":
            return _truth(_eval(node[2], env, src)) and _truth(_eval(node[3], env, src))
        if op == "||":
            return _truth(_eval(node[2], env, src)) or _truth(_eval(node[3], env, src))
        a, b = _eval(node[2], env, src), _eval(node[3], env, src)
        if op in ("==", "!="):
            eq = (a == b) if isinstance(a, bool) == isinstance(b, bool) else False
            return eq if op == "==" else not eq
        a, b = _int(a, src), _int(b, src)
        if op == "+":
            return _int(a + b, src)
        if op == "-":
            return _int(a - b, src)
        if op == "*":
            return _int(a * b, src)
        if op in ("/", "%"):
            if b == 0:
                raise ExprError(f"式「{src}」: 0 で割った")
            return _int(a // b if op == "/" else a % b, src)
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
    raise AssertionError(kind)


def evaluate(value, env):
    """JSON の値（整数・真偽値・式の文字列）を評価する"""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return _int(value, str(value))
    if isinstance(value, str):
        return _eval(parse(value), env, value)
    raise ExprError(f"式として読めない値: {value!r}")


def evaluate_int(value, env):
    v = evaluate(value, env)
    if isinstance(v, bool):
        raise ExprError(f"整数が必要なところに真偽値がある: {value!r}")
    return v


def evaluate_cond(value, env):
    return _truth(evaluate(value, env))
