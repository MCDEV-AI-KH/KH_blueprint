"""外壁に見えるブロックを色の系統ごとに数え、街の色の目標（config/world.json の color_mix）と比べる。

目標は、ゆうさんが撮った写真 2 枚（三田から見た内陸の街並み、レインボーブリッジから見た晴海の湾岸。2026-12-08）の全体の色合いから決めた。
写真は色の参考だけに使い、形や位置には使っていない。写真そのものはリポジトリに入れない。
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import numpy as np

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import coords  # noqa: E402

FAMILY = [
    ("glass", ("_stained_glass", "minecraft:glass")),
    ("white", ("white_concrete", "smooth_quartz", "quartz_block", "quartz_pillar", "iron_block", "smooth_stone", "calcite", "polished_diorite")),
    ("beige", ("sandstone", "white_terracotta", "birch_planks")),
    ("brick", ("bricks", "minecraft:terracotta", "brown_terracotta", "brown_concrete", "red_concrete", "orange_concrete", "dark_oak_planks")),
    ("dark", ("black_concrete", "gray_terracotta", "cyan_terracotta", "black_wool", "blackstone")),
    ("gray", ("light_gray_concrete", "gray_concrete", "andesite", "stone_bricks", "light_gray_terracotta", "minecraft:stone")),
]


def family(block: str) -> str:
    for name, keys in FAMILY:
        if any(k in block for k in keys):
            return name
    return "other"


def mix(voxes):
    """東西南北の4方向から水平に見たとき、最初に当たるブロックを系統ごとに数える。割合を返す。"""
    c = Counter()
    for v in voxes:
        b = v.blocks
        solid = b > 1
        for axis in (1, 2):                       # z 方向・x 方向
            for flip in (False, True):
                s = np.flip(solid, axis) if flip else solid
                bb = np.flip(b, axis) if flip else b
                hit = s.any(axis=axis)
                first = s.argmax(axis=axis)
                vals = np.take_along_axis(bb, np.expand_dims(first, axis), axis).squeeze(axis)[hit]
                for k, n in zip(*np.unique(vals, return_counts=True)):
                    c[family(v.palette[k])] += int(n)
    tot = sum(c.values()) or 1
    return {k: c[k] / tot for k in sorted(c)}


def report(voxes, area="inland", out=print):
    got = mix(voxes)
    tgt = coords.config()["color_mix"]["target"][area]
    out(f"色の系統   実際   目標（{area}）")
    for k in sorted(set(got) | set(tgt), key=lambda k: -tgt.get(k, 0)):
        g, t = got.get(k, 0), tgt.get(k)
        flag = "" if t is None or abs(g - t) <= 0.08 else ("  ← 多い" if g > t else "  ← 少ない")
        out(f"  {k:6s} {g * 100:5.0f}%  {'' if t is None else f'{t * 100:4.0f}%'}{flag}")
    return got
