"""Recognize printed numbers within the approved MASTER-606 marker detections."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2 as cv
import numpy as np

from tools.audit_ayah_markers import verify
from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, load_manifest, read_gray, write_json


DETECTIONS_PATH = ROOT / "generated/ayah-marker-detection-01/detections.json"
DETECTIONS_SHA256 = "090fe8f21b42165bfd1609551d8018cdc068a4a3c912ec47964285833957b071"
CALIBRATION = ROOT / "catalogs/ayah-marker-number-calibration.json"
COMPONENT_THRESHOLDS = (108, 132, 156, 180)
PROJECTION_THRESHOLDS = (120, 152, 183)
MIN_SHAPE = 0.85
MIN_MARGIN = 0.04
ROW_SPAN_PX = 28


@dataclass(frozen=True)
class Reading:
    number: int
    score: float
    margin: float
    threshold: int
    boxes: tuple
    panel: tuple | None = None

    @property
    def rank(self):
        return self.score + 0.08 * self.margin

    def as_record(self):
        return {
            "number": self.number, "shape_score": round(float(self.score), 6),
            "digit_margin": round(float(self.margin), 6), "threshold": self.threshold,
            "glyph_boxes_local": self.boxes, "panel_local": self.panel,
        }


def load_detections(path, manifest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DETECTIONS_SHA256:
        raise ValueError(f"{path} does not match the accepted marker detections")
    detections = json.loads(raw)
    if verify(detections, manifest)["duplicate_pairs"]:
        raise ValueError("Duplicate centers in the accepted detections")
    return {entry["page"]: entry for entry in detections["pages"]}


def crop(gray, box):
    x0, y0, x1, y1 = box
    return gray[y0:y1, x0:x1]


def component_boxes(patch, threshold):
    h, w = patch.shape
    _, _, stats, _ = cv.connectedComponentsWithStats(
        (patch < threshold).astype(np.uint8), connectivity=8
    )
    return [(x, y, x + width, y + height) for x, y, width, height, area in sorted(stats[1:].tolist())
            if 0.15*h <= height <= 0.34*h and 4 <= width <= 0.70*w and area >= 22
            and 0.085*w <= x and x + width <= 0.92*w
            and abs(y + height / 2 - h / 2) <= 0.095*h]


def glyph_features(patch, threshold):
    ys, xs = np.where(patch < threshold)
    if xs.size == 0:
        return None
    glyph = patch[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = glyph.shape
    if h < 8 or w < 3:
        return None
    features = cv.resize((255 - glyph).astype(np.float32) / 255, (14, 20)).ravel()
    return features / np.linalg.norm(features), w / h


class DigitTemplates:
    def __init__(self, samples):
        self.features = np.array([s[0] for s in samples])
        self.ratios = np.array([s[1] for s in samples])
        self.digits = np.array([s[2] for s in samples], dtype=np.intp)
        if set(self.digits) != set(range(10)):
            raise ValueError("Calibration must cover all ten digits")

    @classmethod
    def from_pages(cls, calibration, images, detections, manifest):
        samples = []
        for key, labels in calibration["pages"].items():
            number = int(key)
            markers = detections[number]["markers"]
            if len(markers) != len(labels):
                raise ValueError(f"Calibration labels and marker IDs disagree on page {number}")
            gray = read_gray(images, manifest[number])
            for marker, number_label in zip(markers, labels):
                patch = crop(gray, marker["box_prepared"])
                digits = str(number_label)
                for threshold in COMPONENT_THRESHOLDS:
                    boxes = component_boxes(patch, threshold)
                    if len(boxes) != len(digits) or any(
                        x1 - x0 > 0.255 * patch.shape[1] for x0, _, x1, _ in boxes
                    ):
                        continue
                    for digit, box in zip(digits, boxes):
                        sample = glyph_features(crop(patch, box), threshold)
                        if sample is not None:
                            samples.append((*sample, int(digit)))
        return cls(samples)

    def classify(self, patch, threshold):
        features = glyph_features(patch, threshold)
        if features is None:
            return None
        vector, ratio = features
        similarities = self.features @ vector - 0.34 * np.abs(self.ratios - ratio)
        scores = np.full(10, -1.0, np.float32)
        np.maximum.at(scores, self.digits, similarities)
        ranks = scores.argsort(stable=True)
        best, runner_up = ranks[-1], ranks[-2]
        return str(best), float(scores[best]), float(scores[best] - scores[runner_up])


def cuts_near(center, count, pitch):
    if count == 1:
        yield ()
    elif count == 2:
        for offset in range(-2, 3):
            yield (round(center) + offset,)
    else:
        for left in range(-2, 3):
            for right in range(-2, 3):
                yield (round(center - pitch / 2) + left, round(center + pitch / 2) + right)


def classify_boxes(classify, boxes, threshold):
    glyphs = [classify(box, threshold) for box in boxes]
    if not glyphs or any(glyph is None for glyph in glyphs):
        return None
    digits, scores, margins = zip(*glyphs)
    return "".join(digits), sum(scores), min(margins)


def split_component(patch, classify, box, threshold):
    x, y, right, bottom = box
    width = right - x
    ratio = width / (bottom - y)
    count = 1 if ratio <= 0.78 else 2 if ratio <= 1.48 else 3
    options = []
    for cuts in cuts_near((x + right) / 2, count, width / count):
        bounds = (x, *cuts, right)
        if any(b - a < 4 for a, b in zip(bounds, bounds[1:])):
            continue
        boxes = tuple((a, y, b, bottom) for a, b in zip(bounds, bounds[1:]))
        reading = classify_boxes(classify, boxes, threshold)
        if reading is None:
            continue
        digits, score, margin = reading
        cut_ink = sum((patch[y:bottom, edge - 1:edge + 1] < threshold).mean() for edge in cuts)
        options.append((digits, score / count - 0.025 * cut_ink, margin, boxes))
    return max(options, key=lambda a: a[1]) if options else None


def component_reading(patch, classify):
    h, w = patch.shape
    candidates = []
    for threshold in COMPONENT_THRESHOLDS:
        boxes = component_boxes(patch, threshold)
        readings = [split_component(patch, classify, box, threshold) for box in boxes]
        if not readings or any(item is None for item in readings):
            continue
        text = "".join(r[0] for r in readings)
        if len(text) > 3 or text[0] == "0":
            continue
        center = (boxes[0][0] + max(b[2] for b in boxes)) / 2
        distance_y = abs(np.mean([(y + bottom) / 2 for _, y, _, bottom in boxes]) / h - 0.5)
        score = sum(s * len(d) for d, s, _, _ in readings) / len(text)
        score -= 0.018 * abs(center - w / 2) + 0.30 * max(0, distance_y - 0.035)
        margin = min(r[2] for r in readings)
        candidates.append(Reading(int(text), score, margin, threshold,
                                  tuple(b for r in readings for b in r[3])))
    return max(candidates, key=lambda p: p.rank, default=None)


def projection_readings(patch, classify):
    h, w = patch.shape
    y0, y1 = round(0.352*h), round(0.65*h)
    candidates = {}
    for fraction in (0.165, 0.187):
        x0, x1 = round(fraction*w), round((1 - fraction)*w)
        panel = (x0, y0, x1, y1)
        for threshold in PROJECTION_THRESHOLDS:
            weights = (crop(patch, panel) < threshold).sum(axis=0)
            active = np.flatnonzero(weights >= 2)
            if not active.size:
                continue
            left, right = int(active[0]) + x0, int(active[-1]) + x0 + 1
            span = (right - left) / w
            count = 1 if span < 0.29 else 2 if span < 0.485 else 3
            midpoint = (left + right) / 2
            for cuts in cuts_near(midpoint, count, 0.213*w):
                bounds = (left, *cuts, right)
                if any(b - a < 4 for a, b in zip(bounds, bounds[1:])):
                    continue
                boxes = tuple((a, y0, b, y1) for a, b in zip(bounds, bounds[1:]))
                reading = classify_boxes(classify, boxes, threshold)
                if reading is None or reading[0][0] == "0":
                    continue
                text, score, margin = reading
                cut_ink = sum(weights[edge - x0 - 1:edge - x0 + 1].min() for edge in cuts)
                score = score / count - 0.2 * cut_ink / h - 0.007 * abs(midpoint - w / 2)
                candidate = Reading(int(text), score, margin, threshold, boxes, panel)
                previous = candidates.get(candidate.number)
                if previous is None or candidate.rank > previous.rank:
                    candidates[candidate.number] = candidate
    return sorted(candidates.values(), key=lambda p: p.rank, reverse=True)


def center_ink(patch):
    h, w = patch.shape
    panel = patch[round(0.34*h):round(0.66*h), round(0.20*w):round(0.80*w)]
    return int(np.count_nonzero(panel < 160))


def recognize(patch, templates, ornament_supported):
    ink = center_ink(patch)
    if ink <= 2:
        return {
            "status": "empty" if ornament_supported else "detection_anomaly",
            "visual_number": None,
            "certainty": "clear_interior" if ornament_supported else "unsupported_shape",
            "evidence": {"center_pixels_below_160": ink, "ornament_supported": ornament_supported},
        }

    @lru_cache(maxsize=None)
    def classify(box, threshold):
        return templates.classify(crop(patch, box), threshold)

    component = component_reading(patch, classify)
    projected = projection_readings(patch, classify)
    primary = projected[0] if projected else None
    chosen, certainty = select_reading(primary, component)
    evidence = {
        "center_pixels_below_160": ink,
        "ornament_supported": ornament_supported,
        "projection": [p.as_record() for p in projected[:3]],
        "components": component.as_record() if component else None,
    }
    return {
        "status": "numbered" if chosen is not None else "unrecognized",
        "visual_number": chosen.number if chosen is not None else None,
        "certainty": certainty,
        "evidence": evidence,
    }


def select_reading(projected, component):
    valid_projection = projected and projected.score >= MIN_SHAPE and projected.margin >= MIN_MARGIN
    valid_components = component and component.score >= MIN_SHAPE and component.margin >= MIN_MARGIN
    if projected and component and projected.number == component.number:
        if valid_projection or valid_components:
            return projected if valid_projection else component, "matching_segmentations"
    if valid_projection:
        return projected, "projection_only"
    if valid_components:
        return component, "components_only"
    return None, "undecidable"


def reading_rows(markers):
    rows = []
    for marker in sorted(markers, key=lambda m: (m["center_prepared"][1], m["center_prepared"][0])):
        if not rows or marker["center_prepared"][1] - rows[-1][0]["center_prepared"][1] > ROW_SPAN_PX:
            rows.append([])
        rows[-1].append(marker)
    return [sorted(row, key=lambda m: -m["center_prepared"][0]) for row in rows]


def header_bands(image):
    blue, green, red = np.moveaxis(image.astype(np.int16), 2, 0)
    mask = (green - red > 50) & (green - blue > 34) & (red < 94)
    ys = np.flatnonzero(mask.sum(axis=1) > image.shape[1] * 0.19)
    groups = np.split(ys, np.flatnonzero(np.diff(ys) > 5) + 1)
    return [(int(group[0] * 2), int((group[-1] + 1) * 2)) for group in groups if group.size >= 6]


def read_number_source(images, entry):
    path = images / f"{entry['image']:03}.png"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry["prepared_sha256"]:
        raise ValueError(f"{path} does not match the approved PNG SHA-256")
    encoded = np.frombuffer(raw, dtype=np.uint8)
    gray = cv.imdecode(encoded, cv.IMREAD_GRAYSCALE)
    color = cv.imdecode(encoded, cv.IMREAD_REDUCED_COLOR_2)
    if gray is None or color is None or list(gray.shape[::-1]) != entry["prepared_size"]:
        raise ValueError(f"{path} could not be decoded at its approved dimensions")
    return gray, header_bands(color)


def process_page(page, gray, templates, bands):
    markers = []
    for row_index, row in enumerate(reading_rows(page["markers"]), start=1):
        for marker in row:
            patch = crop(gray, marker["box_prepared"])
            supported = marker["evidence"]["shell_contour"] or marker["evidence"]["chamber_contour"]
            result = recognize(patch, templates, supported)
            markers.append({
                "id": marker["id"], "page": page["page"], "pdf_page": page["pdf_page"],
                "box_prepared": marker["box_prepared"], "box_native": marker["box_native"],
                "center_prepared": marker["center_prepared"], "center_native": marker["center_native"],
                "row_in_page": row_index, "reading_index_in_page": len(markers) + 1,
                "detection_flags": marker["flags"], **result,
            })
    return {"page": page["page"], "png_sha256": page["png_sha256"],
            "header_bands_prepared_y": bands, "markers": markers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--detections", type=Path, default=DETECTIONS_PATH)
    parser.add_argument("--page", type=int)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    manifest = load_manifest(args.manifest)
    detections = load_detections(args.detections, manifest)
    if args.page is not None and args.page not in detections:
        parser.error("--page must identify an approved image (1–604)")
    pages = [args.page] if args.page is not None else sorted(detections)
    if args.output.resolve() in {args.detections.resolve(), args.manifest.resolve()}:
        parser.error("Output must differ from the accepted input files")
    cv.setNumThreads(1)
    start = perf_counter()
    calibration = CALIBRATION.read_bytes()
    templates = DigitTemplates.from_pages(json.loads(calibration), args.images, detections, manifest)

    def process(number):
        gray, bands = read_number_source(args.images, manifest[number])
        return process_page(detections[number], gray, templates, bands)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        records = list(pool.map(process, pages))
    total = sum(len(page["markers"]) for page in records)
    write_json(args.output, {
        "format_version": 1, "mission": "ET-V4 — AYAH-MARKER-NUMBER-RECOGNITION-01",
        "prepared_manifest_sha256": MANIFEST_SHA256, "detections_sha256": DETECTIONS_SHA256,
        "calibration_sha256": hashlib.sha256(calibration).hexdigest(),
        "page_count": len(records), "marker_count": total, "pages": records,
    })
    print(f"{len(records)} pages, {total} ornaments, {len(templates.digits)} digit templates, "
          f"{perf_counter() - start:.3f} seconds")


if __name__ == "__main__":
    main()
