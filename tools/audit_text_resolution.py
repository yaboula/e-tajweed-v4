"""Verify release preservation against the archived v1 and replay the audit mutation."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import cv2 as cv

from tools import page_text_dataset as v1
from tools.audit_ayah_marker_numbers import verified_recognition
from tools.audit_ayah_markers import verify as verify_detections
from tools.ayah_marker_numbers import DETECTIONS_PATH, load_detections
from tools.ayah_markers import PREPARED, load_manifest
from tools.page_text_dataset_v2 import BASELINE_MANIFEST_SHA256, DEFAULT_DATASET, SCHEMA_VERSION
from tools.page_text_pixels import PagePixels


BASELINE_ZIP_SHA256 = "7e407992f202d772b1ac0354012735ee1227b8dd86f5ca57314bc07e35676d03"


def compare_collections(old_zip, candidate):
    if v1.file_hash(old_zip) != BASELINE_ZIP_SHA256:
        raise ValueError("The baseline ZIP does not match the v1 publication")
    sizes = {kind: 0 for kind in ("pages", "fragments", "codepoints", "utf8_bytes", "basmalas", "cross_page")}
    cuts = {}
    with ZipFile(old_zip) as previous:
        digest = sha256(previous.read("manifest.json")).hexdigest()
        if digest != BASELINE_MANIFEST_SHA256:
            raise ValueError("Wrong baseline manifest")
        for number in v1.PAGE_NUMBERS:
            name = v1.page_path(number)
            original = json.loads(previous.read(name))
            current = v1.read_json(candidate / name)
            if current["schema_version"] != SCHEMA_VERSION:
                raise ValueError(f"{name}: wrong candidate schema")
            current["schema_version"] = v1.SCHEMA_VERSION
            basmalas = current["editorial"].pop("opening_basmalas")
            if current != original:
                raise ValueError(f"{name}: v1 content or geometry changed")
            sizes["pages"] += 1
            sizes["basmalas"] += len(basmalas)
            sizes["cross_page"] += sum(item["header_page"] != number for item in basmalas)
            for fragment in current["fragments"]:
                sizes["fragments"] += 1
                sizes["codepoints"] += len(fragment["text"])
                sizes["utf8_bytes"] += len(fragment["text"].encode())
                if fragment["kind"] == "initial":
                    cuts[fragment["id"]] = [number, number + 1, fragment["span_unicode"][1]]
        new_index = v1.read_json(candidate / "pagination.json")
        new_index["schema_version"] = v1.SCHEMA_VERSION
        if new_index != json.loads(previous.read("pagination.json")):
            raise ValueError("The verified pagination changed")
        if (candidate / "pagination-differences.json").read_bytes() != previous.read("pagination-differences.json"):
            raise ValueError("The historical pagination comparison changed")
    if cuts != {verse: list(placement) for verse, placement in v1.APPROVED_CUTS.items()}:
        raise ValueError("The four approved cuts changed")
    if sizes != {"pages": 604, "fragments": 6218, "codepoints": 737012, "utf8_bytes": 1409037,
                 "basmalas": 113, "cross_page": 21}:
        raise ValueError(f"Incorrect preservation counts: {sizes}")
    return {**sizes, "cuts": cuts, "pagination_equivalent": True, "old_zip_sha256": BASELINE_ZIP_SHA256}


def shared_shift(candidate, images, manifest_path, detections_path, recognition_path):
    manifest = load_manifest(manifest_path)
    detections = load_detections(detections_path, manifest)
    recognition = v1.fixed_json(recognition_path, v1.RECOGNITION_SHA256)
    pixels = PagePixels(images, manifest, detections, recognition["calibration_sha256"])
    page = v1.read_json(candidate / "pages/001.json")
    pixels.check_page(page)
    expected_id = "p001-01"
    detection = next(item for item in detections[1]["markers"] if item["id"] == expected_id)
    recognized = next(item for item in recognition["pages"][0]["markers"] if item["id"] == expected_id)
    reference = next(item["numbered_marker"] for item in page["fragments"]
                     if item["numbered_marker"]["id"] == expected_id)
    original_box = reference["box_prepared"]
    for marker in (detection, recognized, reference):
        for name in ("box_prepared", "box_native", "center_prepared", "center_native"):
            if name in marker:
                marker[name] = [value + 90 if i % 2 == 0 else value for i, value in enumerate(marker[name])]

    mutated = v1.read_json(detections_path)
    mutated["pages"][0] = detections[1]
    verify_detections(mutated, manifest)
    verified_recognition(recognition, detections)
    try:
        pixels.check_page(page)
    except ValueError as exc:
        if f"{expected_id}: raster does not support marker box" not in str(exc):
            raise
        return {"marker": expected_id, "original_box": original_box, "shifted_box": reference["box_prepared"],
                "shift_px": 90, "structural_checks_accepted": True, "pixel_check_rejected": str(exc)}
    raise ValueError("The new pixel check accepted the audit's shared displacement")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1-zip", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--detections", type=Path, default=DETECTIONS_PATH)
    parser.add_argument("--recognition", type=Path, default=v1.NUMBER_PATH / "recognition.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cv.setNumThreads(1)
    result = {"preservation": compare_collections(args.v1_zip, args.dataset),
              "shared_shift": shared_shift(args.dataset, args.images, args.manifest,
                                           args.detections, args.recognition)}
    args.output.write_bytes(v1.json_bytes(result))
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
