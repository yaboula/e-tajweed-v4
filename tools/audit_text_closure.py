"""Corroborate the v2 openings and Unicode consumption rules for the final audit."""

import argparse
from collections import Counter
import json
from pathlib import Path
from unicodedata import normalize

import cv2 as cv
import numpy as np

from tools import page_text_dataset as base
from tools.ayah_markers import PREPARED, ROOT
from tools.page_text_contract import correspondence_spans, printed_ayah_number
from tools.page_text_dataset_v2 import DEFAULT_DATASET


# Alternate exemplar windows selected on the prepared images at full resolution.
EXEMPLARS = ((2, (82, 224, 548, 300)), (604, (214, 130, 756, 196)))
NORMAL_FORMS = ("NFC", "NFD", "NFKC", "NFKD")


def grayscale(images, page):
    png = images / f"{page:03}.png"
    return cv.imdecode(np.frombuffer(png.read_bytes(), np.uint8), cv.IMREAD_GRAYSCALE)


def opening_evidence(pages, sections, manifest, images):
    records = [(p["page"], item) for p in pages for item in p["editorial"]["opening_basmalas"]]
    by_sura = {item["sura"]: (page, item) for page, item in records}
    if len(records) != 113 or set(by_sura) != set(range(1, 115)) - {9}:
        raise ValueError("Incorrect basmala inventory")
    markers = {f["numbered_marker"]["id"]: f for p in pages for f in p["fragments"] if f["numbered_marker"]}
    templates = []
    for page, (x0, y0, x1, y1) in EXEMPLARS:
        templates.append(grayscale(images, page)[y0:y1, x0:x1])
    evidence = []
    for section in sections:
        sura = section["section"]
        header_page = section["header"]["page"]
        first_id = section["first_marker"]
        first = markers[first_id]
        page = int(first_id[1:4])
        if (first["sura"], first["ayah"]) != (sura, 1) or page - header_page not in (0, 1):
            raise ValueError(f"Unexpected first numbered marker for sura {sura}")
        start = section["header"]["band_prepared_y"][1] if page == header_page else 0
        first_box = first["numbered_marker"]["box_prepared"]
        stop = (first_box[1] + first_box[3]) // 2
        # Include the following text lines for the negative control after the ninth header.
        if sura == 9:
            stop = max(stop, start + 180)
        gray = grayscale(images, page)
        template = templates[int(page > 2)]
        height, width = template.shape
        _, score, _, (x, y) = cv.minMaxLoc(cv.matchTemplate(gray[start:stop], template, cv.TM_CCOEFF_NORMED))
        matched = [x, y + start, x + width, y + start + height]
        row = {"sura": sura, "header_page": header_page, "page": page, "first_marker": first_id,
               "match_score": round(score, 6), "matched_box": matched}
        if sura == 9:
            if score >= 0.70:
                raise ValueError("Unexpected basmala-shaped match after the ninth header")
        else:
            declared_page, record = by_sura[sura]
            box = record["box_prepared"]
            ox, oy = manifest[page]["crop_box"][:2]
            if (declared_page != page or record["header_page"] != header_page
                    or record["id"] != f"basmala-s{sura:03}"
                    or record["box_native"] != [box[0] + ox, box[1] + oy, box[2] + ox, box[3] + oy]
                    or score < 0.70 or not (box[0] <= matched[0] < matched[2] <= box[2]
                                             and box[1] <= matched[1] < matched[3] <= box[3])):
                raise ValueError(f"Sura {sura}: basmala corroboration failed: {row}, declared box {box}")
            row["declared_box"] = box
        evidence.append(row)
    return evidence


def unicode_evidence(pages, corpus):
    checked = Counter()
    rejected = Counter()
    for page in pages:
        for fragment in page["fragments"]:
            source = corpus[fragment["id"]]
            original = source["aya_text"]
            start, end = fragment["span_unicode"]
            terminal = fragment["kind"] in ("complete", "final")
            expected_number = source["aya_no"] if terminal else None
            textual_end = end - int(terminal)
            expected_spans = ((start, textual_end),) if start < textual_end else ()
            if (fragment["text"] != original[start:end]
                    or correspondence_spans(fragment, original) != expected_spans
                    or printed_ayah_number(fragment) != expected_number):
                raise ValueError(f"Incorrect Unicode consumption for fragment {fragment['id']}")
            checked[fragment["kind"]] += 1
            for form in NORMAL_FORMS:
                changed = normalize(form, fragment["text"])
                if changed == fragment["text"]:
                    continue
                try:
                    correspondence_spans({**fragment, "text": changed}, original)
                except ValueError:
                    rejected[form] += 1
                else:
                    raise ValueError(f"The contract accepted {form} in fragment {fragment['id']}")
    return {"checked": dict(checked), "changed_normalizations_rejected": dict(rejected)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--audit", type=Path, default=base.NUMBER_PATH / "audit.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cv.setNumThreads(1)
    pages = [base.read_json(args.dataset / base.page_path(n)) for n in base.PAGE_NUMBERS]
    sections = base.fixed_json(args.audit, base.AUDIT_SHA256)["sequence"]["sections"]
    corpus = {row["id"]: row for row in base.fixed_json(args.corpus, base.CORPUS_SHA256)}
    evidence = opening_evidence(pages, sections, base.load_manifest(args.manifest), args.images)
    unicode = unicode_evidence(pages, corpus)
    args.output.write_bytes(base.json_bytes({"openings": evidence, "unicode": unicode}))
    positive = [row for row in evidence if "declared_box" in row]
    print(json.dumps({"corroborated": len(positive),
                      "cross_page": sum(row["page"] != row["header_page"] for row in positive),
                      "min_score": min(row["match_score"] for row in positive),
                      "sura_9_control_score": next(row["match_score"] for row in evidence if row["sura"] == 9),
                      "unicode": unicode}))


if __name__ == "__main__":
    main()
