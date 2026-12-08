"""Audit every prepared MASTER-606 boundary and split only witnessed source text."""

import argparse
from collections import Counter
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

import cv2 as cv
import numpy as np

from tools.audit_ayah_marker_numbers import CORPUS_SHA256, read_json
from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, load_manifest, read_gray, write_json


NUMBER_PATH = ROOT / "generated/ayah-marker-number-recognition-01"
RECOGNITION_SHA256 = "6cdcbc808ed1cb0214b6830033ec3028d43beab013f8c3956fece7017c412b21"
AUDIT_SHA256 = "28f59226bf087ab66bcdceb2533c5bbe6f66dfb16ba8abe517b0dd4a4258aacb"
ATTRIBUTION = "interword_whitespace_to_previous_page"
REVIEW_PIXEL_COUNT = 25
WORD = re.compile(r"\S+")
# These substitutions apply only to transient evidence matching keys.
BASE_LETTERS = str.maketrans({
    "آ": "ا", "أ": "ا", "إ": "ا", "ٱ": "ا", "ى": "ي", "ے": "ي", "ی": "ي",
    "ؤ": "و", "ئ": "ي", "ة": "ه", "ک": "ك",
})


def fixed_json(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path} does not match the approved source SHA-256")
    return json.loads(raw)


def source_words(text):
    words = []
    for token in WORD.finditer(text):
        body = key(token.group())
        if body:
            words.append((token.start(), token.end(), body))
    return words


def key(text):
    return "".join(char for char in text.translate(BASE_LETTERS)
                   if "ء" <= char <= "غ" or "ف" <= char <= "ي")


def visual_mask(gray, page):
    clean = gray.copy()
    for top, bottom in page["header_bands_prepared_y"]:
        clean[max(0, top - 7):bottom + 7, :] = 255
    for marker in page["markers"]:
        x0, y0, x1, y1 = marker["box_prepared"]
        clean[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 255
    return clean


def after_marker(gray, marker, row_end_offset=50):
    height, width = gray.shape
    y = round(marker["center_prepared"][1])
    row_start = max(0, y - 37)
    row_end = min(height, y + row_end_offset)
    left = max(0, marker["box_prepared"][0] - 2)
    return ((0, row_start, left, row_end), (0, row_end, width, height))


def before_marker(gray, marker):
    height, width = gray.shape
    y = round(marker["center_prepared"][1])
    row_start = max(0, y - 50)
    row_end = min(height, y + 37)
    right = min(width, marker["box_prepared"][2] + 2)
    return ((0, 0, width, row_start), (right, row_start, width, row_end))


def crop(gray, box):
    x0, y0, x1, y1 = box
    return gray[y0:y1, x0:x1]


def region_support(gray, box):
    panel = crop(gray, box)
    if not panel.size:
        return {"box_prepared": box, "components": 0, "component_pixels": 0,
                "foreground_pixels": 0, "dense_rows": 0, "dense_columns": 0}
    _, _, stats, _ = cv.connectedComponentsWithStats(
        (panel < 182).astype(np.uint8), connectivity=8
    )
    kept = stats[1:][(stats[1:, 4] >= 12) & (stats[1:, 2] >= 3) & (stats[1:, 3] >= 5)]
    foreground = panel < 200
    return {
        "box_prepared": box, "components": len(kept), "component_pixels": int(kept[:, 4].sum()),
        "foreground_pixels": int(foreground.sum()),
        "dense_rows": int((foreground.sum(axis=1) >= 6).sum()),
        "dense_columns": int((foreground.sum(axis=0) >= 3).sum()),
    }


def signals(regions):
    return {
        "components": any(region["components"] > 0 for region in regions),
        "projection": any(region["dense_rows"] >= 5 and region["dense_columns"] >= 5
                          for region in regions),
        "weak_residue": any(region["foreground_pixels"] > REVIEW_PIXEL_COUNT for region in regions),
    }


def geometry_status(tail, head):
    if tail["components"] and tail["projection"] and head["projection"]:
        return "continuation_candidate"
    if any(tail.values()) or not head["projection"]:
        return "needs_geometry_review"
    return "no_continuation"


def load_inputs(corpus_path, recognition_path, audit_path):
    corpus = fixed_json(corpus_path, CORPUS_SHA256)
    numbered = fixed_json(recognition_path, RECOGNITION_SHA256)
    audit = fixed_json(audit_path, AUDIT_SHA256)
    if (numbered["prepared_manifest_sha256"] != MANIFEST_SHA256
            or [p["page"] for p in numbered["pages"]] != list(range(1, 605))
            or audit["visual_results_sha256"] != RECOGNITION_SHA256
            or audit["sequence"]["status"] != "match"):
        raise ValueError("The approved numbering audit must cover all 604 pages")
    lookup = {(row["sura_no"], row["aya_no"]): row for row in corpus}
    by_page, all_ids = {}, []
    checks = audit["sequence"]["checks"]
    for page in numbered["pages"]:
        anchors = []
        for marker in page["markers"]:
            if marker["status"] == "empty":
                continue
            check = checks[marker["id"]]
            loc = (check["section"], marker["visual_number"])
            if check["check"] != "match" or check["expected_number"] != loc[1]:
                raise ValueError(f"Unverified verse marker {marker['id']}")
            row = lookup[loc]
            anchor = {"marker_id": marker["id"], "corpus_id": row["id"],
                      "sura": loc[0], "ayah": loc[1], "box_prepared": marker["box_prepared"],
                      "center_prepared": marker["center_prepared"]}
            anchors.append(anchor)
            all_ids.append(row["id"])
        if not anchors:
            raise ValueError(f"No numbered marker on page {page['page']}")
        by_page[page["page"]] = {"first": anchors[0], "last": anchors[-1]}
    if all_ids != [row["id"] for row in corpus]:
        raise ValueError("The visual verse identity sequence disagrees with the original corpus order")
    return numbered["pages"], by_page, {row["id"]: row for row in corpus}


def anchored_similarity(observation, expected, reverse=False):
    if min(len(observation), len(expected)) < 8:
        return 0.0
    if reverse:
        observation, expected = observation[::-1], expected[::-1]
    span = min(len(observation), len(expected))
    left = range(max(8, span - 4), min(span + 5, len(observation) + 1))
    right = range(max(8, span - 4), min(span + 5, len(expected) + 1))
    return max(0.95 * SequenceMatcher(None, observation[:a], expected[:b], autojunk=False).ratio()
               + 0.05 * min(a, b) / span for a in left for b in right)


def rank_ocr(text, observations):
    if not observations[0] or not observations[1]:
        return []
    words = source_words(text)
    ranked = []
    for i in range(1, len(words)):
        before = "".join(word[2] for word in words[:i])
        after = "".join(word[2] for word in words[i:])
        left = [anchored_similarity(raw, before, reverse=True) for raw in observations[0]]
        right = [anchored_similarity(raw, after) for raw in observations[1]]
        ranked.append({
            "offset": words[i][0], "score": round((median(left) + median(right)) / 2, 6),
            "left_best": round(max(left), 6), "right_best": round(max(right), 6),
        })
    return sorted(ranked, key=lambda result: -result["score"])


def lexical_witness(text, left_phrase, right_phrase):
    words = source_words(text)
    left = [word[2] for word in source_words(left_phrase)]
    right = [word[2] for word in source_words(right_phrase)]
    if not left or not right or min(sum(map(len, left)), sum(map(len, right))) < 4:
        raise ValueError("A witness must contain visible letters on both sides")
    values = [word[2] for word in words]
    offsets = []
    for i in range(len(left), len(words) - len(right) + 1):
        if values[i - len(left):i] == left and values[i:i + len(right)] == right:
            offsets.append(words[i][0])
    if len(offsets) != 1:
        raise ValueError(f"The two visual witnesses match {len(offsets)} boundaries in the candidate verse")
    return offsets[0]


def fragments(row, before_page, cut):
    original = row["aya_text"]
    words = source_words(original)
    word_index = next((i for i, word in enumerate(words) if word[0] == cut), 0)
    if not word_index or not 0 < cut < len(original):
        raise ValueError("The cut must separate two original words")
    separator = original[words[word_index - 1][1]:cut]
    if not separator or not separator.isspace():
        raise ValueError("Unexpected source content between witnessed words")
    if ord(original[-1]) != 0xFC00 + row["aya_no"] - 1:
        raise ValueError("The encoded verse-end character disagrees with the source verse")
    parts = [{"page": before_page, "span_unicode": (0, cut), "text": original[:cut]},
             {"page": before_page + 1, "span_unicode": (cut, len(original)), "text": original[cut:]}]
    editorial = [{"span_unicode": (len(original) - 1, len(original)), "role": "encoded_verse_end",
                  "page": before_page + 1}]
    editorial.extend({"span_unicode": (i, i + 1), "role": "rub_al_hizb_sign",
                      "page": before_page if i < cut else before_page + 1}
                     for i, char in enumerate(original) if char == "\u06de")
    return {
        "verse": {"id": row["id"], "sura": row["sura_no"], "ayah": row["aya_no"]},
        "cut_unicode": cut, "text_length": len(original), "fragments": parts,
        "original_text_sha256_utf8": hashlib.sha256(original.encode("utf-8")).hexdigest(),
        "separator_span_unicode": (cut - len(separator), cut),
        "separator_codepoints": [f"U+{ord(ch):04X}" for ch in separator],
        "editorial_units": editorial,
        "recomposes_original": "".join(part["text"] for part in parts) == original,
    }


def ocr_observations(data, page):
    return tuple([key(value["7"]["text"]) for name, value in data.items()
                  if name.startswith(f"{page:03}-{side}-") and "7" in value] for side in (0, 1))


def resolve(record, row, witnessed, ocr):
    page = record["pages"][0]
    if record["geometry"] == "no_continuation":
        if witnessed:
            raise ValueError(f"Review record supplied for an automatic negative at {page}")
        return {"status": "no_continuation", "resolution": "automatic_geometry"}
    if record["geometry"] == "needs_geometry_review":
        if witnessed and witnessed["kind"] == "no_continuation":
            return {"status": "no_continuation", "resolution": "visual_residue_review",
                    "visual_witness": witnessed}
        if not witnessed:
            return {"status": "unresolved", "resolution": "geometry_review_pending"}
    if witnessed and witnessed["kind"] != "continuation":
        raise ValueError(f"Unexpected visual review type at {page}")
    ranked = rank_ocr(row["aya_text"], ocr_observations(ocr, page))
    strong = (len(ranked) >= 2 and min(ranked[0]["left_best"], ranked[0]["right_best"]) >= 0.85
              and ranked[0]["score"] - ranked[1]["score"] >= 0.075)
    evidence = {"ocr_top_candidates": ranked[:3], "ocr_sufficient_for_exact_cut": strong}
    if witnessed:
        if witnessed["corpus_id"] != row["id"]:
            raise ValueError(f"Visual witness at boundary {page} names a different verse")
        cut = lexical_witness(row["aya_text"], witnessed["left_phrase"], witnessed["right_phrase"])
        return {"status": "continuation", "resolution": "visual_lexical_witness", **evidence,
                "visual_witness": witnessed, **fragments(row, page, cut)}
    if strong:
        return {"status": "continuation", "resolution": "automatic_ocr", **evidence,
                **fragments(row, page, ranked[0]["offset"])}
    return {"status": "unresolved", "resolution": "exact_cut_review_pending", **evidence}


def ocr_clips(left, right, number, directory):
    for i, panel in enumerate((left[-92:], right[:95])):
        variants = {
            "gray": panel,
            "threshold": np.where(panel < 195, 0, 255).astype(np.uint8),
            "contrast": np.clip((panel.astype(np.float32) - 85) * 255 / 145, 0, 255).astype(np.uint8),
        }
        for name, image in variants.items():
            scaled = cv.resize(image, None, fx=2, fy=2, interpolation=cv.INTER_CUBIC)
            framed = cv.copyMakeBorder(scaled, 15, 15, 22, 22, cv.BORDER_CONSTANT, value=255)
            if not cv.imwrite(str(directory / f"{number:03}-{i}-{name}.png"), framed):
                raise OSError("Could not write an OCR clip")


def analyze(pages, anchors, corpus, manifest, images, witness, ocr, ocr_directory=None):
    previous, results = None, []
    for page in pages:
        number = page["page"]
        if page["png_sha256"] != manifest[number]["prepared_sha256"]:
            raise ValueError(f"Number recognition uses a different image on page {number}")
        gray = visual_mask(read_gray(images, manifest[number]), page)
        first = anchors[number]["first"]
        if previous is not None:
            left = anchors[number - 1]["last"]
            if first["corpus_id"] != left["corpus_id"] + 1:
                raise ValueError(f"Number sequence breaks at boundary {number - 1}")
            tail = [region_support(previous, box) for box in after_marker(previous, left)]
            head = [region_support(gray, box) for box in before_marker(gray, first)]
            geometry = geometry_status(signals(tail), signals(head))
            record = {
                "pages": (number - 1, number),
                "pdf_pages": (manifest[number - 1]["pdf_page"], manifest[number]["pdf_page"]),
                "last_numbered_left": left, "first_numbered_right": first, "geometry": geometry,
                "after_left_marker": tail, "before_right_marker": head,
            }
            if geometry == "continuation_candidate" and ocr_directory is not None:
                ocr_clips(previous, gray, number - 1, ocr_directory)
            row = corpus[first["corpus_id"]]
            record.update(resolve(record, row, witness.get(str(number - 1)), ocr))
            results.append(record)
        previous = gray
    unknown = set(witness) - {str(record["pages"][0]) for record in results}
    if unknown:
        raise ValueError(f"Witness entries outside the analyzed boundaries: {sorted(unknown)}")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--recognition", type=Path, default=NUMBER_PATH / "recognition.json")
    parser.add_argument("--audit", type=Path, default=NUMBER_PATH / "audit.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--witness", type=Path)
    parser.add_argument("--ocr", type=Path)
    parser.add_argument("--prepare-ocr", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog", type=Path)
    args = parser.parse_args()
    inputs = {path.resolve() for path in (args.manifest, args.recognition, args.audit, args.corpus,
                                          args.witness, args.ocr) if path is not None}
    if any(path.resolve() in inputs for path in (args.output, args.catalog) if path is not None):
        parser.error("Output paths must differ from the source paths")
    if args.catalog is not None and args.catalog.resolve() == args.output.resolve():
        parser.error("--catalog and --output must be different files")
    cv.setNumThreads(1)
    started = perf_counter()
    manifest = load_manifest(args.manifest)
    pages, anchors, corpus = load_inputs(args.corpus, args.recognition, args.audit)
    witness = read_json(args.witness)["boundaries"] if args.witness else {}
    ocr = read_json(args.ocr)["results"] if args.ocr else {}
    if args.prepare_ocr is not None:
        args.prepare_ocr.mkdir(parents=True, exist_ok=True)
    results = analyze(pages, anchors, corpus, manifest, args.images, witness, ocr, args.prepare_ocr)
    metadata = {
        "format_version": 1, "mission": "ET-V4 — AYAH-PAGE-CONTINUATION-01",
        "prepared_manifest_sha256": MANIFEST_SHA256, "corpus_sha256": CORPUS_SHA256,
        "recognition_sha256": RECOGNITION_SHA256, "audit_sha256": AUDIT_SHA256,
        "witness_sha256": hashlib.sha256(args.witness.read_bytes()).hexdigest() if args.witness else None,
        "ocr_experiment_sha256": hashlib.sha256(args.ocr.read_bytes()).hexdigest() if args.ocr else None,
        "unicode_convention": "zero-based code-point offsets and half-open spans",
        "interword_separator_policy": ATTRIBUTION,
    }
    write_json(args.output, {
        **metadata, "boundary_count": len(results),
        "status_counts": dict(Counter(record["status"] for record in results)),
        "resolution_counts": dict(Counter(record["resolution"] for record in results)),
        "boundaries": results,
    })
    if args.catalog is not None:
        entries = [record for record in results if record["status"] == "continuation"]
        write_json(args.catalog, {**metadata, "continuation_count": len(entries),
                                  "continuations": entries})
    print(f"{len(results)} boundaries in {perf_counter() - started:.3f} seconds")


if __name__ == "__main__":
    main()
