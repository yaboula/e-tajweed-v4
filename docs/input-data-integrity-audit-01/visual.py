"""Run independent grayscale visual screens and generate private review panels."""

import argparse
import json
from io import BytesIO
import math
from pathlib import Path
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw
import pymupdf

from audit import BOUNDARY, DATASET, NUMBER, PREPARED, read, require

BASMALA_TEMPLATES = {1: (84, 223, 552, 298), 106: (215, 586, 760, 652)}
RISK_PAGES = [1, 2, 6, 50, 77, 85, 86, 106, 113, 121, 130, 187, 207, 208, 264, 315, 317, 318,
              354, 355, 356, 461, 508, 531, 565, 568, 590, 601, 604]


def gray_png(images, n):
    raw = np.frombuffer((images / f"{n:03}.png").read_bytes(), dtype=np.uint8)
    return cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)


def scale_half(image):
    return cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def basmala_matches(gray, template):
    small = scale_half(gray)
    delta = (small.shape[1] - template.shape[1]) // 2
    start, stop = max(0, delta - 22), min(small.shape[1], delta + 22 + template.shape[1])
    response = cv2.matchTemplate(small[:, start:stop], template, cv2.TM_CCOEFF_NORMED)
    values = []
    while True:
        _, score, _, (x, y) = cv2.minMaxLoc(response)
        if score < 0.30:
            break
        values.append({"y": 2 * y, "x": 2 * (start + x), "score": round(score, 5)})
        response[max(0, y - 25):y + 26, :] = -1
    return values


def tail_screen(gray, page, threshold):
    """Measure ink group span left of the last ornament and below its text row."""
    marker = next(m for m in reversed(page["markers"]) if m["status"] == "numbered")
    x, y, _, bottom = marker["box_prepared"]
    center = round(marker["center_prepared"][1])
    mask = np.array(gray < threshold, dtype=np.uint8)
    for top, end in page["header_bands_prepared_y"]:
        mask[top:end, :] = 0
    for m in page["markers"]:
        a, b, c, d = m["box_prepared"]
        mask[max(0, b - 2):d + 2, max(0, a - 2):c + 2] = 0
    # Deliberately use half-open windows tied to the last box and horizontal
    # span, independently of the official dark-component and dense-row rules.
    windows = (mask[max(0, y - 8):min(gray.shape[0], bottom + 12), :max(0, x - 5)],
               mask[min(gray.shape[0], max(bottom + 5, center + 48)):, :])
    result = []
    for window in windows:
        if not window.size:
            result.append({"pixels": 0, "span": 0, "peak_row": 0})
            continue
        ys, xs = np.nonzero(window)
        result.append({"pixels": len(xs), "span": int(np.ptp(xs)) + 1 if xs.size else 0,
                       "peak_row": int(window.sum(axis=1).max())})
    return result


def sheet(items, path, columns=3, tile=(320, 100)):
    width, height = tile
    out = Image.new("RGB", (columns * width, ((len(items) + columns - 1) // columns) * height), "white")
    canvas = ImageDraw.Draw(out)
    for i, (label, im) in enumerate(items):
        x, y = i % columns * width, i // columns * height
        canvas.text((x + 4, y + 3), label, fill="black")
        im.thumbnail((width - 10, height - 23))
        out.paste(im, (x + 4, y + 20))
    out.save(path)


def review_panels(source, output, images, pages, basmala, ranked):
    boundaries = read(source / "generated" / BOUNDARY / "boundary-inventory.json")["boundaries"]
    corpus = read(source / "warshData_v2-1.json")
    def with_images(n):
        with Image.open(images / f"{n:03}.png") as original:
            return original.convert("RGB")
    parts = []
    for n in dict.fromkeys([85, 317, 354, 355, 207, 508, 531] + ranked[:5]):
        left, right = with_images(n), with_images(n + 1)
        parts.append((f"{n:03} last 115 pixels", left.crop((0, left.height - 115, left.width, left.height))))
        parts.append((f"{n+1:03} first 115 pixels", right.crop((0, 0, right.width, 115))))
    sheet(parts, output / "boundary-samples.png", columns=2, tile=(950, 147))
    samples = []
    sample_pages = random.Random(60604).sample([n for n in range(3, 605) if n not in RISK_PAGES], 6)
    for n in sorted(sample_pages):
        image = with_images(n)
        image.save(output / f"blind-markers-{n:03}.png")
        samples.append(n)
    basmala_parts = []
    for n in (1, 2, 106, 187, 208, 604):
        im = with_images(n)
        rows = [m for m in basmala if m["page"] == n]
        if rows:
            match = rows[0]
            x, y = match["x"], match["y"]
            origin = BASMALA_TEMPLATES[1 if n <= 2 else 106]
            w, h = origin[2:]
            box = (max(0, x - 20), max(0, y - 8), min(im.width, x + w - origin[0] + 20),
                   min(im.height, y + h - origin[1] + 8))
        else:
            box = (0, 8, im.width, 210)
        basmala_parts.append((f"Page {n:03} / {box}", im.crop(box)))
    sheet(basmala_parts, output / "basmala-samples.png", columns=2, tile=(600, 145))
    exceptions = [(p["page"], m) for p in pages for m in p["markers"]
                  if m["certainty"] != "matching_segmentations"]
    chips = []
    for n, m in exceptions:
        x, y, r, b = m["box_prepared"]
        im = with_images(n)
        chip = im.crop((max(0, x - 8), max(0, y - 8), min(im.width, r + 8), min(im.height, b + 8)))
        chips.append((m["id"], chip.resize((chip.width * 2, chip.height * 2))))
    sheet(chips, output / "number-exceptions-blind.png", columns=7, tile=(134, 174))
    lexical = []
    for b in boundaries:
        if b["status"] == "continuation":
            verse_id = b["verse"]["id"]
            original = corpus[verse_id - 1]["aya_text"]
            cut = b["cut_unicode"]
            lexical.append({"pages": b["pages"], "id": verse_id, "cut": cut,
                            "adjacent_source": [original[:cut].split()[-2:], original[cut:].split()[:2]]})
    return {"blind_pages": samples, "lexical_comparison": lexical,
            "number_exceptions_order": [m["id"] for _, m in exceptions]}



def compare_annotations(pages, observations):
    widths = []
    for page, rows in observations["markers"].items():
        actual = pages[int(page) - 1]["markers"]
        for (wanted, x, y), marker in zip(rows, actual, strict=True):
            distance = math.dist((x, y), marker["center_prepared"])
            require(wanted == marker["visual_number"] and distance <= 12, f"Visual sample: {marker['id']}")
            widths.append(distance)
    exceptions = {m["id"]: m["visual_number"] for p in pages for m in p["markers"]
                  if m["certainty"] != "matching_segmentations"}
    require(observations["number_exceptions"] == exceptions, "Visual number exceptions differ")
    return {"blind_numbered": len(widths), "blind_max_center_px": round(max(widths), 2),
            "number_exceptions": len(exceptions), "blank": sum(x is None for x in exceptions.values())}


def associate_basmala(found, pages):
    headers = [(p["page"], bottom) for p in pages for _, bottom in p["header_bands_prepared_y"]]
    headings = [(sura, item) for sura, item in enumerate(headers, 1) if sura != 9]
    by_position = sorted(found, key=lambda match: (match["page"], match["y"]))
    pairs = []
    for (sura, (n, y)), match in zip(headings, by_position, strict=True):
        n2, y2 = match["page"], match["y"]
        require((n == n2 and 0 <= y2 - y <= 100) or (n2 == n + 1 and y2 < 35 and y > 1250),
                f"Inconsistent position of basmala for sura {sura}")
        pairs.append({"sura": sura, "header_page": n, "basmala_page": n2, "basmala_y": y2})
    return pairs


def review_crop(source, output, manifest):
    items = []
    cases = {6: (70, 1405, 145, 1470), 461: (322, 1405, 382, 1470), 77: (920, 195, 1000, 325),
             315: (920, 195, 1000, 325), 565: (945, 0, 1000, 65)}
    with pymupdf.open(source / "tajwid-warsh.pdf") as document:
        for page, box in cases.items():
            entry = manifest[page - 1]
            with Image.open(BytesIO(document.xref_stream_raw(entry["pdf_image_xref"]))) as native:
                window = native.crop(box)
            overlay = window.copy()
            x, y, right, bottom = entry["crop_box"]
            wx, wy, wr, wb = box
            pen = ImageDraw.Draw(overlay)
            for column in (x, right):
                if wx <= column < wr:
                    pen.line((column - wx, 0, column - wx, overlay.height), fill="red")
            for row in (y, bottom):
                if wy <= row < wb:
                    pen.line((0, row - wy, overlay.width, row - wy), fill="red")
            for label, image in ((f"{page:03} native {box}", window),
                                 (f"{page:03} exclusive crop {entry['crop_box']}", overlay)):
                items.append((label, image.resize((image.width * 3, image.height * 3))))
    sheet(items, output / "crop-samples.png", columns=2, tile=(400, 390))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    prepared = args.source / "generated" / PREPARED
    images = prepared / "prepared"
    pages = read(args.source / "generated" / NUMBER / "recognition.json")["pages"]
    templates = {}
    for page, (x, y, r, b) in BASMALA_TEMPLATES.items():
        templates[page] = scale_half(gray_png(images, page)[y:b, x:r])
    all_candidates, tail = [], []
    for page in pages:
        n = page["page"]
        gray = gray_png(images, n)
        ref = 1 if n <= 2 else 106
        for match in basmala_matches(gray, templates[ref]):
            all_candidates.append({"page": n, "template_page": ref, **match})
        if n < len(pages):
            signal = {t: tail_screen(gray, page, t) for t in (180, 210, 230)}
            tail.append({"page": n, "signals": signal})
    candidate_scores = sorted(all_candidates, key=lambda x: -x["score"])
    basmala = [m for m in candidate_scores if m["score"] >= 0.70]
    for match in basmala:
        n = match["page"]
        page = read(args.source / "generated" / DATASET / "pages" / f"{n:03}.json")
        match["listed_editorial_fields"] = sorted(page["editorial"])
        match["listed_header_on_page"] = bool(page["editorial"]["sura_headers"])
    def tail_score(item):
        return max(s["pixels"] for s in item["signals"][210])
    ranked = [m["page"] for m in sorted(tail, key=tail_score, reverse=True)]
    tail_parts = []
    for number in ranked[:20]:
        with Image.open(images / f"{number:03}.png") as original:
            tail_parts.append((f"{number:03} last 111 px",
                               original.crop((0, original.height - 111, original.width, original.height))))
    sheet(tail_parts, args.output / "tail-ranked.png", columns=2, tile=(680, 108))
    metadata = review_panels(args.source, args.output, images, pages, basmala, ranked)
    pairs = associate_basmala(basmala, pages)
    review_crop(args.source, args.output, read(prepared / "manifest.json")["pages"])
    result = {"basmala_matches": basmala, "basmala_to_headers": pairs, "basmala_near_threshold": candidate_scores[len(basmala):len(basmala) + 20],
              "tail_windows": tail, "tail_highest_pages": ranked[:20], **metadata}
    if args.observations:
        result["sample_comparison"] = compare_annotations(pages, read(args.observations))
    (args.output / "visual.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Basmala matches", len(basmala), "on", len({m["page"] for m in basmala}), "pages")
    print("Tail rank", ranked[:20])
    print("Blind pages", metadata["blind_pages"])


if __name__ == "__main__":
    main()
