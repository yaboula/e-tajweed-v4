"""Extract the native MASTER-606 JPEGs and remove their exterior frame."""

import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image
import pymupdf


ROOT = Path(__file__).resolve().parents[1]
OPENING_BOX = (184, 181, 817, 1349)
TALL_PAGES = {426, 562}
RIGHT_NOTES = {77, 315}
TOP_RIGHT_FRAGMENT = 565
HEADER_END = 48
BODY_LEFT, BODY_RIGHT = 30, 970
REGULAR_LEFT, REGULAR_RIGHT = 24, 977


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def green_rule(rgb):
    red, green, blue = rgb.astype(np.int16).transpose(2, 0, 1)
    return (green - red > 75) & (green - blue > 50) & (red < 80)


def header_spans(rgb):
    columns = np.flatnonzero(green_rule(rgb[:3]).any(axis=0))
    runs = np.split(columns, np.flatnonzero(np.diff(columns) > 7) + 1)
    return [(int(run[0]), int(run[-1]) + 1) for run in runs if run.size and run[-1] - run[0] > 100]


def legend_bounds(rgb, footer_y):
    # Below the ornament, these four narrow windows contain the legend's vertical rules.
    red, green, blue = rgb[footer_y + 34:footer_y + 69].astype(np.int16).transpose(2, 0, 1)
    strong = ((green - red > 55) & (green - blue > 30) & (red < 140)).mean(axis=0)
    faint = ((green - red > 20) & (green - blue > 8)).mean(axis=0)
    guards = []
    for left, right in ((20, 34), (450, 469), (530, 552), (963, 983)):
        columns = np.flatnonzero(strong[left:right] > 0.6) + left
        pale_columns = np.flatnonzero(faint[left:right] > 0.7) + left
        if not columns.size or not pale_columns.size:
            raise ValueError(f"Expected a legend rule in x=[{left}, {right})")
        start, end = int(columns[0]) - 2, int(columns[-1]) + 3
        if pale_columns[0] < start or pale_columns[-1] >= end:
            raise ValueError("A legend rule extends beyond its guard")
        guards.append((start, end))
    first, inner_left, inner_right, last = guards
    return first[0], inner_left[1], inner_right[0], last[1]


def crop_geometry(number, rgb):
    height, width = rgb.shape[:2]
    expected_height = 1533 if number in TALL_PAGES else 1531
    if (width, height) != (1000, expected_height):
        raise ValueError(f"Unexpected native dimensions: {width} x {height}")
    if number in (1, 2):
        return OPENING_BOX, [], {"layout": "opening", "exceptions": ["rectangular opening"]}

    spans = header_spans(rgb)
    if len(spans) != 2:
        raise ValueError(f"Unexpected header panels: {spans}")
    (left0, left1), (right0, right1) = spans
    left_in_range = 105 <= left0 <= 110 and 294 <= left1 <= 579
    right_in_range = 699 <= right0 <= 704 and 889 <= right1 <= 894
    if not left_in_range or not right_in_range:
        raise ValueError(f"Header panels outside measured limits: {spans}")

    footer = green_rule(rgb[-90:])
    rule_rows = np.flatnonzero((footer[:, 55:440].sum(axis=1) > 300) & (footer[:, 560:945].sum(axis=1) > 300))
    expected_offset = {3: -77, 583: -74}.get(number, -75)
    if not rule_rows.size or int(rule_rows[0]) - 90 != expected_offset:
        raise ValueError("Footer rule outside measured limits")
    footer_y = height + expected_offset
    foot_left, foot_center_left, foot_center_right, foot_right = legend_bounds(rgb, footer_y)
    x0 = REGULAR_LEFT
    x1 = width if number in RIGHT_NOTES or number == TOP_RIGHT_FRAGMENT else REGULAR_RIGHT
    if not (x0 <= foot_left < foot_center_left < foot_center_right < foot_right <= x1):
        raise ValueError("A legend outline extends outside the crop")
    exceptions = []
    if number in TALL_PAGES:
        exceptions.append("1533 px native height")
    if expected_offset != -75:
        exceptions.append("shifted footer rule")
    if left1 - left0 > 200:
        exceptions.append("extended header panels")
    if foot_right == REGULAR_RIGHT:
        exceptions.append("right legend reaches widened crop boundary")

    transparent = [
        (x0, 0, left0 - 2, HEADER_END),
        (left1 + 2, 0, right0 - 2, HEADER_END),
        (x0, HEADER_END, BODY_LEFT, footer_y - 2),
        (foot_center_left, footer_y - 2, foot_center_right, footer_y + 30),
    ]
    if number == TOP_RIGHT_FRAGMENT:
        transparent.extend([(right1 + 2, 0, 986, HEADER_END), (986, 17, x1, HEADER_END)])
        exceptions.append("unidentified top-right fragment preserved")
    else:
        transparent.append((right1 + 2, 0, x1, HEADER_END))

    if number in RIGHT_NOTES:
        # The source cuts these notes at its right edge. Preserve every available pixel.
        note_start, note_end = 227, 307
        if np.count_nonzero(rgb[231:304, 980:].max(axis=2) < 90) < 50:
            raise ValueError("Expected right-margin note is missing")
        transparent.extend([
            (BODY_RIGHT, HEADER_END, x1, note_start),
            (BODY_RIGHT, note_end, x1, footer_y - 2),
        ])
        exceptions.append("right-margin note extends to native boundary")
    else:
        transparent.append((BODY_RIGHT, HEADER_END, x1, footer_y - 2))
    if foot_left > x0:
        transparent.append((x0, footer_y - 2, foot_left, height))
    if foot_right < x1:
        transparent.append((foot_right, footer_y - 2, x1, height))

    return (x0, 0, x1, height), transparent, {
        "layout": "regular",
        "header_spans_x": spans,
        "footer_rule_y": footer_y,
        "footer_legend_bounds_x": [foot_left, foot_center_left, foot_center_right, foot_right],
        "exceptions": exceptions,
    }


def apply_crop(rgb, box, transparent):
    x0, y0, x1, y1 = box
    source = rgb[y0:y1, x0:x1]
    if not transparent:
        return Image.fromarray(source)

    rgba = np.empty((*source.shape[:2], 4), dtype=np.uint8)
    rgba[:, :, :3] = source
    rgba[:, :, 3] = 255
    for left, top, right, bottom in transparent:
        rgba[top - y0:bottom - y0, left - x0:right - x0] = 0
    return Image.fromarray(rgba)


def verify_pixels(rgb, box, transparent, png_path):
    x0, y0, x1, y1 = box
    keep = np.zeros(rgb.shape[:2], dtype=bool)
    keep[y0:y1, x0:x1] = True
    for left, top, right, bottom in transparent:
        if not (x0 <= left < right <= x1 and y0 <= top < bottom <= y1):
            raise ValueError(f"Transparency box outside crop: {(left, top, right, bottom)}")
        keep[top:bottom, left:right] = False
    with Image.open(png_path) as png:
        expected_mode = "RGBA" if transparent else "RGB"
        if png.format != "PNG" or png.mode != expected_mode or png.size != (x1 - x0, y1 - y0):
            raise ValueError("Incorrect PNG format, mode or dimensions")
        saved = np.asarray(png)
    in_crop = keep[y0:y1, x0:x1]
    if transparent and (not np.array_equal(saved[:, :, 3], in_crop * 255) or saved[~in_crop].any()):
        raise ValueError("Incorrect transparent pixels")
    retained = rgb[keep]
    if not np.array_equal(retained, saved[:, :, :3][in_crop]):
        raise ValueError("A retained RGB pixel differs from the native JPEG")
    return keep, sha256(retained.tobytes())


def inspect_removed(rgb, keep):
    removed = rgb[~keep].astype(np.int16)
    red, green, blue = removed.T
    colored = ((red > green + 19) | (blue > green + 19)) & (removed.min(axis=1) < 187)
    neutral_dark = (removed.max(axis=1) < 110) & ~((green - red > 17) & (green - blue > 7))
    suspicious = colored | neutral_dark
    flat = np.flatnonzero(~keep)[suspicious]
    rows, cols = np.unravel_index(flat, keep.shape)
    return [[int(x), int(y)] for x, y in zip(cols, rows)]


def native_jpeg(document, index):
    page = document[index]
    images = page.get_images(full=True)
    displayed = page.get_image_info(xrefs=True)
    if page.rotation or len(images) != 1 or len(displayed) != 1:
        raise ValueError("Expected a single, unrotated image")
    xref, soft_mask = images[0][:2]
    if displayed[0]["xref"] != xref or soft_mask:
        raise ValueError("Unexpected layer or image mask")
    if page.get_fonts() or page.get_drawings() or page.first_annot:
        raise ValueError("Additional PDF content outside the embedded image")
    if displayed[0]["bbox"] != tuple(page.rect):
        raise ValueError("Native image does not fill the physical page")
    if document.xref_get_key(xref, "Filter") != ("name", "/DCTDecode"):
        raise ValueError("Expected a native JPEG stream")
    return xref, document.xref_stream_raw(xref)


def process_page(document, number, output, verify):
    # Page index 2 is the first Quran image in the pinned 606-page source.
    xref, jpeg = native_jpeg(document, number + 1)
    jpeg_path = output / "native" / f"{number:03}.jpg"
    png_path = output / "prepared" / f"{number:03}.png"
    with Image.open(BytesIO(jpeg)) as image:
        if image.format != "JPEG" or image.mode != "RGB":
            raise ValueError("Native stream does not decode as RGB JPEG")
        rgb = np.asarray(image)
    box, transparent, geometry = crop_geometry(number, rgb)
    if not verify:
        jpeg_path.write_bytes(jpeg)
        apply_crop(rgb, box, transparent).save(png_path, compress_level=3)
    if jpeg_path.read_bytes() != jpeg:
        raise ValueError("Saved JPEG differs from the PDF's embedded stream")
    keep, pixel_hash = verify_pixels(rgb, box, transparent, png_path)
    outside_candidates = []
    if geometry["layout"] == "regular":
        outside_candidates = inspect_removed(rgb, keep)
        if len(outside_candidates) > 8:
            raise ValueError(f"Unexpected pixels at the proposed cut: {outside_candidates[:12]}")
    x0, y0, x1, y1 = box
    return {
        "image": number,
        "pdf_page": number + 2,
        "pdf_image_xref": xref,
        "native_size": [rgb.shape[1], rgb.shape[0]],
        "native_sha256": sha256(jpeg),
        "native_bytes": len(jpeg),
        "crop_box": list(box),
        "transparent_boxes": [list(rect) for rect in transparent],
        "prepared_size": [x1 - x0, y1 - y0],
        "prepared_sha256": file_sha256(png_path),
        "prepared_bytes": png_path.stat().st_size,
        "retained_pixels": int(keep.sum()),
        "removed_pixels": int(keep.size - keep.sum()),
        "retained_rgb_sha256": pixel_hash,
        "removed_pixel_review_points": outside_candidates,
        **geometry,
    }


def run(master, output, verify):
    start = perf_counter()
    sources = json.loads((ROOT / "sources/manifest.json").read_text(encoding="utf-8"))["inputs"]
    source = next(item for item in sources if item["path"] == "tajwid-warsh.pdf")
    if file_sha256(master) != source["sha256"]:
        raise ValueError("MASTER-606 SHA-256 differs from sources/manifest.json")
    if not verify:
        (output / "native").mkdir(parents=True, exist_ok=False)
        (output / "prepared").mkdir(exist_ok=False)
    pages = []
    with pymupdf.open(master) as document:
        if document.page_count != 606:
            raise ValueError("Expected 606 physical PDF pages")
        for number in range(1, 605):
            try:
                pages.append(process_page(document, number, output, verify))
            except ValueError as error:
                raise ValueError(f"Image {number:03}: {error}") from error

    if len({page["native_sha256"] for page in pages}) != len(pages):
        raise ValueError("Repeated native JPEGs")
    if file_sha256(master) != source["sha256"]:
        raise ValueError("MASTER-606 changed during processing")
    for folder, ext in [("native", "jpg"), ("prepared", "png")]:
        if {path.name for path in (output / folder).iterdir()} != {f"{n:03}.{ext}" for n in range(1, 605)}:
            raise ValueError(f"Unexpected files in {folder}")
    summary = {
        "images_verified": len(pages),
        "layouts": dict(Counter(page["layout"] for page in pages)),
        "native_bytes": sum(page["native_bytes"] for page in pages),
        "prepared_bytes": sum(page["prepared_bytes"] for page in pages),
        "retained_pixels": sum(page["retained_pixels"] for page in pages),
        "removed_pixels": sum(page["removed_pixels"] for page in pages),
        "removed_pixel_review_points": sum(len(page["removed_pixel_review_points"]) for page in pages),
    }
    report = {
        "mission": "ET-V4 — PREPARE-IMAGES-01",
        "format_version": 2,
        "master_sha256": source["sha256"],
        "coordinates": "zero-based native pixels, half-open rectangles [left, top, right, bottom)",
        "summary": summary,
        "pages": pages,
    }
    manifest = output / "manifest.json"
    if verify:
        observed = json.loads(json.dumps(report))
        if observed != json.loads(manifest.read_text(encoding="utf-8")):
            raise ValueError("Manifest differs from the recomputed report")
    else:
        manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({**summary, "elapsed_seconds": round(perf_counter() - start, 3)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", type=Path, default=ROOT / "tajwid-warsh.pdf")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true", help="Check a previous run without writing files")
    args = parser.parse_args()
    run(args.master, args.output, args.verify)


if __name__ == "__main__":
    main()
