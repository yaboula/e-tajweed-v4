"""Reproduce the projection sensitivity check over the 603 left-side regions."""

import argparse
from pathlib import Path

import cv2 as cv

from tools.ayah_markers import PREPARED, ROOT, load_manifest, read_gray, write_json
from tools.ayah_page_continuation import NUMBER_PATH, after_marker, crop, load_inputs, visual_mask


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--recognition", type=Path, default=NUMBER_PATH / "recognition.json")
    parser.add_argument("--audit", type=Path, default=NUMBER_PATH / "audit.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cv.setNumThreads(1)
    manifest = load_manifest(args.manifest)
    pages, anchors, _ = load_inputs(args.corpus, args.recognition, args.audit)
    variants = [
        {"row_end_from_center_px": offset, "threshold": threshold,
         "coherent_after_marker_pages": [], "weak_only_pages": []}
        for offset in (46, 48, 50, 52, 54) for threshold in (190, 200, 215)
    ]
    for page in pages[:-1]:
        n = page["page"]
        image = visual_mask(read_gray(args.images, manifest[n]), page)
        for variant in variants:
            regions = after_marker(image, anchors[n]["last"], variant["row_end_from_center_px"])
            masks = [crop(image, region) < variant["threshold"] for region in regions]
            body = any((mask.sum(axis=1) >= 6).sum() >= 5 and (mask.sum(axis=0) >= 3).sum() >= 5
                       for mask in masks)
            if body:
                variant["coherent_after_marker_pages"].append(n)
            elif any(mask.sum() > 25 for mask in masks):
                variant["weak_only_pages"].append(n)
    write_json(args.output, {"experiments": variants, "boundary_count": len(pages) - 1})


if __name__ == "__main__":
    main()
