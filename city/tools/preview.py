"""ブロックの塊をざっくり画像にする（等角図）。ゲームを開かずに外観を確かめるため。

    from preview import render_iso
    render_iso([vox, ...], "out.png", night=False)

色は代表的なブロックだけ表にしてある（無いものは灰色）。正確な見た目はゲーム内で確かめる。
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

C = {
    "white_concrete": (207, 213, 214), "light_gray_concrete": (125, 125, 115), "gray_concrete": (54, 57, 61),
    "black_concrete": (8, 10, 15), "brown_concrete": (96, 59, 31), "red_concrete": (142, 32, 32),
    "blue_concrete": (44, 46, 143), "yellow_concrete": (240, 175, 21), "green_concrete": (73, 91, 36),
    "orange_concrete": (224, 97, 0), "cyan_terracotta": (86, 91, 91), "brown_terracotta": (77, 51, 35),
    "white_terracotta": (209, 178, 161), "light_gray_terracotta": (135, 106, 97), "gray_terracotta": (57, 42, 35),
    "terracotta": (152, 94, 67), "smooth_quartz": (235, 229, 222), "quartz_block": (235, 229, 222),
    "smooth_sandstone": (223, 214, 170), "cut_sandstone": (217, 206, 159), "smooth_stone": (158, 158, 158),
    "stone_bricks": (122, 121, 122), "bricks": (150, 97, 83), "polished_andesite": (132, 134, 133),
    "iron_block": (220, 220, 220), "dark_oak_planks": (66, 43, 20), "stone": (125, 125, 125),
    "light_blue_stained_glass": (102, 153, 216), "cyan_stained_glass": (76, 127, 153), "gray_stained_glass": (76, 76, 76),
    "light_gray_stained_glass": (153, 153, 153), "black_stained_glass": (25, 25, 25), "brown_stained_glass": (102, 76, 51),
    "sea_lantern": (172, 199, 190), "glowstone": (171, 131, 84), "black_wool": (20, 21, 25), "water": (44, 70, 160),
    "gravel": (131, 127, 126), "bedrock": (85, 85, 85),
}
LIGHTS = {"sea_lantern", "glowstone"}


def color(block: str, night=False):
    n = block.split("[")[0].replace("minecraft:", "")
    c = C.get(n, (128, 128, 128))
    if night:
        return (255, 214, 140) if n in LIGHTS else tuple(int(v * 0.18) for v in c)
    return c


def render_iso(voxes, path, night=False, s=3, bg=(235, 238, 242)):
    """voxes: origin と blocks と palette を持つもの（voxelize.Vox）。"""
    cubes = []
    for v in voxes:
        b = v.blocks
        solid = b > 1
        pad = np.pad(solid, 1)
        exposed = solid & ~(pad[2:, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] & pad[1:-1, 1:-1, 2:])
        ys, zs, xs = np.nonzero(exposed)
        x0, y0, z0 = v.origin
        for y, z, x in zip(ys, zs, xs):
            cubes.append((x + x0, y + y0, z + z0, v.palette[b[y, z, x]]))
    if not cubes:
        return
    a = np.array([(c[0], c[1], c[2]) for c in cubes])
    sx = (a[:, 0] - a[:, 2]) * s
    sy = (a[:, 0] + a[:, 2]) * s / 2 - a[:, 1] * s
    W = int(sx.max() - sx.min() + 4 * s); H = int(sy.max() - sy.min() + 4 * s)
    ox, oy = -sx.min() + 2 * s, -sy.min() + 2 * s
    img = Image.new("RGB", (W, H), (12, 14, 24) if night else bg)
    d = ImageDraw.Draw(img)
    order = np.lexsort((a[:, 1], a[:, 0] + a[:, 2]))
    for i in order:
        x, y, z, blk = cubes[i]
        c = color(blk, night)
        px, py = sx[i] + ox, sy[i] + oy
        top = [(px, py - s / 2), (px + s, py), (px, py + s / 2), (px - s, py)]
        left = [(px - s, py), (px, py + s / 2), (px, py + 1.5 * s), (px - s, py + s)]
        right = [(px + s, py), (px, py + s / 2), (px, py + 1.5 * s), (px + s, py + s)]
        d.polygon(top, fill=c)
        d.polygon(left, fill=tuple(int(v * 0.78) for v in c))
        d.polygon(right, fill=tuple(int(v * 0.62) for v in c))
    img.save(path)
    return path


def vox_from_world(world, x1, z1, x2, z2, y1=-62, y2=319):
    """ワールドの範囲を読み出して、render_iso に渡せる形にする（書いた結果をゲームなしで見る）。"""
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import anvil
    from write_world import region_dir
    rd = region_dir(Path(world))
    pal = ["(keep)", "minecraft:air"]
    arr = np.zeros((y2 - y1 + 1, z2 - z1 + 1, x2 - x1 + 1), np.uint16)
    regs = {}
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            key = (cx >> 5, cz >> 5)
            if key not in regs:
                p = rd / f"r.{key[0]}.{key[1]}.mca"
                regs[key] = anvil.Region(p) if p.exists() else None
            if regs[key] is None or not regs[key].has(cx & 31, cz & 31):
                continue
            ce = anvil.ChunkEdit(regs[key].get(cx & 31, cz & 31))
            for sy, (keys, idx) in ce.sec.items():
                lut = []
                for k in keys:
                    k2 = "minecraft:air" if k in ("minecraft:air", "minecraft:water") else k
                    if k2 not in pal:
                        pal.append(k2)
                    lut.append(pal.index(k2))
                blk = np.array(lut, np.uint16)[idx].reshape(16, 16, 16)  # y, z, x
                for ly in range(16):
                    y = sy * 16 + ly
                    if not (y1 <= y <= y2):
                        continue
                    xa, xb = max(x1, cx * 16), min(x2, cx * 16 + 15)
                    za, zb = max(z1, cz * 16), min(z2, cz * 16 + 15)
                    if xa > xb or za > zb:
                        continue
                    arr[y - y1, za - z1:zb - z1 + 1, xa - x1:xb - x1 + 1] = blk[ly, za - cz * 16:zb - cz * 16 + 1, xa - cx * 16:xb - cx * 16 + 1]
    return SimpleNamespace(origin=(x1, y1, z1), blocks=arr, palette=pal)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ワールドの範囲を等角図の PNG にする")
    ap.add_argument("--world", required=True)
    ap.add_argument("--box", nargs=4, type=int, required=True, metavar=("X1", "Z1", "X2", "Z2"))
    ap.add_argument("--out", default="preview.png")
    ap.add_argument("--night", action="store_true")
    ap.add_argument("--scale", type=int, default=3)
    a = ap.parse_args()
    v = vox_from_world(a.world, *a.box)
    print(render_iso([v], a.out, night=a.night, s=a.scale))
