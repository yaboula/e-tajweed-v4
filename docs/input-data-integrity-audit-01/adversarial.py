"""Challenge the approved validators with scratch copies and in-memory counterexamples."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata as ud
from zipfile import ZipFile

import numpy as np

from audit import BOUNDARY, DATASET, DETECTION, NUMBER, PREPARED, digest, read, require


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def production(root, python, module, *args):
    return subprocess.run([python, "-B", "-m", module, *map(str, args)], cwd=root, text=True,
                          capture_output=True, encoding="utf-8")


def verify_variant(repo, source, zipper, kind):
    generated = source / "generated"
    prepared = generated / PREPARED
    args = ["--images", prepared / "prepared", "--manifest", prepared / "manifest.json",
            "--corpus", source / "warshData_v2-1.json",
            "--recognition", generated / NUMBER / "recognition.json", "--audit", generated / NUMBER / "audit.json",
            "--boundaries", generated / BOUNDARY / "boundary-inventory.json",
            "--continuations", generated / BOUNDARY / "continuations.json"]
    with TemporaryDirectory(prefix="input-data-audit-") as directory, ZipFile(zipper) as archive:
        temp = Path(directory)
        # Input archive membership was independently verified; only these names are read here.
        for name in archive.namelist():
            require(name in {"manifest.json", "pagination.json", "pagination-differences.json",
                             "schema.json", "validation.json"}
                    or (len(name) == 14 and name.startswith("pages/") and name[6:9].isdigit()
                        and name.endswith(".json")), "Unexpected fixture member")
            out = temp / name
            out.parent.mkdir(exist_ok=True)
            out.write_bytes(archive.read(name))
        first = temp / "pages/001.json"
        a = read(first)
        files = [first]
        if kind == "nfc":
            item = next(f for f in a["fragments"] if ud.normalize("NFC", f["text"]) != f["text"])
            item["text"] = ud.normalize("NFC", item["text"])
            write_json(first, a)
        elif kind == "compensated_page_swap":
            second = temp / "pages/002.json"
            b = read(second)
            # Same fragment counts on both pages and same global set of ayah payloads.
            keys = ("id", "sura", "ayah", "kind", "span_unicode", "text", "encoded_signs")
            left, right = a["fragments"][-1], b["fragments"][0]
            for key in keys:
                left[key], right[key] = right[key], left[key]
            write_json(first, a)
            write_json(second, b)
            files.append(second)
        else:
            require(kind == "baseline", "Unknown mutant")
            files.clear()
        if files:
            manifest = read(temp / "manifest.json")
            modified = {file.relative_to(temp).as_posix(): file for file in files}
            for record in manifest["files"]:
                if record["file"] in modified:
                    file = modified[record["file"]]
                    record.update(bytes=file.stat().st_size, sha256=digest(file))
            write_json(temp / "manifest.json", manifest)
        check = production(repo, sys.executable, "tools.page_text_dataset", "verify", "--dataset", temp, *args)
        if kind == "baseline":
            require(check.returncode == 0, "Production baseline rejected: " + check.stderr.strip())
            return {"accepted": True, "message": check.stdout.strip()}
        require(check.returncode != 0 and "Unexpected fragment or references" in check.stderr,
                "Mutation not rejected at the expected semantic check")
        return {"accepted": False, "message": check.stderr.splitlines()[-1]}


def shared_geometry(repo, source):
    sys.path.insert(0, str(repo))
    from tools.audit_ayah_marker_numbers import audit_sequence, verified_recognition
    from tools.audit_ayah_markers import verify
    from tools.ayah_page_continuation import geometry_status, region_support, signals

    folder = source / "generated"
    d = read(folder / DETECTION / "detections.json")
    r = read(folder / NUMBER / "recognition.json")
    mf = {p["image"]: p for p in read(folder / PREPARED / "manifest.json")["pages"]}
    old_d = d["pages"][0]["markers"][0]
    old_r = r["pages"][0]["markers"][0]
    start = deepcopy(old_d["box_prepared"])
    for marker in (old_d, old_r):
        # The real ornament remains at its original location in the immutable PNG.
        for name in ("box_prepared", "box_native", "center_prepared", "center_native"):
            marker[name] = [value + 90 if i % 2 == 0 else value for i, value in enumerate(marker[name])]
    check = verify(d, mf)
    require(check["markers"] == 6226, "Detection count changed")
    by_page = {p["page"]: p for p in d["pages"]}
    verified_recognition(r, by_page)
    corpus = {}
    for row in read(source / "warshData_v2-1.json"):
        corpus.setdefault(row["sura_no"], []).append(row["aya_no"])
    require(audit_sequence(r, corpus)["status"] == "match", "Sequence detects shifted geometry")
    isolated = np.full((30, 60), 255, dtype=np.uint8)
    isolated[10:14, 14:20] = 0  # 24 genuine foreground pixels, below the common evidence floors.
    positive_head = {"components": True, "projection": True, "weak_residue": True}
    measurements = region_support(isolated, (0, 0, 60, 30))
    require(measurements["foreground_pixels"] == 24 and
            geometry_status(signals([measurements]), positive_head) == "no_continuation",
            "The synthetic threshold witness changed")
    return {"shared_geometry_accepted": True, "id": old_d["id"], "original_box": start,
            "shifted_box": old_d["box_prepared"],
            "geometry_validators_are_in_memory": True, "threshold_fixture": measurements,
            "threshold_fixture_status": "no_continuation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--text-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {kind: verify_variant(args.repo, args.source, args.text_zip, kind)
              for kind in ("baseline", "nfc", "compensated_page_swap")}
    result["shared_validators"] = shared_geometry(args.repo.resolve(), args.source)
    write_json(args.output, result)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
