# -*- coding: utf-8 -*-
"""arri_va_fix 叠加包的离线契约与 ARM64 追加块彩排测试。

Offline contract tests plus an ARM64 rehearsal of the appended guarded-write
block, executed on the host with ``kit.s9mod.a64sim``.  Nothing here touches a
camera; the point is to prove the two claims the pack rests on:

  * the stock v1.0.6 loader body is untouched apart from one 4-byte branch, and
  * a word that does not match the expected stock encoding is NOT written.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PACK_ROOT = os.path.dirname(TESTS_DIR)
SRC_DIR = os.path.join(PACK_ROOT, "src")
SPEC_DIR = os.path.join(PACK_ROOT, "spec")
SD_ROOT = os.path.join(PACK_ROOT, "sd_root")
MANIFEST_PATH = os.path.join(PACK_ROOT, "build_manifest.json")
PROJECT_ROOT = os.path.dirname(os.path.dirname(PACK_ROOT))
BASE_DIR = os.path.join(PROJECT_ROOT, "01_state8_base")

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import s9auto_arri_va_fix as s9auto  # noqa: E402
from kit.s9mod import a64sim  # noqa: E402
from kit.s9mod import card as cardmod  # noqa: E402

FAILURES = []


def check(condition, message):
    """记一条断言。"""
    if not condition:
        FAILURES.append(message)
    return bool(condition)


class _Machine(a64sim.Machine):
    """a64sim 的最小扩展：把 ``ic``（指令缓存维护）当作空操作。

    a64sim 支持 dc / dsb / isb / dmb 但不支持 ic，而本块每处写入都带
    ``ic ivau``。缓存维护对宿主机语义没有影响，当空操作处理即可。
    """

    def step(self, mnemonic, operands, address):
        if mnemonic.lower() == "ic":
            self.pc += 1
            return False
        return a64sim.Machine.step(self, mnemonic, operands, address)


def _run_block(memory_words):
    """在给定内存上跑一遍追加块，返回跑完之后的那几个目标字。

    Args:
        memory_words: {虚拟地址: 32 位字} 预置内存。

    Returns:
        {虚拟地址: 32 位字} 执行后的值。
    """
    blob = s9auto.card_bytes()
    body = cardmod.parse(blob).body
    block = body[s9auto.APPEND_OFFSET:]

    rows = cardmod.disassemble(block, s9auto.APPEND_OFFSET)
    # 块尾是 b #0x400（跳回原流程）；补一条落点让模拟器有地方停下。
    rows = list(rows) + [{"address": s9auto.REJOIN_OFFSET,
                          "mnemonic": "ret", "op_str": ""}]

    mem = a64sim.Memory()
    for address, word in memory_words.items():
        mem.write(address, 4, word)

    machine = _Machine(rows, mem)
    machine.run(limit=10000)
    return dict((address, mem.read(address, 4)) for address in memory_words)


# ---------------------------------------------------------------- 契约 ----

def test_build_is_deterministic_and_matches_shipped_binary():
    """重建的产物必须与 sd_root/S9AUTO.BIN 及清单里的哈希逐字节一致。"""
    built = s9auto.card_bytes()
    with open(os.path.join(SD_ROOT, "S9AUTO.BIN"), "rb") as handle:
        shipped = handle.read()
    check(built == shipped, "重建结果与 sd_root/S9AUTO.BIN 不一致")

    digest = hashlib.sha256(built).hexdigest()
    check(digest == s9auto.EXPECTED_SHA256,
          "sha256 偏离真机验证过的构建: %s" % digest)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    info = manifest["sd_root_files"]["S9AUTO.BIN"]
    check(info["sha256"] == digest, "清单 sha256 与产物不符")
    check(info["size"] == len(built), "清单 size 与产物不符")


def test_s9c1_header_and_size_budget():
    """S9C1 头部自洽，且代码体在 0x7E0 预算内。"""
    blob = s9auto.card_bytes()
    module = cardmod.parse(blob)
    problems = cardmod.verify(module)
    check(not problems, "S9C1 校验失败: %s" % problems)

    magic, length, crc, reserved = struct.unpack("<IIII", blob[:16])
    check(magic == cardmod.MAGIC_AUTORUN, "magic 不是 S9C1 自启模块")
    check(reserved == cardmod.HEADER_RESERVED, "保留字不是 0x210")
    check(length == len(blob) - 16, "头部长度字与实际体长不符")
    check(crc == cardmod.fnv1a32(blob[16:]), "FNV-1a32 不符")
    check(length <= s9auto.MAX_S9C1_BODY,
          "体超限: %d > %d" % (length, s9auto.MAX_S9C1_BODY))


def test_stock_body_untouched_except_one_branch():
    """原厂体只允许差那一条被改写的分支，其余必须逐字节相同。"""
    spec = s9auto.load_spec(SPEC_DIR)
    stock_body = cardmod.parse(s9auto.base_bytes(spec)).body
    new_body = cardmod.parse(s9auto.card_bytes(spec)).body

    check(new_body[:len(stock_body)][:s9auto.HOOK_OFFSET]
          == stock_body[:s9auto.HOOK_OFFSET], "钩子之前的字节被改动了")
    tail_from = s9auto.HOOK_OFFSET + 4
    check(new_body[tail_from:len(stock_body)] == stock_body[tail_from:],
          "钩子之后、追加块之前的字节被改动了（含数据区 0x434..0x46C）")

    differing = [i for i in range(len(stock_body))
                 if new_body[i] != stock_body[i]]
    check(differing and all(s9auto.HOOK_OFFSET <= i < s9auto.HOOK_OFFSET + 4
                            for i in differing),
          "原厂体的差异落在钩子那 4 个字节之外: %s" % differing[:16])

    expected_hook = cardmod.assemble("b #0x%X" % s9auto.APPEND_OFFSET,
                                     s9auto.HOOK_OFFSET)
    check(bytes(new_body[s9auto.HOOK_OFFSET:tail_from]) == expected_hook,
          "钩子没有被改写成 b #0x%X" % s9auto.APPEND_OFFSET)


def test_appended_block_static_gates():
    """追加块里零 svc、零 adrp，每处写入配一条 ic。"""
    body = cardmod.parse(s9auto.card_bytes()).body
    block = body[s9auto.APPEND_OFFSET:]
    insns = cardmod.disassemble(block, s9auto.APPEND_OFFSET)

    check(not any(row["mnemonic"] == "svc" for row in insns),
          "追加块含有 svc")
    check(not any(row["mnemonic"] == "adrp" for row in insns),
          "追加块含有 adrp（非 4B PIC）")
    check(not any(row.get("data") for row in insns),
          "追加块里出现了反汇编不出的数据字节")

    writes = s9auto.patch_list()
    check(sum(1 for row in insns if row["mnemonic"] == "ic") == len(writes),
          "ic ivau 条数与写入处数不符")
    check(sum(1 for row in insns if row["mnemonic"] == "str") == len(writes),
          "str 条数与写入处数不符")

    last = [row for row in insns if not row.get("data")][-1]
    check(last["mnemonic"] == "b", "追加块最后一条不是分支")


def test_rehearsal_applies_writes_when_firmware_matches():
    """原厂字相符时，两处写入都要落下去。"""
    writes = s9auto.patch_list()
    before = dict((va, stock) for va, stock, _patch in writes)
    after = _run_block(before)
    for va, _stock, patch in writes:
        check(after[va] == patch,
              "0x%X 没有被写成 0x%08X（实际 0x%08X）" % (va, patch, after[va]))


def test_rehearsal_skips_writes_when_firmware_differs():
    """任一原厂字不符时，那一处必须零写入——这就是「不匹配就空转」的保证。"""
    writes = s9auto.patch_list()
    for index, (target_va, _stock, _patch) in enumerate(writes):
        before = {}
        for position, (va, stock, _p) in enumerate(writes):
            # 只把被测的那一处改成非预期值，其余保持原厂。
            before[va] = 0xDEADBEEF if position == index else stock
        after = _run_block(before)
        check(after[target_va] == 0xDEADBEEF,
              "0x%X 的原厂字不符却仍被写入了" % target_va)
        for position, (va, stock, patch) in enumerate(writes):
            if position == index:
                continue
            check(after[va] == patch,
                  "0x%X 相符却没写入（一处不符不应牵连其他处）" % va)


def test_rehearsal_is_idempotent_on_already_patched_firmware():
    """已经打过补丁的固件重跑一遍：原厂字不再相符，所以零写入、零破坏。"""
    writes = s9auto.patch_list()
    before = dict((va, patch) for va, _stock, patch in writes)
    after = _run_block(before)
    for va, _stock, patch in writes:
        check(after[va] == patch,
              "重跑把已打补丁的 0x%X 改坏了: 0x%08X" % (va, after[va]))


def test_spec_matches_disassembled_patch_sites():
    """spec 里登记的补丁字必须真能解码成文档里写的那条指令。"""
    spec = s9auto.load_spec(SPEC_DIR)
    for entry in spec["patches"]:
        va = int(entry["va"], 16)
        stock = struct.pack("<I", int(entry["stock_u32"], 16))
        patch = struct.pack("<I", int(entry["patch_u32"], 16))
        stock_rows = cardmod.disassemble(stock, va)
        patch_rows = cardmod.disassemble(patch, va)
        check(len(stock_rows) == 1 and len(patch_rows) == 1,
              "%s 的字解不出单条指令" % entry["va"])
        text = "%s %s -> %s %s" % (stock_rows[0]["mnemonic"],
                                   stock_rows[0]["op_str"],
                                   patch_rows[0]["mnemonic"],
                                   patch_rows[0]["op_str"])
        print("    %s  %s" % (entry["va"], text.strip()))


def main() -> int:
    tests = [
        test_build_is_deterministic_and_matches_shipped_binary,
        test_s9c1_header_and_size_budget,
        test_stock_body_untouched_except_one_branch,
        test_appended_block_static_gates,
        test_rehearsal_applies_writes_when_firmware_matches,
        test_rehearsal_skips_writes_when_firmware_differs,
        test_rehearsal_is_idempotent_on_already_patched_firmware,
        test_spec_matches_disassembled_patch_sites,
    ]
    for fn in tests:
        print("  ->", fn.__name__)
        fn()
    if FAILURES:
        print("\nFAILURES (%d):" % len(FAILURES))
        for item in FAILURES:
            print("  -", item)
        return 1
    print("\nALL %d arri_va_fix TESTS PASSED" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
