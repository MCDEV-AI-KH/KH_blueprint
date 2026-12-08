"""読み取り → 変換 → リージョン書き込み → 読み戻し を、自作の試験データと仮のワールドで通す。

本物の 26.1.2 のワールドではない（チャンクの形は 1.18 以降の形式を手で作ったもの）。
本物のワールドでの確認は HANDOFF.md の手順で PC で行う。

    python city/tests/test_pipeline.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from nbtlib import Compound, List, String, Int, Byte, Long, File

CITY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CITY / "tools"))
import anvil  # noqa: E402


def flat_chunk(cx, cz):
    secs = []
    for sy in range(-4, 20):
        if sy == -4:
            idx = np.zeros(4096, np.int32)
            pal = ["minecraft:bedrock", "minecraft:gravel", "minecraft:water"]
            for y in range(16):
                idx[y * 256:(y + 1) * 256] = 0 if y == 0 else 1 if y == 1 else 2
            bs = Compound({"palette": List[Compound]([anvil.state_entry(p) for p in pal]), "data": anvil.pack(idx, 3)})
        elif sy == -3:
            idx = np.zeros(4096, np.int32)
            idx[5 * 256:] = 1   # Y-48..-43 は水, その上（-42 以上）は空気... ここでは y=0..4 水, 5.. 空気
            idx[:5 * 256] = 0
            idx[5 * 256:6 * 256] = 0
            idx[6 * 256:] = 1
            pal = ["minecraft:water", "minecraft:air"]
            bs = Compound({"palette": List[Compound]([anvil.state_entry(p) for p in pal]), "data": anvil.pack(idx, 2)})
        else:
            bs = Compound({"palette": List[Compound]([anvil.state_entry("minecraft:air")])})
        secs.append(Compound({"Y": Byte(sy), "block_states": bs,
                              "biomes": Compound({"palette": List[String]([String("minecraft:plains")])})}))
    return File({"DataVersion": Int(9999), "xPos": Int(cx), "zPos": Int(cz), "yPos": Int(-4),
                 "Status": String("minecraft:full"), "LastUpdate": Long(0), "sections": List[Compound](secs),
                 "block_entities": List[Compound](), "isLightOn": Byte(1)})


def test_flat_chunk_layers():
    ce = anvil.ChunkEdit(flat_chunk(0, 0))
    assert ce.get(0, -64, 0) == "minecraft:bedrock"
    assert ce.get(0, -63, 0) == "minecraft:gravel"
    assert ce.get(0, -43, 0) == "minecraft:water"
    assert ce.get(0, -42, 0) == "minecraft:air"


def test_pack_roundtrip():
    rng = np.random.default_rng(0)
    for n in (2, 5, 16, 17, 300):
        idx = rng.integers(0, n, 4096)
        assert (anvil.unpack(anvil.pack(idx, n), n) == idx).all()


def run(world_dir=None, keep=False):
    tmp = Path(world_dir or tempfile.mkdtemp())
    world = tmp / "TestWorld"
    rd = world / "dimensions/minecraft/overworld/region"
    rd.mkdir(parents=True, exist_ok=True)
    reg = anvil.Region(rd / "r.0.0.mca")
    reg.put(0, 0, flat_chunk(0, 0))
    reg.save()
    subprocess.check_call([sys.executable, str(CITY / "tests/make_fixture.py")])
    subprocess.check_call([sys.executable, str(CITY / "tools/write_world.py"), "--world", str(world), "--force",
                           "--gml", str(CITY / "tests/fixtures/sample_bldg.gml"),
                           "--land-box", "2990", "4990", "3340", "5130", "--report", str(tmp / "report.json")])
    # 読み戻し: 超高層の屋上（地面 標高4m → 1階の床 Y-38、高さ170 → 屋根 Y131）。中は空洞
    r = anvil.Region(rd / f"r.{3000 >> 9}.{5000 >> 9}.mca")
    ce = anvil.ChunkEdit(r.get((3020 >> 4) & 31, (5025 >> 4) & 31))
    assert ce.get(3020 & 15, 131, 5025 & 15) == "minecraft:light_gray_concrete"
    assert ce.get(3020 & 15, 100, 5025 & 15) == "minecraft:air"
    assert ce.get(3020 & 15, -50, 5025 & 15) == "minecraft:stone"       # 陸地は埋まっている
    print("ok pipeline", world)
    return world


def test_pipeline():
    run()


if __name__ == "__main__":
    test_flat_chunk_layers(); print("ok layers")
    test_pack_roundtrip(); print("ok pack")
    run(sys.argv[1] if len(sys.argv) > 1 else None)
