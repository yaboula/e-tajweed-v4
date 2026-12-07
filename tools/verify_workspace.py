"""Cotejar los archivos locales con las huellas fijadas para QRD."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]


def verify_digest(size, digest, expected):
    if size != expected["bytes"]:
        raise ValueError(f"Tamaño {size} bytes, esperado {expected['bytes']}")
    if digest != expected["sha256"]:
        raise ValueError(f"SHA-256 {digest}, esperado {expected['sha256']}")


def verify_file(entry):
    path = ROOT / entry["path"]
    with path.open("rb") as stream:
        size = path.stat().st_size
        verify_digest(size, hashlib.file_digest(stream, "sha256").hexdigest(), entry)

    member = entry.get("member")
    if member:
        with ZipFile(path) as archive:
            info = archive.getinfo(member["path"])
            with archive.open(info) as stream:
                verify_digest(
                    info.file_size, hashlib.file_digest(stream, "sha256").hexdigest(), member
                )
        print(f"OK  {entry['path']} ({member['path']})")

    print(f"OK  {entry['path']}")


def main():
    manifest = json.loads((ROOT / "sources/manifest.json").read_bytes())
    font = json.loads((ROOT / "typography/profile.json").read_bytes())
    failed = False

    for entry in [*manifest["inputs"], font]:
        try:
            verify_file(entry)
        except (OSError, ValueError, BadZipFile, KeyError) as error:
            print(f"ERROR  {entry['path']} ({error})", file=sys.stderr)
            failed = True

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
