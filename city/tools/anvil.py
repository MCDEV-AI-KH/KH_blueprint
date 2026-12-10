"""Minecraft Java 版（1.18 以降の形式、26.1.2 を想定）のリージョンファイルを読み書きする。

- ゲームが作ったチャンクを読み、セクションのブロックだけを書き換えて戻す。
  DataVersion などほかの項目はそのまま残すので、版ごとの細かい違いに強い。
- まだ作られていないチャンクは、同じワールドの作られたチャンク（超平坦なのでどこも同じ）を
  ひな形に複製して作る（clone_template）。
- 書き換えたチャンクは明るさと高さの地図を消し、ゲームに計算し直させる（手引き 7 章）。

依存: nbtlib（pip install nbtlib）、numpy
"""
from __future__ import annotations

import io
import math
import struct
import time
import zlib
import gzip
from pathlib import Path

import nbtlib
import numpy as np
from nbtlib import Compound, List, String, Int, Byte, Long, LongArray

SECTOR = 4096


# ---- ブロック状態の文字列 ⇄ パレットの項目 ----------------------------------------
def parse_state(s: str):
    """'minecraft:oak_stairs[facing=north,half=top]' → ('minecraft:oak_stairs', {'facing':'north',...})"""
    if "[" in s:
        name, props = s[:-1].split("[", 1)
        return name, dict(p.split("=", 1) for p in props.split(",") if p)
    return s, {}


def state_key(entry) -> str:
    name = str(entry["Name"])
    props = entry.get("Properties")
    if props:
        return name + "[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]"
    return name


def state_entry(s: str):
    name, props = parse_state(s)
    c = Compound({"Name": String(name)})
    if props:
        c["Properties"] = Compound({k: String(v) for k, v in sorted(props.items())})
    return c


# ---- 詰めた long 配列 ------------------------------------------------------------
def unpack(data, n_palette: int, count: int = 4096) -> np.ndarray:
    if n_palette <= 1 or data is None or len(data) == 0:
        return np.zeros(count, np.int32)
    bits = max(4, math.ceil(math.log2(n_palette)))
    per = 64 // bits
    mask = (1 << bits) - 1
    arr = np.asarray(data, dtype=np.int64).view(np.uint64)
    out = np.empty(len(arr) * per, np.int64)
    for i in range(per):
        out[i::per] = ((arr >> np.uint64(i * bits)) & np.uint64(mask)).astype(np.int64)
    return out[:count].astype(np.int32)


def pack(idx: np.ndarray, n_palette: int):
    bits = max(4, math.ceil(math.log2(n_palette)))
    per = 64 // bits
    n = math.ceil(len(idx) / per)
    v = np.zeros(n * per, np.uint64)
    v[:len(idx)] = idx.astype(np.uint64)
    v = v.reshape(n, per)
    out = np.zeros(n, np.uint64)
    for i in range(per):
        out |= v[:, i] << np.uint64(i * bits)
    return LongArray(out.view(np.int64))


# ---- リージョンファイル ----------------------------------------------------------
class Region:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.chunks: dict[tuple[int, int], tuple[int, bytes]] = {}   # (lx, lz) -> (圧縮方式, 生データ)
        self.loaded: dict[tuple[int, int], nbtlib.Compound] = {}
        self.ts: dict[tuple[int, int], int] = {}
        if self.path.exists() and self.path.stat().st_size >= 2 * SECTOR:
            b = self.path.read_bytes()
            for i in range(1024):
                off = int.from_bytes(b[i * 4:i * 4 + 3], "big")
                cnt = b[i * 4 + 3]
                if off == 0 or cnt == 0:
                    continue
                ln = struct.unpack(">I", b[off * SECTOR:off * SECTOR + 4])[0]
                comp = b[off * SECTOR + 4]
                self.chunks[(i % 32, i // 32)] = (comp, b[off * SECTOR + 5:off * SECTOR + 4 + ln])
                self.ts[(i % 32, i // 32)] = struct.unpack(">I", b[SECTOR + i * 4:SECTOR + i * 4 + 4])[0]

    def has(self, lx, lz):
        return (lx, lz) in self.chunks or (lx, lz) in self.loaded

    def get(self, lx, lz):
        if (lx, lz) in self.loaded:
            return self.loaded[(lx, lz)]
        if (lx, lz) not in self.chunks:
            return None
        comp, raw = self.chunks[(lx, lz)]
        if comp & 0x80:
            raise RuntimeError("外部ファイル（.mcc）のチャンクには未対応")
        if comp == 1:
            data = gzip.decompress(raw)
        elif comp == 2:
            data = zlib.decompress(raw)
        elif comp == 3:
            data = raw
        elif comp == 4:
            import lz4.block  # region-file-compression=lz4 のとき
            data = lz4.block.decompress(raw)
        else:
            raise RuntimeError(f"未知の圧縮方式 {comp}")
        nbt = nbtlib.File.parse(io.BytesIO(data))
        self.loaded[(lx, lz)] = nbt
        return nbt

    def put(self, lx, lz, nbt):
        self.loaded[(lx, lz)] = nbt

    def save(self, path: Path | None = None):
        path = Path(path or self.path)
        keys = sorted(set(self.chunks) | set(self.loaded), key=lambda k: k[1] * 32 + k[0])
        header = bytearray(2 * SECTOR)
        body = bytearray()
        sector = 2
        now = int(time.time())
        for k in keys:
            if k in self.loaded:
                buf = io.BytesIO()
                self.loaded[k].write(buf)
                payload = bytes([2]) + zlib.compress(buf.getvalue())
                t = now
            else:
                comp, raw = self.chunks[k]
                payload = bytes([comp]) + raw
                t = self.ts.get(k, now)
            blob = struct.pack(">I", len(payload)) + payload
            n = math.ceil(len(blob) / SECTOR)
            if n > 255:
                raise RuntimeError(f"チャンク {k} が大きすぎる（{n} セクタ）")
            blob += bytes(n * SECTOR - len(blob))
            i = k[1] * 32 + k[0]
            header[i * 4:i * 4 + 3] = sector.to_bytes(3, "big")
            header[i * 4 + 3] = n
            header[SECTOR + i * 4:SECTOR + i * 4 + 4] = struct.pack(">I", t)
            body += blob
            sector += n
        tmp = path.with_suffix(".mca.tmp")
        tmp.write_bytes(bytes(header) + bytes(body))
        tmp.replace(path)


# ---- チャンクの中身を書き換える ----------------------------------------------------
def _root(nbt):
    # nbtlib の版によって File 自体がルートか、"" の子がルート
    return nbt[""] if "" in nbt and "sections" not in nbt else nbt


class ChunkEdit:
    """1チャンク分のブロックを numpy で持ち、最後にセクションへ書き戻す。"""

    def __init__(self, nbt):
        self.nbt = nbt
        self.root = _root(nbt)
        self.sec = {}      # sy -> (palette keys list, idx array 4096)
        self.dirty = set()
        for s in self.root.get("sections", []):
            sy = int(s["Y"])
            bs = s.get("block_states")
            if bs is None:
                continue
            keys = [state_key(e) for e in bs["palette"]]
            self.sec[sy] = (keys, unpack(bs.get("data"), len(keys)))

    def set_column_blocks(self, lx, lz, y0, states):
        """(lx, lz) の y0 から上へ states（ブロック文字列、None は触らない）を置く。"""
        for i, st in enumerate(states):
            if st is not None:
                self.set(lx, y0 + i, lz, st)

    def set(self, lx, y, lz, state: str):
        sy = y >> 4
        if sy not in self.sec:
            self.sec[sy] = (["minecraft:air"], np.zeros(4096, np.int32))
        keys, idx = self.sec[sy]
        try:
            p = keys.index(state)
        except ValueError:
            keys.append(state); p = len(keys) - 1
        idx[((y & 15) * 16 + lz) * 16 + lx] = p
        self.dirty.add(sy)

    def set_many(self, lx, y, lz, states, keys_cache=None):
        """numpy 配列でまとめて置く。lx, y, lz, states は同じ長さ。states はブロック文字列の配列。"""
        sys_ = y >> 4
        for sy in np.unique(sys_):
            m = sys_ == sy
            if sy not in self.sec:
                self.sec[int(sy)] = (["minecraft:air"], np.zeros(4096, np.int32))
            keys, idx = self.sec[int(sy)]
            st = states[m]
            uniq, inv = np.unique(st, return_inverse=True)
            pmap = []
            for u in uniq:
                if u not in keys:
                    keys.append(u)
                pmap.append(keys.index(u))
            pos = (((y[m] & 15) * 16 + lz[m]) * 16 + lx[m])
            idx[pos] = np.array(pmap)[inv]
            self.dirty.add(int(sy))

    def get(self, lx, y, lz) -> str:
        sy = y >> 4
        if sy not in self.sec:
            return "minecraft:air"
        keys, idx = self.sec[sy]
        return keys[idx[((y & 15) * 16 + lz) * 16 + lx]]

    def commit(self):
        if not self.dirty:
            return
        secs = {int(s["Y"]): s for s in self.root.get("sections", [])}
        for sy in sorted(self.dirty):
            keys, idx = self.sec[sy]
            used = np.unique(idx)                        # 使っていない項目を落とす
            keys2 = [keys[u] for u in used]
            remap = np.zeros(len(keys), np.int32); remap[used] = np.arange(len(used))
            idx2 = remap[idx]
            bs = Compound({"palette": List[Compound]([state_entry(k) for k in keys2])})
            if len(keys2) > 1:
                bs["data"] = pack(idx2, len(keys2))
            if sy in secs:
                s = secs[sy]
                s["block_states"] = bs
                for k in ("BlockLight", "SkyLight"):
                    if k in s:
                        del s[k]
            else:
                s = Compound({"Y": Byte(sy), "block_states": bs,
                              "biomes": Compound({"palette": List[String]([String("minecraft:plains")])})})
                self.root["sections"].append(s)
            self.sec[sy] = (keys2, idx2)
        self.root["sections"] = List[Compound](sorted(self.root["sections"], key=lambda s: int(s["Y"])))
        for k in ("Heightmaps",):
            if k in self.root:
                del self.root[k]
        self.root["isLightOn"] = Byte(0)
        self.dirty.clear()


def clone_template(template_nbt, cx, cz):
    """作られていないチャンクを、ひな形のチャンクから作る（超平坦ならどこも同じ中身）。"""
    import copy
    n = copy.deepcopy(template_nbt)
    r = _root(n)
    r["xPos"], r["zPos"] = Int(cx), Int(cz)
    for k in ("block_entities", "entities", "structures"):
        if k in r:
            if k == "structures":
                r[k] = Compound({"References": Compound(), "starts": Compound()})
            else:
                r[k] = List[Compound]()
    r["LastUpdate"] = Long(0)
    r["InhabitedTime"] = Long(0)
    return n


if __name__ == "__main__":
    # 本物のワールドの形を確かめる: python city/tools/anvil.py <ワールド>/dimensions/minecraft/overworld/region/r.0.0.mca
    import sys
    r = Region(Path(sys.argv[1]))
    print("チャンク数", len(r.chunks), "圧縮方式", sorted({c for c, _ in r.chunks.values()}))
    k = next(iter(r.chunks))
    root = _root(r.get(*k))
    print("ルートの項目", sorted(root.keys()))
    print("DataVersion", root.get("DataVersion"), "Status", root.get("Status"), "yPos", root.get("yPos"))
    ce = ChunkEdit(r.get(*k))
    col = [ce.get(0, y, 0) for y in range(-64, -38)]
    print("列 (0,0) の Y-64〜-39:", col)
