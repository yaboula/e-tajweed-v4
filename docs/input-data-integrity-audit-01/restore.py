"""Restore the two masters and operational pipeline outputs in an empty directory."""

import argparse

import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
from zipfile import ZipFile

from audit import BOUNDARY, DATASET, DETECTION, NUMBER, PREPARED, digest, read, require


STAGES = {"detection": DETECTION, "recognition": NUMBER, "continuation": BOUNDARY}
STAGE_FILES = {
    "detection": {"detections.json", "comparison.json"},
    "recognition": {"recognition.json", "audit.json"},
    "continuation": {"boundary-inventory.json", "continuations.json", "witness.json"},
}
EXPECTED_INDEX_COMMIT = {
    "images": "54e18d7e3c54b8f47fd318eb73183139529fec63",
    "detection": "d7595cba6906fc6065a40be8f0f9904eec0feee4",
    "recognition": "76e0074b1b2963fa351f366b4ff74d64a29377bb",
    "continuation": "424e750d3cca3d6dc51c5a828015e96f41c5d0d1",
    "text": "4c981c3b6a9c95185bcc3a57e35a145c7c4d7610",
}


def check_asset(path, record):
    require(path.stat().st_size == int(record.get("size", record.get("bytes"))) and digest(path) == record["sha256"],
            f"Remote bytes disagree with the index for {path.name}")
    return {"bytes": path.stat().st_size, "sha256": record["sha256"]}


def extract_archive(archive, destination, selected=None):
    with ZipFile(archive) as package:
        names = package.namelist()
        require(len(names) == len(set(names)) and (selected is None or selected <= set(names)),
                f"ZIP membership: {archive.name}")
        count = 0
        for name in names:
            if selected is not None and name not in selected:
                continue
            parts = name.split("/")
            require(all(part not in ("", ".", "..") and ":" not in part and "\\" not in part
                        for part in parts), f"Invalid member path: {name}")
            target = destination.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.open(name) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            count += 1
        return count


def restore(remote, target):
    require(not target.exists(), "Use a fresh destination")
    indexes = {stage: read(remote / ("cp.json" if stage == "text" else f"{stage}cp.json"))
               for stage in EXPECTED_INDEX_COMMIT}
    for stage, index in indexes.items():
        require(index["git"]["commit"] == EXPECTED_INDEX_COMMIT[stage], f"{stage}: unexpected checkpoint commit")
    images = {f["name"]: f for f in indexes["images"]["files"]}
    required = {"warshData_v2-1.json", "tajwid-warsh.pdf.part01", "tajwid-warsh.pdf.part02", "manifest.json"}
    archives = sorted(name for name in images if name.startswith("preparadas-"))
    require(len(archives) == 8, "Unexpected number of prepared image archives")
    assets = {name: check_asset(remote / name, images[name]) for name in sorted(required | set(archives))}
    for stage in STAGES:
        for record in indexes[stage]["files"]:
            name = record["name"]
            local = stage + "-" + name
            assets[local] = check_asset(remote / local, record)
    for record in indexes["text"]["files"]:
        local = "textzip.zip" if record["name"] == "dataset-textual.zip" else "text-codigo.bundle"
        assets[local] = check_asset(remote / local, record)
    for stage in (*STAGES, "text"):
        bundle = remote / f"{stage}-codigo.bundle"
        heads = subprocess.check_output(["git", "bundle", "list-heads", str(bundle)], text=True).splitlines()
        require(any(h.split()[0] == EXPECTED_INDEX_COMMIT[stage] for h in heads), f"{stage}: missing bundle head")
    target.mkdir(parents=True)
    master = target / "tajwid-warsh.pdf"
    with master.open("xb") as output:
        for number in (1, 2):
            with (remote / f"tajwid-warsh.pdf.part{number:02}").open("rb") as part:
                shutil.copyfileobj(part, output)
    pinned_master = read(Path("sources/manifest.json"))["inputs"][1]
    require(digest(master) == pinned_master["sha256"] and master.stat().st_size == pinned_master["bytes"],
            "Restored PDF differs from the master")
    shutil.copyfile(remote / "warshData_v2-1.json", target / "warshData_v2-1.json")
    count = sum(extract_archive(remote / name, target) for name in archives)
    prepared = target / "generated" / PREPARED
    manifest = read(remote / "manifest.json")
    shutil.copyfile(remote / "manifest.json", prepared / "manifest.json")
    actual = {f.name for f in (prepared / "prepared").iterdir()}
    require(count == 604 and actual == {f"{n:03}.png" for n in range(1, 605)}, "Restored PNG names")
    for record in manifest["pages"]:
        file = prepared / "prepared" / f"{record['image']:03}.png"
        require(digest(file) == record["prepared_sha256"], f"Restored PNG differs: {file.name}")
    members = {}
    for stage, directory in STAGES.items():
        members[stage] = extract_archive(remote / f"{stage}-resultados.zip", target / "generated" / directory,
                                         STAGE_FILES[stage])
    members["text"] = extract_archive(remote / "textzip.zip", target / "generated" / DATASET)
    inputs = indexes["text"]["source"]
    for field, stage, name in (("recognition_sha256", NUMBER, "recognition.json"),
                               ("recognition_audit_sha256", NUMBER, "audit.json"),
                               ("boundary_inventory_sha256", BOUNDARY, "boundary-inventory.json"),
                               ("continuations_sha256", BOUNDARY, "continuations.json")):
        require(digest(target / "generated" / stage / name) == inputs[field], f"Wrong cross-stage asset: {name}")
    require(digest(target / "generated" / DETECTION / "detections.json") ==
            indexes["recognition"]["source"]["detections_sha256"], "Wrong restored detections")
    return {"assets": assets, "checkpoints": {p.name: digest(p) for p in remote.glob("*cp.json")},
            "restored_pdf": digest(master), "restored_png_count": count, "extracted_members": members,
            "restored_dataset_manifest": digest(target / "generated" / DATASET / "manifest.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = restore(args.remote.resolve(), args.target.resolve())
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Remote assets:", len(result["assets"]), "PNG:", result["restored_png_count"],
          "members:", result["extracted_members"])


if __name__ == "__main__":
    main()
