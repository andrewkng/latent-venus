import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from s9auto_osd_loader import build_s9auto

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "warmboot"
ORIGINALS = {
    "CN": "e8d76d582876654195210681957b5dc578fcbacbaed68fcf11c01851d1fd6f77",
    "EN": "28440e9f7c5f20e3899c7db02333869a574422563a82cfea8a41af73d0354751",
}
MEMBER_ORDER = ("S9CORE.BIN", "S9MOD.PKG", "S9AUTO.BIN", "S9MOD.CFG",
                "S9GYRO.DAT", "S9GYRO.CFG", "S9FONT.BIN")
PACKS = {f"S9_0210_1.0.6_{lang}_warmboot.zip": ROOT / f"S9_0210_1.0.6_{lang}.zip"
         for lang in ORIGINALS}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    loader, metadata = build_s9auto()
    print(len(loader), digest(loader), metadata["headroom_bytes"])
    OUTPUT.mkdir(exist_ok=True)
    for name, original in PACKS.items():
        if digest(original.read_bytes()) != ORIGINALS[original.stem.split("_")[-1]]:
            raise ValueError(original)
        target = OUTPUT / name
        with ZipFile(original) as source:
            if tuple(source.namelist()) != MEMBER_ORDER:
                raise ValueError(source.namelist())
            files = {member: source.read(member) for member in MEMBER_ORDER}
            files["S9AUTO.BIN"] = loader
            with ZipFile(target, "w") as archive:
                for member, data in files.items():
                    archive.writestr(source.getinfo(member), data)
        manifest = {member: digest(data) for member, data in files.items()}
        manifest[name] = digest(target.read_bytes())
        target.with_suffix(".json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (OUTPUT / "S9AUTO.BIN").write_bytes(loader)


if __name__ == "__main__":
    main()
