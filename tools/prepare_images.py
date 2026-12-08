"""Extract the native MASTER-606 JPEGs and crop their rectangular interiors."""

import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image
import pymupdf


ROOT = Path(__file__).resolve().parents[1]
OPENING_BOX = (184, 181, 817, 1232)
REGULAR_BOX = (30, 48, 970, 1452)
TALL_PAGES = {426, 562}
TOP_OVERRIDES = {187: 49, 250: 49}
BOTTOM_OVERRIDES = {
    6: 1455, 26: 1455, 422: 1454, 461: 1455, 462: 1455,
    509: 1455, 553: 1454, 556: 1454, 560: 1455,
}
MARGINAL_EXCLUSIONS = {
    77: ("right-margin note", (970, 227, 1000, 307)),
    315: ("right-margin note", (970, 227, 1000, 307)),
    565: ("unidentified top-right fragment", (986, 0, 1000, 17)),
}
LEGEND_CONTACTS = {
    6: (100, 1455, 106, 1457),
    461: (351, 1455, 357, 1458),
}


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


def visible_legend_row(rgb, footer_y):
    # Measure the horizontal stroke across both boxes, away from the page number.
    start = footer_y - 9
    band = rgb[start:footer_y + 1, 65:925].astype(np.int16)
    red, green, blue = band.transpose(2, 0, 1)
    visible = (green - red > 20) & (green - blue > 8)
    rows = np.flatnonzero((visible[:, :350].sum(axis=1) > 240) & (visible[:, 510:].sum(axis=1) > 235))
    if not rows.size:
        raise ValueError("Legend stroke is missing")
    return start + int(rows[0])


def crop_geometry(number, rgb):
    height, width = rgb.shape[:2]
    expected_height = 1533 if number in TALL_PAGES else 1531
    if (width, height) != (1000, expected_height):
        raise ValueError(f"Unexpected native dimensions: {width} x {height}")
    if number in (1, 2):
        return OPENING_BOX, {
            "layout": "opening",
            "excluded_components": ["outer frame", "tajweed legend"],
            "exceptions": ["opening frame and legend"],
        }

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
    first_legend = visible_legend_row(rgb, footer_y)
    x0, default_top, x1, default_bottom = REGULAR_BOX
    top = TOP_OVERRIDES.get(number, default_top)
    bottom = BOTTOM_OVERRIDES.get(number, default_bottom)
    if bottom > first_legend:
        raise ValueError(f"Crop enters the legend at y={first_legend}")

    exceptions = []
    if number in TALL_PAGES:
        exceptions.append("1533 px native height")
    if expected_offset != -75:
        exceptions.append("shifted footer rule")
    if top != default_top:
        exceptions.append("exterior heading extends one row lower")
    if bottom != default_bottom:
        exceptions.append("interior stroke extends below the common crop")

    geometry = {
        "layout": "regular",
        "header_spans_x": spans,
        "footer_rule_y": footer_y,
        "first_visible_legend_row": first_legend,
        "excluded_components": ["outer frame", "outer heading", "tajweed legend", "exterior page number"],
        "exceptions": exceptions,
    }
    if number in MARGINAL_EXCLUSIONS:
        kind, region = MARGINAL_EXCLUSIONS[number]
        geometry["marginal_exclusion"] = {"kind": kind, "native_region": region}
    if number in LEGEND_CONTACTS:
        geometry["legend_contact"] = {
            "kind": "interior stroke joins the exterior legend rule",
            "excluded_contact_region": LEGEND_CONTACTS[number],
        }
    return (x0, top, x1, bottom), geometry


def crop_pixels(rgb, box):
    x0, y0, x1, y1 = box
    height, width = rgb.shape[:2]
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError(f"Crop outside native image: {box}")
    return rgb[y0:y1, x0:x1]


def apply_crop(rgb, box):
    return Image.fromarray(crop_pixels(rgb, box))


def verify_pixels(rgb, box, png_path):
    source = crop_pixels(rgb, box)
    with Image.open(png_path) as png:
        height, width = source.shape[:2]
        if png.format != "PNG" or png.mode != "RGB" or png.size != (width, height):
            raise ValueError("Expected an RGB PNG with the exact crop dimensions")
        if "transparency" in png.info:
            raise ValueError("Unexpected PNG transparency")
        saved = np.asarray(png)
    if not np.array_equal(source, saved):
        raise ValueError("A retained RGB pixel differs from the native JPEG")
    return sha256(source.tobytes())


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


@contextmanager
def checked_master(master):
    sources = json.loads((ROOT / "sources/manifest.json").read_text(encoding="utf-8"))["inputs"]
    source = next(item for item in sources if item["path"] == "tajwid-warsh.pdf")
    expected_sha256 = source["sha256"]
    if file_sha256(master) != expected_sha256:
        raise ValueError("MASTER-606 SHA-256 differs from sources/manifest.json")
    with pymupdf.open(master) as document:
        if document.page_count != 606:
            raise ValueError("Expected 606 physical PDF pages")
        yield document, expected_sha256
    if file_sha256(master) != expected_sha256:
        raise ValueError("MASTER-606 changed during processing")


def extract_native(master, output):
    total_bytes = 0
    with checked_master(master) as (document, _):
        output.mkdir(parents=True, exist_ok=False)
        for number in range(1, 605):
            _, jpeg = native_jpeg(document, number + 1)
            (output / f"{number:03}.jpg").write_bytes(jpeg)
            total_bytes += len(jpeg)
    print(json.dumps({"images_extracted": 604, "native_bytes": total_bytes}))


def process_page(document, number, output, verify, check_native=False):
    # Page index 2 is the first Quran image in the pinned 606-page source.
    xref, jpeg = native_jpeg(document, number + 1)
    if check_native:
        jpeg_path = output / "native" / f"{number:03}.jpg"
        if jpeg_path.read_bytes() != jpeg:
            raise ValueError("Saved JPEG differs from the PDF's embedded stream")
    png_path = output / "prepared" / f"{number:03}.png"
    with Image.open(BytesIO(jpeg)) as image:
        if image.format != "JPEG" or image.mode != "RGB":
            raise ValueError("Native stream does not decode as RGB JPEG")
        rgb = np.asarray(image)
    box, geometry = crop_geometry(number, rgb)
    if not verify:
        apply_crop(rgb, box).save(png_path, compress_level=3)
    pixel_hash = verify_pixels(rgb, box, png_path)
    x0, y0, x1, y1 = box
    retained = (x1 - x0) * (y1 - y0)
    return {
        "image": number,
        "pdf_page": number + 2,
        "pdf_image_xref": xref,
        "native_size": [rgb.shape[1], rgb.shape[0]],
        "native_sha256": sha256(jpeg),
        "native_bytes": len(jpeg),
        "crop_box": list(box),
        "prepared_size": [x1 - x0, y1 - y0],
        "prepared_mode": "RGB",
        "prepared_sha256": file_sha256(png_path),
        "prepared_bytes": png_path.stat().st_size,
        "retained_pixels": retained,
        "removed_pixels": rgb.shape[0] * rgb.shape[1] - retained,
        "retained_rgb_sha256": pixel_hash,
        **geometry,
    }


def run(master, output, verify):
    start = perf_counter()
    native_dir = output / "native"
    if native_dir.exists() and (
        not native_dir.is_dir()
        or {path.name for path in native_dir.iterdir()} != {f"{n:03}.jpg" for n in range(1, 605)}
    ):
        raise ValueError("Unexpected files in native")
    check_native = native_dir.is_dir()
    pages = []
    with checked_master(master) as (document, master_sha256):
        if not verify:
            (output / "prepared").mkdir(parents=True, exist_ok=False)
        for number in range(1, 605):
            try:
                pages.append(process_page(document, number, output, verify, check_native))
            except ValueError as error:
                raise ValueError(f"Image {number:03}: {error}") from error

    if len({page["native_sha256"] for page in pages}) != len(pages):
        raise ValueError("Repeated native JPEGs")
    if {path.name for path in (output / "prepared").iterdir()} != {f"{n:03}.png" for n in range(1, 605)}:
        raise ValueError("Unexpected files in prepared")
    summary = {
        "images_verified": len(pages),
        "layouts": dict(Counter(page["layout"] for page in pages)),
        "native_bytes": sum(page["native_bytes"] for page in pages),
        "prepared_bytes": sum(page["prepared_bytes"] for page in pages),
        "retained_pixels": sum(page["retained_pixels"] for page in pages),
        "removed_pixels": sum(page["removed_pixels"] for page in pages),
        "common_crop_images": sum(tuple(page["crop_box"]) == REGULAR_BOX for page in pages),
        "marginal_exclusions": sum("marginal_exclusion" in page for page in pages),
        "legend_contacts": sum("legend_contact" in page for page in pages),
    }
    report = {
        "mission": "ET-V4 — PREPARE-IMAGES-01",
        "format_version": 3,
        "profile": "rectangular RGB interiors",
        "master_sha256": master_sha256,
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
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--output", type=Path, help="Prepare or verify the rectangular PNGs")
    destination.add_argument("--extract-native", type=Path, help="Write the original JPEG streams to a separate directory")
    parser.add_argument("--verify", action="store_true", help="Check a previous run without writing files")
    args = parser.parse_args()
    if args.extract_native is not None:
        if args.verify:
            parser.error("--verify requires --output")
        extract_native(args.master, args.extract_native)
    else:
        run(args.master, args.output, args.verify)


if __name__ == "__main__":
    main()
