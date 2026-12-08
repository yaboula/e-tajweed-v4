"""Straight line segmentation and validation on official MASTER-606 PNGs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tools.ayah_markers import PREPARED, load_manifest
from tools.color_palette import DEFAULT_DATASET, TEXT_MANIFEST_SHA256, read_rgb, tagged_bytes


THRESHOLDS = (175, 205, 225, 235)
SENSITIVITY = (240, 245)
PAGE = 3


def line_peaks(core):
    profile = core.sum(axis=1).astype(np.float64)
    smooth = cv.GaussianBlur(profile[:, None], (1, 31), 1, sigmaY=5)[:, 0]
    if not smooth.max() > 0 or np.ptp(smooth) == 0:
        raise ValueError("The page has no detectable line peaks")
    # This experiment targets the regular MASTER-606 layout at its original scale.
    lags = range(55, 140)
    best_correlation, pitch = max((float(np.corrcoef(smooth[:-lag], smooth[lag:])[0, 1]), lag)
                                  for lag in lags)
    maxima = np.flatnonzero((smooth >= smooth.max() / 4)
                           & (smooth >= np.r_[0, smooth[:-1]])
                           & (smooth >= np.r_[smooth[1:], 0]))
    kept = []
    for row in sorted(map(int, maxima), key=lambda y: (-smooth[y], y)):
        if all(abs(row - previous) >= pitch * 0.64 for previous in kept):
            kept.append(row)
    if len(kept) < 2:
        raise ValueError("The page has fewer than two line peaks")
    return sorted(kept), pitch, best_correlation


def mask_metrics(darkest):
    """Count occupied pixels and vertical or diagonal foreground links at a seam."""
    occupied = {}
    links = {}
    for level in (*THRESHOLDS, *SENSITIVITY):
        core = darkest <= level
        row_count = core.sum(axis=1)
        below = cv.dilate(core[1:].astype(np.uint8), np.ones((1, 3), dtype=np.uint8)) != 0
        occupied[level] = np.r_[0, row_count[:-1] + row_count[1:]]
        links[level] = np.r_[0, (core[:-1] & below).sum(axis=1)]
    return occupied, links


def segment(rgb, markers):
    darkest = rgb.min(axis=2)
    peaks, pitch, correlation = line_peaks(darkest <= THRESHOLDS[0])
    occupied, links = mask_metrics(darkest)
    cuts = []
    for n, (upper, lower) in enumerate(zip(peaks, peaks[1:]), 1):
        margin = pitch // 5
        choices = range(upper + margin, lower - margin + 1)
        middle = (upper + lower) / 2

        def rank(y):
            intersects_marker = any(box[1] < y < box[3] for box in markers.values())
            return (intersects_marker, tuple(links[t][y] for t in THRESHOLDS), occupied[225][y],
                    occupied[235][y], abs(y - middle), y)

        y = min(choices, key=rank)
        baseline = min(choices, key=lambda row: (occupied[175][row], abs(row - middle), row))
        cuts.append({"cut": n, "y": y, "projection_only_y": baseline,
                     "search_interval_y": [choices.start, choices.stop],
                     "support_clear_choices": [row for row in choices if links[235][row] == 0],
                     "adjacent_ink_pixels": {t: int(occupied[t][y]) for t in occupied},
                     "cross_seam_pixels": {t: int(links[t][y]) for t in links},
                     "projection_cross_seam_pixels": {t: int(links[t][baseline]) for t in links}})
    return {"peaks_y": peaks, "estimated_pitch_px": pitch, "pitch_correlation": round(correlation, 6),
            "cuts": cuts}


def crossing_components(rgb, cuts, links=None):
    darkest = rgb.min(axis=2)
    for level in (*THRESHOLDS, *SENSITIVITY):
        selected = [cut for cut in cuts if links is None or links[level][cut["y"]]]
        if selected:
            _, _, stats, _ = cv.connectedComponentsWithStats((darkest <= level).astype(np.uint8), connectivity=8)
            boxes = stats[1:]
        for cut in cuts:
            y = cut["y"]
            rows = boxes[(boxes[:, 1] < y) & (y < boxes[:, 1] + boxes[:, 3])] if cut in selected else []
            crossing = [{"box_prepared": [x, top, x + width, top + height], "pixels": area}
                        for x, top, width, height, area in (list(map(int, row)) for row in rows)]
            cut.setdefault("crossing_components", {})[level] = crossing


def overview(image, cuts, destination):
    width, height = image.size
    paper = Image.new("RGB", (width + 94, height), "#F8F5F7")
    paper.paste(image)
    draw = ImageDraw.Draw(paper)
    ink = "#A32187"
    cut_font = ImageFont.load_default(size=13)
    for item in cuts:
        y = item["y"]
        for x in range(0, width, 16):
            draw.line((x, y, min(width - 1, x + 7), y), fill=ink)
        draw.text((width + 5, y - 10), f"C{item['cut']:02}  {y}", font=cut_font, fill=ink)
    paper.save(destination)


def detail_sheet(image, rgb, cuts, destination):
    windows = []
    for item in cuts:
        y = item["y"]
        hits = np.flatnonzero((rgb[y-1:y+1].min(axis=2) <= 235).any(axis=0))
        if hits.size:
            for group in np.split(hits, np.flatnonzero(np.diff(hits) > 24) + 1):
                windows.append((item["cut"], y, int(np.median(group))))
    if not windows:
        return []
    tile_w, tile_h, columns = 360, 185, 3
    sheet = Image.new("RGB", (tile_w * columns, 38 + tile_h * ((len(windows) + columns - 1) // columns)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), "MASTER-606 / p003   |   Vecindades de corte x3   |   Violeta: limite entre filas", fill="#161616",
              font=ImageFont.load_default(size=17))
    font = ImageFont.load_default(size=14)
    regions = []
    for i, (cut, y, x) in enumerate(windows):
        x0 = max(0, min(image.width - 110, x - 55))
        x1 = x0 + 110
        if i > 0 and windows[i - 1][0] == cut:
            x0 = max(x0, (windows[i - 1][2] + x) // 2)
        if i + 1 < len(windows) and windows[i + 1][0] == cut:
            x1 = min(x1, (windows[i + 1][2] + x) // 2)
        box = (x0, y - 22, x1, y + 22)
        patch = image.crop(box).resize(((x1 - x0) * 3, 132), Image.Resampling.NEAREST)
        tx, ty = (i % columns) * tile_w + 12, 38 + (i // columns) * tile_h
        sheet.paste(patch, (tx, ty + 27))
        draw.text((tx, ty + 2), f"C{cut:02}  y={y}   x={x}", font=font, fill="#161616")
        for dx in range(0, patch.width, 16):
            draw.line((tx + dx, ty + 92, tx + min(patch.width - 1, dx + 7), ty + 92), fill="#A32187")
        regions.append({"cut": cut, "box_prepared": list(box), "scale": 3})
    sheet.save(destination)
    return regions


def run(args):
    entry = load_manifest(args.manifest)[PAGE]
    rgb = read_rgb(args.images, entry)
    index = json.loads(tagged_bytes(args.text / "manifest.json", TEXT_MANIFEST_SHA256))
    name = f"pages/{PAGE:03}.json"
    page_hash = next(item["sha256"] for item in index["files"] if item["file"] == name)
    page = json.loads(tagged_bytes(args.text / name, page_hash))
    numbered = [f["numbered_marker"] for f in page["fragments"] if f["numbered_marker"]]
    markers = {item["id"]: item["box_prepared"] for item in numbered}
    result = segment(rgb, markers)
    cuts = result["cuts"]
    crossing_components(rgb, cuts)
    image = Image.fromarray(rgb)
    y_edges = [0, *(item["y"] for item in cuts), image.height]
    lines = []
    line_arrays = []
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    (output / "lines").mkdir()
    offsets = entry["crop_box"][:2]
    for line, (start, end) in enumerate(zip(y_edges, y_edges[1:]), 1):
        box = [0, start, image.width, end]
        native = [value + offsets[i % 2] for i, value in enumerate(box)]
        file = f"lines/line-{line:02}.png"
        image.crop(box).save(output / file)
        with Image.open(output / file) as saved:
            line_arrays.append(np.array(saved))
        lines.append({"line": line, "box_prepared": box, "box_native": native, "file": file,
                      "png_sha256": sha256((output / file).read_bytes()).hexdigest()})
    reconstructed = np.concatenate(line_arrays)
    if (not np.array_equal(reconstructed, rgb)
            or sha256(reconstructed.tobytes()).hexdigest() != entry["retained_rgb_sha256"]):
        raise ValueError("The line PNGs do not reconstruct every original RGB pixel")
    for item in cuts:
        item["y_native"] = item["y"] + offsets[1]
    assigned = []
    for ident, box in markers.items():
        inside = [line["line"] for line in lines if line["box_prepared"][1] <= box[1]
                  and box[3] <= line["box_prepared"][3]]
        assigned.append({"id": ident, "box_prepared": box, "contained_in_line": inside[0] if inside else None})
    overview(image, cuts, output / "page-003-cuts.png")
    details = detail_sheet(image, rgb, cuts, output / "details.png")
    result.update(page=PAGE, prepared_png_sha256=entry["prepared_sha256"], dimensions=list(image.size),
                  pdf_page=entry["pdf_page"], exact_rgb_reconstruction=True, lines=lines,
                  markers=assigned, detail_regions=details,
                  coordinates="zero-based, half-open. A seam at y separates rows y-1 and y.",
                  ownership_review="Visual assessment is recorded separately in docs/line-segmentation-01.md.")
    (output / "segmentation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Page {PAGE:03}: {len(lines)} lines, {len(cuts)} cuts, exact RGB reconstruction")


def scan(args):
    from tools.line_layout import page_result

    manifest = load_manifest(args.manifest)
    requested = sorted(set(args.pages)) if args.pages else sorted(manifest)
    index = json.loads(tagged_bytes(args.text / "manifest.json", TEXT_MANIFEST_SHA256))
    hashes = {item["file"]: item["sha256"] for item in index["files"]}
    started = perf_counter()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        for number in requested:
            name = f"pages/{number:03}.json"
            page = json.loads(tagged_bytes(args.text / name, hashes[name]))
            if page["page"] != number:
                raise ValueError(f"Unexpected page identity in {name}")
            entry = manifest[number]
            result = page_result(read_rgb(args.images, entry), entry, page)
            stream.write(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
    print(f"{len(requested)} pages checked in {perf_counter() - started:.3f}s")


def render(args):
    with args.from_inventory.open(encoding="utf-8") as stream:
        result = next((row for line in stream if (row := json.loads(line))["page"] == args.page), None)
    if result is None:
        raise ValueError(f"Page {args.page:03} is absent from the inventory")
    entry = load_manifest(args.manifest)[args.page]
    rgb = read_rgb(args.images, entry)
    height, width = rgb.shape[:2]
    if result["prepared_png_sha256"] != entry["prepared_sha256"]:
        raise ValueError("The inventory was made from another PNG")
    rebuilt = sha256()
    last = 0
    verified = []
    for band in result["bands"]:
        x0, start, x1, stop = band["box_prepared"]
        if (x0, start, x1) != (0, last, width) or not last < stop <= height:
            raise ValueError("The inventory bands are not a full-width partition")
        pixels = rgb[start:stop]
        if sha256(pixels.tobytes()).hexdigest() != band["rgb_sha256"]:
            raise ValueError("A band does not match its stored pixel digest")
        rebuilt.update(pixels.tobytes())
        last = stop
        verified.append((band, pixels))
    if last != height or rebuilt.hexdigest() != entry["retained_rgb_sha256"]:
        raise ValueError("The inventory does not reconstruct the approved raster")
    args.output.mkdir(parents=True, exist_ok=False)
    for band, pixels in verified:
        Image.fromarray(pixels).save(args.output / f"{band['band']:02}-{band['kind']}.png")
    overview(Image.fromarray(rgb), result["cuts"], args.output / f"page-{args.page:03}-cuts.png")
    print(f"Page {args.page:03}: {len(verified)} bands reconstructed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--text", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inventory", action="store_true", help="write one JSON record per page")
    parser.add_argument("--pages", nargs="+", type=int, choices=range(1, 605), metavar="1–604")
    parser.add_argument("--from-inventory", type=Path, help="render only one previously measured page")
    parser.add_argument("--page", type=int, choices=range(1, 605), metavar="1–604")
    args = parser.parse_args()
    cv.setNumThreads(1)
    if args.inventory and args.from_inventory is None and args.page is None:
        scan(args)
    elif args.from_inventory is not None and args.page and not args.inventory and not args.pages:
        render(args)
    elif not (args.inventory or args.from_inventory or args.page or args.pages):
        run(args)
    else:
        parser.error("use --inventory [--pages ...], or --from-inventory FILE --page N")


if __name__ == "__main__":
    main()
