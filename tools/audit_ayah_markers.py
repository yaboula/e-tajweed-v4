"""Verify marker data, score visual annotations, and build offline review evidence."""

import argparse
from collections import Counter
from itertools import combinations
import json
import math
import os
from pathlib import Path
from statistics import median
from urllib.parse import quote

from PIL import Image, ImageDraw

from tools.ayah_markers import MANIFEST_SHA256, PREPARED, center, load_manifest, native_box, nearby, write_json


REFERENCE_RADIUS = 12


def valid_box(box, width, height):
    return (len(box) == 4 and all(type(value) is int for value in box)
            and 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height)


def verify(result, manifest):
    if result["prepared_manifest_sha256"] != MANIFEST_SHA256:
        raise ValueError("Unexpected prepared-image manifest")
    numbers, seen, duplicate_pairs = [], set(), []
    for page in result["pages"]:
        n = page["page"]
        entry = manifest[n]
        fields = {
            "pdf_page": entry["pdf_page"],
            "png": f"{n:03}.png",
            "png_sha256": entry["prepared_sha256"],
            "size_prepared": entry["prepared_size"],
            "size_native": entry["native_size"],
            "crop_native": entry["crop_box"],
            "layout": entry["layout"],
            "count": len(page["markers"]),
        }
        if any(page[key] != value for key, value in fields.items()):
            raise ValueError(f"Page {n} metadata disagrees with manifest or marker list")
        for i, marker in enumerate(page["markers"], start=1):
            name, box, native = marker["id"], marker["box_prepared"], marker["box_native"]
            if name != f"p{n:03}-{i:02}" or name in seen:
                raise ValueError(f"Invalid or duplicate marker ID {name}")
            if not (valid_box(box, *page["size_prepared"]) and valid_box(native, *page["size_native"])
                    and tuple(native) == native_box(box, page["crop_native"])
                    and tuple(marker["center_prepared"]) == center(box)
                    and tuple(marker["center_native"]) == center(native)):
                raise ValueError(f"Invalid coordinates for {name}")
            seen.add(name)
        for a, b in combinations(page["markers"], 2):
            if nearby(a["box_prepared"], b["box_prepared"]):
                duplicate_pairs.append([a["id"], b["id"]])
        numbers.append(n)
    if (numbers != sorted(set(numbers)) or len(numbers) != result["page_count"]
            or len(seen) != result["marker_count"]):
        raise ValueError("Inconsistent page or marker totals")
    return {"pages": len(numbers), "markers": len(seen), "duplicate_pairs": duplicate_pairs}


def match_annotations(boxes, points, radius=REFERENCE_RADIUS):
    """Maximum one-to-one matching of detected centers to reference points."""
    centers = [center(box) for box in boxes]
    distances = [[math.dist(point, c) for c in centers] for point in points]
    neighbors = [
        sorted((j for j, distance in enumerate(row) if distance <= radius), key=row.__getitem__)
        for row in distances
    ]
    assignments = {}

    def assign(reference, visited):
        for prediction in neighbors[reference]:
            if prediction in visited:
                continue
            visited.add(prediction)
            if prediction not in assignments or assign(assignments[prediction], visited):
                assignments[prediction] = reference
                return True
        return False

    for ref, row in sorted(enumerate(neighbors), key=lambda item: len(item[1])):
        assign(ref, set())
    matched_refs = set(assignments.values())
    extra = [i for i in range(len(boxes)) if i not in assignments]
    return {
        "matches": len(assignments),
        "missed_reference_indices": [i for i in range(len(points)) if i not in matched_refs],
        "extra_prediction_indices": extra,
        "duplicate_prediction_indices": [i for i in extra if any(i in row for row in neighbors)],
        "center_errors_px": [distances[ref][pred] for pred, ref in assignments.items()],
    }


def score_reference(reference, pages, comparisons):
    annotated_pages = {int(page): points for page, points in reference["pages"].items()}
    if not annotated_pages or not annotated_pages.keys() <= pages.keys():
        raise ValueError("Reference must contain annotated pages from the loaded detections")
    if reference.get("prepared_manifest_sha256") != MANIFEST_SHA256:
        raise ValueError("Reference must identify the approved manifest")
    for n, points in annotated_pages.items():
        w, h = pages[n]["size_prepared"]
        if any(len(p) != 2 or not (0 <= p[0] < w and 0 <= p[1] < h) for p in points):
            raise ValueError(f"Annotations must use prepared PNG coordinates on page {n}")
    scored = {}
    for key in ("hybrid", "baseline_template", "contours"):
        details, errors = {}, []
        tp = fp = fn = duplicates = 0
        for n, points in sorted(annotated_pages.items()):
            if key == "hybrid":
                boxes = [m["box_prepared"] for m in pages[n]["markers"]]
            else:
                column = "contour_boxes" if key == "contours" else "baseline_template_boxes"
                boxes = comparisons[n][column]
            stats = match_annotations(boxes, points)
            errors.extend(stats.pop("center_errors_px"))
            tp += stats["matches"]
            fn += len(stats["missed_reference_indices"])
            fp += len(stats["extra_prediction_indices"])
            duplicates += len(stats["duplicate_prediction_indices"])
            details[str(n)] = stats
        scored[key] = {
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "duplicates": duplicates,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "center_error_px": {
                "median": round(median(errors), 3),
                "maximum": round(max(errors), 3),
            } if errors else None,
            "pages": details,
        }
    return {"matched_within_px": REFERENCE_RADIUS, "results": scored}


def disagreement(pages, comparisons):
    counts = Counter()
    items = []
    for n, page in pages.items():
        final_boxes = [m["box_prepared"] for m in page["markers"]]
        comparison = comparisons[n]
        sources = (("baseline_template", comparison["baseline_template_boxes"]),
                   ("contour", comparison["contour_boxes"]))
        for method, boxes in sources:
            counts[f"{method}_total"] += len(boxes)
            for box in boxes:
                if all(not nearby(box, f) for f in final_boxes):
                    counts[f"{method}_only"] += 1
                    items.append({"page": n, "kind": f"{method}_only", "box_prepared": box})
            for box in final_boxes:
                if all(not nearby(box, b) for b in boxes):
                    counts[f"missed_by_{method}"] += 1
                    items.append({"page": n, "kind": f"missed_by_{method}", "box_prepared": box})
        for marker in page["markers"]:
            counts.update(marker["flags"])
            if marker["flags"]:
                items.append({
                    "page": n, "kind": ", ".join(marker["flags"]),
                    "box_prepared": marker["box_prepared"], "id": marker["id"],
                })
        for item in comparison["rejected_candidates"]:
            if all(not nearby(item["box_prepared"], b) for b in final_boxes):
                counts["rejected_candidates"] += 1
                items.append({"page": n, "kind": "rejected_candidate", **item})
        counts["overlapping_detections_suppressed"] += comparison["overlapping_detections_suppressed"]
    return dict(counts), items


def save_atlas(items, images, destination):
    # One tile per location. Retain all reasons in audit.json and the review viewer.
    locations = []
    for item in items:
        if not any(other["page"] == item["page"]
                   and nearby(other["box_prepared"], item["box_prepared"]) for other in locations):
            locations.append(item)
    image_cache = {}
    for start in range(0, len(locations), 48):
        subset = locations[start:start + 48]
        sheet = Image.new("RGB", (1320, 153 * math.ceil(len(subset) / 8)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, item in enumerate(subset):
            n = item["page"]
            if n not in image_cache:
                with Image.open(images / f"{n:03}.png") as page:
                    image_cache[n] = page.copy()
            page = image_cache[n]
            box = item["box_prepared"]
            x, y = map(round, center(box))
            left = max(0, min(page.width - 128, x - 64))
            top = max(0, min(page.height - 108, y - 54))
            thumb = page.crop((left, top, left + 128, top + 108))
            tx, ty = i % 8 * 165, i // 8 * 153
            sheet.paste(thumb, (tx + 14, ty + 22))
            a, b, c, d = box
            colour = "#00687a" if item["accepted"] else "#9a3e15"
            draw.rectangle((tx + 14 + a - left, ty + 22 + b - top,
                            tx + 13 + c - left, ty + 21 + d - top), outline=colour)
            draw.text((tx + 14, ty + 4), f"{n:03}  ({x}, {y})", fill="black")
            label = "Detectado" if item["accepted"] else "Propuesta descartada"
            draw.text((tx + 14, ty + 132), label, fill=colour)
        sheet.save(destination / f"atlas-{start // 48 + 1:02}.png", optimize=True)
        image_cache.clear()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detections", required=True, type=Path)
    parser.add_argument("--comparison", required=True, type=Path)
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = read_json(args.detections)
    comparison = read_json(args.comparison)
    manifest = load_manifest(args.manifest)
    verified = verify(result, manifest)
    pages = {page["page"]: page for page in result["pages"]}
    comparisons = {page["page"]: page for page in comparison["pages"]}
    if pages.keys() != comparisons.keys() or len(comparisons) != len(comparison["pages"]):
        raise ValueError("Comparison pages must match the detections exactly")
    counts, items = disagreement(pages, comparisons)
    for item in items:
        item["accepted"] = any(nearby(m["box_prepared"], item["box_prepared"])
                               for m in pages[item["page"]]["markers"])
    timings = comparison["performance"].copy()
    for name in ("template", "contour"):
        timings[f"{name}_scan_sum_seconds"] = round(
            sum(page[f"{name}_scan_seconds"] for page in comparisons.values()), 6
        )
    args.output.mkdir(parents=True, exist_ok=True)
    metrics = {
        "prepared_manifest_sha256": MANIFEST_SHA256,
        "structural_checks": verified,
        "comparison_counts": counts,
        "performance": timings,
        "review_items": items,
    }
    metrics["visual_samples"] = {
        path.stem: score_reference(read_json(path), pages, comparisons) for path in args.reference
    }
    write_json(args.output / "audit.json", metrics)
    relative = quote(Path(os.path.relpath(args.images, args.output)).as_posix(), safe="/.")
    source = {"pages": result["pages"], "review_items": items, "images": relative,
              "manifest": MANIFEST_SHA256}
    encoded = json.dumps(source, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("ayah_marker_review.html").read_text(encoding="utf-8")
    (args.output / "review.html").write_text(template.replace("<!-- REVIEW_DATA -->", encoded), encoding="utf-8")
    save_atlas(items, args.images, args.output)


if __name__ == "__main__":
    main()
