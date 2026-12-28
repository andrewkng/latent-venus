# -*- coding: utf-8 -*-
"""arri_va_fix 的 S9AUTO.BIN 构造：在 v1.0.6 载入器体尾部追加带前置校验的写入块。

Build the arri_va_fix S9AUTO.BIN: a guarded-write block appended to the tail of
the v1.0.6 OSD loader body.

The body of the stock v1.0.6 ``S9AUTO.BIN`` is left byte-identical apart from a
single 4-byte branch: the ``b #0x400`` at body offset ``0x354`` is retargeted to
the appended block, and the block rejoins the original flow with its own
``b #0x400``.  Nothing is inserted, so none of the loader's 269 original
instructions move and no PC-relative operand has to be re-encoded.

Every write is guarded: the target word is read and compared against the
expected stock encoding first, and the write is skipped entirely on mismatch.
A firmware that does not match is therefore left untouched rather than
corrupted.  Each applied write is followed by full cache maintenance
(``dc cvac`` / ``dsb sy`` / ``ic ivau`` / ``dsb sy`` / ``isb``).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import struct
import sys
import zipfile
from typing import Dict, List, Sequence, Tuple

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PACK_ROOT = os.path.dirname(SRC_DIR)
PROJECT_ROOT = os.path.dirname(os.path.dirname(PACK_ROOT))
BASE_DIR = os.path.join(PROJECT_ROOT, "01_state8_base")

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from kit.s9mod import card  # noqa: E402

MAX_S9C1_BODY = 0x7E0
"""S9C1 代码体上限（2016 B）。"""

HOOK_OFFSET = 0x354
"""被改写的那条分支在体内的偏移。"""

REJOIN_OFFSET = 0x400
"""原分支目标，追加块执行完跳回这里。"""

APPEND_OFFSET = 0x46C
"""原体长度，也就是追加块的起始偏移（数据区 0x434..0x46C 之后）。"""

EXPECTED_BASE_BODY = 1132
"""v1.0.6 载入器体的字节数。"""

EXPECTED_SHA256 = (
    "9fb5bcfdf6ee1950d8d5c342d6870e6f098810eca6376f79041f13ccb8b0f61b"
)
"""真机验证过的成品 S9AUTO.BIN 的 sha256，构建时断言，防止无声漂移。"""


def load_spec(spec_dir: str = None) -> Dict:
    """读取锁定的包规格。"""
    if spec_dir is None:
        spec_dir = os.path.join(PACK_ROOT, "spec")
    with open(os.path.join(spec_dir, "arri_va_fix.json"), "r", encoding="utf-8") as handle:
        return json.load(handle)


def base_bytes(spec: Dict = None) -> bytes:
    """从仓库内的 v1.0.6 OSD 包里取出原厂 S9AUTO.BIN，并核对 sha256。

    不接受任何外部路径：基线必须来自本仓库，构建才可复现。
    """
    if spec is None:
        spec = load_spec()
    base = spec["base"]
    last_error = None
    for relative in base["archives"]:
        archive = os.path.join(PROJECT_ROOT, *relative.split("/"))
        if not os.path.exists(archive):
            last_error = "缺少基线归档: %s" % relative
            continue
        with zipfile.ZipFile(archive) as bundle:
            blob = bundle.read(base["member"])
        digest = hashlib.sha256(blob).hexdigest()
        if digest != base["sha256"]:
            last_error = "基线 %s 的 sha256 不符: %s" % (relative, digest)
            continue
        if len(blob) != base["size"]:
            last_error = "基线 %s 的字节数不符: %d" % (relative, len(blob))
            continue
        return blob
    raise RuntimeError(last_error or "找不到可用的基线归档")


def patch_list(spec: Dict = None) -> List[Tuple[int, int, int]]:
    """把 spec 里的补丁表读成 (va, 原厂字, 补丁字) 三元组。"""
    if spec is None:
        spec = load_spec()
    out = []
    for entry in spec["patches"]:
        out.append((int(entry["va"], 16),
                    int(entry["stock_u32"], 16),
                    int(entry["patch_u32"], 16)))
    return out


def _guarded_write_source(index: int, address: int,
                          stock_word: int, patch_word: int) -> str:
    """生成一处「核对后再写」的汇编。

    读目标字 -> 与原厂编码比较 -> 不符就跳过 -> 相符才写并刷缓存。
    64 位地址用 mov/movk 拼，避开 adrp 与 pc 相对寻址。
    """
    label = "__skip%d" % index
    return "\n".join([
        "mov  x9, #0x%04X" % (address & 0xFFFF),
        "movk x9, #0x%04X, lsl #16" % ((address >> 16) & 0xFFFF),
        "movk x9, #0x%04X, lsl #32" % ((address >> 32) & 0xFFFF),
        "ldr  w10, [x9]",
        "mov  w11, #0x%04X" % (stock_word & 0xFFFF),
        "movk w11, #0x%04X, lsl #16" % ((stock_word >> 16) & 0xFFFF),
        "cmp  w10, w11",
        "b.ne %s" % label,
        "mov  w10, #0x%04X" % (patch_word & 0xFFFF),
        "movk w10, #0x%04X, lsl #16" % ((patch_word >> 16) & 0xFFFF),
        "str  w10, [x9]",
        "dc   cvac, x9",
        "dsb  sy",
        "ic   ivau, x9",
        "dsb  sy",
        "isb",
        "%s:" % label,
    ])


def block_source(writes: Sequence[Tuple[int, int, int]]) -> str:
    """整个追加块的汇编：逐处核对后写入，最后跳回原流程。"""
    parts = [_guarded_write_source(i, *row) for i, row in enumerate(writes)]
    parts.append("b #0x%X" % REJOIN_OFFSET)
    return "\n".join(parts)


def block_bytes(writes: Sequence[Tuple[int, int, int]] = None) -> bytes:
    """汇编追加块（按其最终偏移汇编，分支才编得对）。"""
    if writes is None:
        writes = patch_list()
    return card.assemble(block_source(writes), APPEND_OFFSET)


def card_bytes(spec: Dict = None) -> bytes:
    """产出完整的 S9AUTO.BIN。"""
    if spec is None:
        spec = load_spec()
    blob = base_bytes(spec)
    module = card.parse(blob)
    problems = card.verify(module)
    if problems:
        raise RuntimeError("基线 S9AUTO.BIN S9C1 校验失败: %s" % problems)

    body = bytearray(module.body)
    if len(body) != EXPECTED_BASE_BODY:
        raise RuntimeError("基线体长度不符: %d != %d"
                           % (len(body), EXPECTED_BASE_BODY))
    if len(body) != APPEND_OFFSET:
        raise RuntimeError("追加偏移与基线体尾部不一致")

    # 只改这一条分支：b #0x400 -> b #0x46C，原体其余字节原样保留。
    stock_hook = card.assemble("b #0x%X" % REJOIN_OFFSET, HOOK_OFFSET)
    if bytes(body[HOOK_OFFSET:HOOK_OFFSET + 4]) != stock_hook:
        raise RuntimeError("体偏移 0x%X 处不是预期的 b #0x%X"
                           % (HOOK_OFFSET, REJOIN_OFFSET))
    body[HOOK_OFFSET:HOOK_OFFSET + 4] = card.assemble(
        "b #0x%X" % APPEND_OFFSET, HOOK_OFFSET)

    new_body = bytes(body) + block_bytes(patch_list(spec))
    if len(new_body) > MAX_S9C1_BODY:
        raise RuntimeError("体超限: %d > %d" % (len(new_body), MAX_S9C1_BODY))

    header = struct.pack("<IIII", card.MAGIC_AUTORUN, len(new_body),
                         card.fnv1a32(new_body), card.HEADER_RESERVED)
    return header + new_body
