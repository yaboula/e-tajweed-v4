"""Locate the verse-end ornaments in the approved MASTER-606 crops."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import tempfile
from time import perf_counter

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
PREPARED = ROOT / "generated/prepare-images-01/result"
MANIFEST_SHA256 = "0a4d568f6568441447e79ec94e1babf3fd0bf46c1a6f80d002fb7aaaa842f189"
# Coordinates refer to the private PNGs. The template pixels are read at runtime.
EXEMPLARS = {
    "outline": (3, (694, 113, 751, 187)),
    "solid": (3, (21, 1306, 79, 1381)),
    "lower_filled": (602, (569, 210, 626, 285)),
    "gold": (1, (146, 350, 196, 413)),
}
BASE_SCALES = (1.0, 0.9, 0.82, 1.08)
SMALL_SCALES = (0.76, 0.71, 0.66, 0.61)
COARSE_MIN = 0.50
REVIEW_MIN = 0.55
ACCEPT_WITH_CONTOUR = 0.64
ACCEPT_TEMPLATE_ONLY = 0.75
MATCH_DISTANCE = 14
PEAK_KERNEL = np.ones((9, 9), dtype=np.uint8)
Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Candidate:
    box: Box
    score: float
    style: str
    scale: float = 1.0


def center(box: Box) -> tuple[float, float]:
    x0, y0, x1, y1 = box
    return (x0 + x1) / 2, (y0 + y1) / 2


def nearby(first: Box, second: Box, distance: float = MATCH_DISTANCE) -> bool:
    return math.dist(center(first), center(second)) <= distance


def suppress(candidates: list[Candidate], distance: float) -> list[Candidate]:
    kept = []
    for candidate in sorted(candidates, key=lambda item: (-item.score, item.box, item.style)):
        if all(not nearby(candidate.box, other.box, distance) for other in kept):
            kept.append(candidate)
    return kept


def load_manifest(path: Path) -> dict[int, dict]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError(f"{path} does not match the approved PREPARE-IMAGES-01 manifest")
    return {entry["image"]: entry for entry in json.loads(raw)["pages"]}


def read_gray(directory: Path, entry: dict) -> np.ndarray:
    path = directory / f"{entry['image']:03}.png"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry["prepared_sha256"]:
        raise ValueError(f"{path} does not match the approved PNG SHA-256")
    # IMREAD_GRAYSCALE uses the PNG decoder's luminance conversion.
    gray = cv.imdecode(np.frombuffer(raw, dtype=np.uint8), cv.IMREAD_GRAYSCALE)
    if gray is None or list(gray.shape[::-1]) != entry["prepared_size"]:
        raise ValueError(f"{path} could not be decoded at its approved dimensions")
    return gray


def masked_template(patch: np.ndarray, width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    resized = cv.resize(patch, (width, height), interpolation=cv.INTER_AREA)
    dy, dx = np.ogrid[:height, :width]
    dx = abs(dx + 0.5 - width / 2) / width
    dy = abs(dy + 0.5 - height / 2) / height
    # Use the ornament shell. Ignore the interior inscription and background corners.
    mask = ~(((dy < 0.19) & (dx < 0.32)) | ((dy > 0.31) & (dx > 0.31)))
    return 255 - resized, mask.astype(np.uint8)


def correlation(ink: np.ndarray, template: np.ndarray, mask: np.ndarray) -> np.ndarray:
    scores = cv.matchTemplate(ink, template, cv.TM_CCOEFF_NORMED, mask=mask)
    scores[~np.isfinite(scores)] = -1
    return np.clip(scores, -1, 1, out=scores)


class TemplateBank:
    def __init__(self, patches: dict[str, np.ndarray]):
        self.patches = patches
        self.coarse = {False: [], True: []}
        for style, patch in patches.items():
            height, width = patch.shape
            scales = (1.0,) if style == "gold" else BASE_SCALES
            if style == "solid":
                scales += SMALL_SCALES
            for scale in scales:
                template, mask = masked_template(
                    patch, round(width * scale / 2), round(height * scale / 2)
                )
                self.coarse[style == "gold"].append((style, scale, template, mask))

    def scan(self, gray: np.ndarray, opening: bool) -> tuple[list[Candidate], list[Candidate]]:
        half = 255 - cv.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv.INTER_AREA)
        candidates = []
        for style, scale, template, mask in self.coarse[opening]:
            height, width = template.shape
            if height > half.shape[0] or width > half.shape[1]:
                continue
            scores = correlation(half, template, mask)
            ys, xs = np.where((scores >= COARSE_MIN) & (scores == cv.dilate(scores, PEAK_KERNEL)))
            for y, x in zip(ys.tolist(), xs.tolist()):
                candidates.append(Candidate(
                    (2 * x, 2 * y, 2 * (x + width), 2 * (y + height)),
                    float(scores[y, x]), style, scale,
                ))
        baseline = suppress(
            [c for c in candidates if c.scale not in SMALL_SCALES and c.score >= 0.60],
            distance=20,
        )
        return suppress(candidates, distance=18), baseline

    def fit(self, gray: np.ndarray, box: Box, styles: tuple[str, ...]) -> Candidate:
        left, top, right, bottom = box
        width, height = right - left, bottom - top
        margin = 6
        x0, y0 = max(0, left - margin), max(0, top - margin)
        x1 = min(gray.shape[1], right + margin)
        y1 = min(gray.shape[0], bottom + margin)
        ink = 255 - gray[y0:y1, x0:x1]
        best = Candidate(box, -1.0, styles[0])
        for style in styles:
            for dw, dh in ((0, 0), (1, 1), (-1, -1), (0, 1), (1, 0), (-1, 0), (0, -1),
                           (2, 2), (-2, -2)):
                w, h = width + dw, height + dh
                if w > ink.shape[1] or h > ink.shape[0]:
                    continue
                template, mask = masked_template(self.patches[style], w, h)
                scores = correlation(ink, template, mask)
                _, score, _, (x, y) = cv.minMaxLoc(scores)
                if score > best.score:
                    best = Candidate((x0 + x, y0 + y, x0 + x + w, y0 + y + h), score, style)
        return best


def rect(contour: np.ndarray) -> Box:
    x, y, w, h = cv.boundingRect(contour)
    return x, y, x + w, y + h


def contour_proposals(gray: np.ndarray) -> tuple[list[Candidate], list[Candidate]]:
    """Propose closed shells and enclosed chambers by geometry and topology."""
    shells, chambers = [], []
    for threshold in (140, 190):
        contours, hierarchy = cv.findContours(
            (gray < threshold).astype(np.uint8), cv.RETR_TREE, cv.CHAIN_APPROX_SIMPLE
        )
        if hierarchy is None:
            continue
        shell_indices = set()
        for i, trace in enumerate(contours):
            x, y, w, h = cv.boundingRect(trace)
            parent_index = hierarchy[0, i, 3]
            shell = 33 <= w <= 68 and 42 <= h <= 87 and 0.74 <= w / h <= 0.84
            chamber = (parent_index != -1 and 25 <= w <= 56 and 21 <= h <= 46
                       and 1.10 <= w / h <= 1.34)
            if not (shell or chamber):
                continue
            fill = cv.contourArea(trace) / (w * h)
            if shell and 0.60 <= fill <= 0.71:
                shells.append(Candidate((x, y, x + w, y + h), threshold == 140, "shell"))
                shell_indices.add(i)
            if chamber and 0.64 <= fill <= 0.84:
                if parent_index in shell_indices:
                    parent = rect(contours[parent_index])
                else:
                    # The rim may belong to a larger component when it touches adjacent text.
                    dx, dy = round((w / 0.78 - w) / 2), round((h / 0.50 - h) / 2)
                    parent = (max(0, x - dx), max(0, y - dy),
                              min(gray.shape[1], x + w + dx), min(gray.shape[0], y + h + dy))
                chambers.append(Candidate(parent, threshold == 140, "chamber"))
    return suppress(shells, MATCH_DISTANCE), suppress(chambers, MATCH_DISTANCE)


def interior_is_light(gray: np.ndarray, box: Box) -> bool:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    interior = gray[y0 + round(0.35*h):y0 + round(0.65*h),
                    x0 + round(0.27*w):x0 + round(0.73*w)]
    return np.count_nonzero(interior < 180) / interior.size < 0.01


def detect(gray: np.ndarray, bank: TemplateBank, opening: bool) -> tuple[list[dict], dict]:
    start = perf_counter()
    coarse, baseline = bank.scan(gray, opening)
    scan_seconds = perf_counter() - start
    start = perf_counter()
    shells, chambers = contour_proposals(gray)
    contours = suppress(shells + chambers, MATCH_DISTANCE)
    contour_seconds = perf_counter() - start
    starts = coarse + [c for c in contours if all(not nearby(c.box, t.box) for t in coarse)]
    detections, unresolved = [], []
    styles = ("gold",) if opening else ("outline", "solid", "lower_filled")
    for proposal in starts:
        hit = next((shell for shell in shells if nearby(shell.box, proposal.box)), None)
        chamber = any(nearby(c.box, proposal.box) for c in chambers)
        fit_box = hit.box if hit else proposal.box
        fit_styles = styles if proposal.style in {"shell", "chamber"} else (proposal.style,)
        fit = bank.fit(gray, fit_box, fit_styles)
        if fit.score < ACCEPT_WITH_CONTOUR and fit_styles != styles:
            fit = bank.fit(gray, fit_box, styles)
        use_shell = hit is not None and max(abs(a - b) for a, b in zip(hit.box, fit.box)) <= 3
        box = hit.box if use_shell else fit.box
        evidence = {
            "template_score": round(fit.score, 6),
            "coarse_score": round(proposal.score, 6) if proposal.style in styles else None,
            "shell_contour": use_shell,
            "chamber_contour": chamber,
        }
        threshold = ACCEPT_WITH_CONTOUR if use_shell or chamber else ACCEPT_TEMPLATE_ONLY
        if fit.score < threshold:
            if fit.score >= REVIEW_MIN or hit is not None or chamber:
                unresolved.append({"box_prepared": box, "evidence": evidence})
            continue
        flags = []
        if not use_shell:
            flags.append("outline_estimated")
        if not chamber:
            flags.append("chamber_unconfirmed")
        if not use_shell and not chamber:
            flags.append("template_only")
        if proposal.style not in styles:
            flags.append("contour_rescue")
        if not opening and box[2] - box[0] < 48:
            flags.append("small_ornament")
        if interior_is_light(gray, box):
            flags.append("light_interior")
        detections.append({
            "box_prepared": box,
            "localization": "outer_contour" if use_shell else "fitted_template",
            "template_style": fit.style,
            "evidence": evidence,
            "flags": flags,
        })

    kept = []
    for marker in sorted(detections, key=lambda m: (-m["evidence"]["template_score"], m["box_prepared"])):
        if all(not nearby(marker["box_prepared"], other["box_prepared"]) for other in kept):
            kept.append(marker)
    kept.sort(key=lambda m: (center(m["box_prepared"])[1], -center(m["box_prepared"])[0]))
    comparison = {
        "baseline_template_boxes": [c.box for c in baseline],
        "contour_boxes": [c.box for c in contours],
        "rejected_candidates": unresolved,
        "overlapping_detections_suppressed": len(detections) - len(kept),
        "template_scan_seconds": round(scan_seconds, 6),
        "contour_scan_seconds": round(contour_seconds, 6),
    }
    return kept, comparison


def native_box(box: Box, crop: Box) -> Box:
    x0, y0, x1, y1 = box
    dx, dy = crop[:2]
    return x0 + dx, y0 + dy, x1 + dx, y1 + dy


def detect_page(gray: np.ndarray, entry: dict, bank: TemplateBank) -> tuple[dict, dict]:
    page = entry["image"]
    markers, comparison = detect(gray, bank, entry["layout"] == "opening")
    for index, marker in enumerate(markers, start=1):
        box = marker["box_prepared"]
        marker["id"] = f"p{page:03}-{index:02}"
        marker["box_native"] = native_box(box, entry["crop_box"])
        marker["center_prepared"] = center(box)
        marker["center_native"] = center(marker["box_native"])
    return {
        "page": page,
        "pdf_page": entry["pdf_page"],
        "png": f"{page:03}.png",
        "png_sha256": entry["prepared_sha256"],
        "size_prepared": entry["prepared_size"],
        "size_native": entry["native_size"],
        "crop_native": entry["crop_box"],
        "layout": entry["layout"],
        "count": len(markers),
        "flags": ["no_detection"] if not markers else [],
        "rejected_candidate_count": len(comparison["rejected_candidates"]),
        "markers": markers,
    }, {"page": page, **comparison}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write into the same directory so readers see one complete JSON revision.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        except BaseException:
            stream.close()
            temporary.unlink()
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--page", type=int, help="Process only this image number (1–604)")
    parser.add_argument("--output", type=Path, required=True, help="Destination JSON file")
    parser.add_argument("--comparison", type=Path, help="Destination for method comparison and rejected proposals")
    parser.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.comparison and args.output.resolve() == args.comparison.resolve():
        parser.error("--output and --comparison must be different files")

    manifest = load_manifest(args.manifest)
    if args.page is not None and args.page not in manifest:
        parser.error("--page must identify an approved image (1–604)")
    pages = [args.page] if args.page is not None else sorted(manifest)
    cv.setNumThreads(1)
    layouts = {manifest[page]["layout"] for page in pages}
    exemplar_pages = {page for page, _ in EXEMPLARS.values() if manifest[page]["layout"] in layouts}
    exemplars = {page: read_gray(args.images, manifest[page]) for page in exemplar_pages}
    bank = TemplateBank({
        style: exemplars[page][y0:y1, x0:x1]
        for style, (page, (x0, y0, x1, y1)) in EXEMPLARS.items()
        if page in exemplars
    })

    def process(number: int) -> tuple[dict, dict]:
        gray = exemplars[number] if number in exemplars else read_gray(args.images, manifest[number])
        return detect_page(gray, manifest[number], bank)

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results, comparisons = zip(*pool.map(process, pages))
    wall_seconds = perf_counter() - start
    total = sum(page["count"] for page in results)
    write_json(args.output, {
        "format_version": 1,
        "mission": "ET-V4 — AYAH-MARKER-DETECTION-01",
        "prepared_manifest_sha256": MANIFEST_SHA256,
        "coordinates": "zero-based pixel-edge coordinates, boxes [left, top, right, bottom)",
        "page_count": len(results),
        "marker_count": total,
        "pages": results,
    })
    if args.comparison:
        write_json(args.comparison, {
            "format_version": 1,
            "performance": {
                "python": platform.python_version(),
                "opencv": cv.__version__,
                "platform": platform.platform(),
                "jobs": args.jobs,
                "wall_seconds": round(wall_seconds, 6),
                "pages_per_second": round(len(results) / wall_seconds, 4),
            },
            "pages": comparisons,
        })
    print(f"{len(results)} pages, {total} markers, {wall_seconds:.2f} seconds")


if __name__ == "__main__":
    main()
