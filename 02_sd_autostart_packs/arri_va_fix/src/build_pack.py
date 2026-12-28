# -*- coding: utf-8 -*-
"""构建 arri_va_fix 叠加包（生成 sd_root/S9AUTO.BIN 与 build_manifest.json）。

Build the arri_va_fix overlay pack.  The base S9AUTO.BIN is read out of the
repository's own v1.0.6 OSD archive, so the build is reproducible from a clean
checkout with no external inputs.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PACK_ROOT = os.path.dirname(SRC_DIR)
PROJECT_ROOT = os.path.dirname(os.path.dirname(PACK_ROOT))
BASE_DIR = os.path.join(PROJECT_ROOT, "01_state8_base")

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import s9auto_arri_va_fix as s9auto  # noqa: E402
from kit.s9mod import card  # noqa: E402


def build_all(pack_root: str = PACK_ROOT) -> dict:
    """构建并落盘 sd_root/S9AUTO.BIN 与 build_manifest.json。"""
    spec_dir = os.path.join(pack_root, "spec")
    sd_root = os.path.join(pack_root, "sd_root")
    os.makedirs(sd_root, exist_ok=True)

    spec = s9auto.load_spec(spec_dir)
    auto_bytes = s9auto.card_bytes(spec)

    module = card.parse(auto_bytes)
    problems = card.verify(module)
    if problems:
        raise RuntimeError("S9AUTO.BIN S9C1 校验失败: %s" % problems)
    if len(module.body) > s9auto.MAX_S9C1_BODY:
        raise RuntimeError("S9AUTO.BIN body 超限: %d > %d"
                           % (len(module.body), s9auto.MAX_S9C1_BODY))

    # 静态门禁：追加块里零 svc、零 adrp，且每处写入都带 ic ivau。
    block = module.body[s9auto.APPEND_OFFSET:]
    insns = card.disassemble(block)
    if any(row["mnemonic"] == "svc" for row in insns):
        raise RuntimeError("追加块含有禁止的 svc 指令")
    if any(row["mnemonic"] == "adrp" for row in insns):
        raise RuntimeError("追加块含有禁止的 adrp 指令（非 4B PIC）")
    writes = s9auto.patch_list(spec)
    if sum(1 for row in insns if row["mnemonic"] == "ic") != len(writes):
        raise RuntimeError("追加块的 ic ivau 条数与写入处数不符")

    digest = hashlib.sha256(auto_bytes).hexdigest()
    if digest != s9auto.EXPECTED_SHA256:
        raise RuntimeError("产物 sha256 偏离真机验证过的构建: %s" % digest)

    auto_path = os.path.join(sd_root, "S9AUTO.BIN")
    with open(auto_path, "wb") as handle:
        handle.write(auto_bytes)

    manifest = {
        "pack": spec["pack"],
        "target_firmware": spec["target_firmware"],
        "pack_kind": spec["pack_kind"],
        "overlay_note": spec["overlay_note"],
        "base": spec["base"],
        "sd_root_files": {
            "S9AUTO.BIN": {
                "size": len(auto_bytes),
                "body_size": len(module.body),
                "max_body_size": s9auto.MAX_S9C1_BODY,
                "base_body_size": s9auto.EXPECTED_BASE_BODY,
                "appended_block_size": len(block),
                "sha256": digest,
                "magic": "0x%08X" % module.header.magic,
                "tag": "0x%08X" % module.header.reserved,
                "fnv1a32": "0x%08X" % module.header.crc,
            }
        },
        "injection": spec["injection"],
        "gate_functions": spec["gate_functions"],
        "patches": spec["patches"],
        "verification": spec["verification"],
        "known_limitations": spec["known_limitations"],
    }

    manifest_path = os.path.join(pack_root, "build_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return manifest


def main() -> int:
    manifest = build_all(PACK_ROOT)
    info = manifest["sd_root_files"]["S9AUTO.BIN"]
    print("arri_va_fix 构建完成:")
    print("  S9AUTO.BIN: %d B (body %d/%d B, +%d B appended) FNV=%s sha256=%s"
          % (info["size"], info["body_size"], info["max_body_size"],
             info["appended_block_size"], info["fnv1a32"], info["sha256"][:16]))
    for entry in manifest["patches"]:
        print("  %s: %s %s -> %s"
              % (entry["va"], entry["insn"].split("->")[0].strip(),
                 entry["stock_u32"], entry["patch_u32"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
