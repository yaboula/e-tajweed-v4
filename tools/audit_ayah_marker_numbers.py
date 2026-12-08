"""Compare visual readings with section headers and the ordered Warsh corpus."""

import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path

from tools.ayah_marker_numbers import (
    CALIBRATION, DETECTIONS_PATH, DETECTIONS_SHA256, DigitTemplates, crop, load_detections, recognize,
)
from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, center, load_manifest, nearby, read_gray, write_json


CORPUS_SHA256 = "44478993e0ff818b009a07602bd9902560abf1bf92a58b3cc5c5713822370796"
GEO_FIELDS = ("box_prepared", "box_native", "center_prepared", "center_native")


def load_corpus(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_SHA256:
        raise ValueError(f"{path} does not match the project corpus")
    sections = defaultdict(list)
    for row in json.loads(raw):
        sections[row["sura_no"]].append(row["aya_no"])
    return dict(sections)


def verified_recognition(data, detections):
    if (data["detections_sha256"] != DETECTIONS_SHA256
            or data["prepared_manifest_sha256"] != MANIFEST_SHA256):
        raise ValueError("Visual results do not identify the accepted input revisions")
    pages = [page["page"] for page in data["pages"]]
    if pages != sorted(set(pages)) or len(pages) != data["page_count"]:
        raise ValueError("Invalid visual page list")
    count = 0
    for page in data["pages"]:
        number = page["page"]
        expected = detections[number]
        original = {m["id"]: m for m in expected["markers"]}
        found = [m["id"] for m in page["markers"]]
        if (len(found) != len(original) or set(found) != original.keys()
                or page["png_sha256"] != expected["png_sha256"]):
            raise ValueError(f"Marker identities or image hash changed on page {number}")
        for i, marker in enumerate(page["markers"], 1):
            base = original[marker["id"]]
            if (marker["page"] != number or marker["pdf_page"] != expected["pdf_page"]
                    or marker["reading_index_in_page"] != i
                    or any(marker[key] != base[key] for key in GEO_FIELDS)
                    or marker["detection_flags"] != base["flags"]):
                raise ValueError(f"Invalid order metadata or geometry for {marker['id']}")
            status, value = marker["status"], marker["visual_number"]
            if ((status == "numbered" and (type(value) is not int or not 1 <= value <= 999))
                    or (status in {"empty", "unrecognized", "detection_anomaly"} and value is not None)
                    or status not in {"numbered", "empty", "unrecognized", "detection_anomaly"}):
                raise ValueError(f"Invalid visual result for {marker['id']}")
        count += len(found)
    if count != data["marker_count"]:
        raise ValueError("Visual marker total disagrees with marker list")


def section_headers(pages):
    return [{"page": page["page"], "band_prepared_y": band}
            for page in pages for band in page["header_bands_prepared_y"]]


def group_visual_sections(pages):
    sections = defaultdict(list)
    overlaps = []
    section = 0
    for page in pages:
        bands = iter(page["header_bands_prepared_y"])
        band = next(bands, None)
        for marker in page["markers"]:
            y = marker["center_prepared"][1]
            while band is not None and y >= band[1]:
                section += 1
                band = next(bands, None)
            if band is not None and band[0] <= y < band[1]:
                overlaps.append(marker["id"])
            sections[section].append(marker)
        # A banner close to the bottom may introduce a section on the following page.
        if band is not None:
            section += 1 + sum(1 for _ in bands)
    return dict(sections), overlaps


def audit_section(number, markers, expected):
    checks, issues = {}, []
    printed = [m for m in markers if m["status"] != "empty"]
    values = [m["visual_number"] for m in printed]
    repetitions = Counter(value for value in values if value is not None)
    for kind, a, b, c, d in SequenceMatcher(None, values, expected, autojunk=False).get_opcodes():
        if kind == "equal" or (kind == "replace" and b - a == d - c):
            for marker, wanted in zip(printed[a:b], expected[c:d]):
                current = marker["visual_number"]
                label = "match" if current == wanted else "unrecognized" if current is None else "mismatch"
                checks[marker["id"]] = {"section": number, "expected_number": wanted, "check": label}
                if label != "match":
                    issues.append({"section": number, "kind": label, "id": marker["id"],
                                   "visual_number": current, "expected_number": wanted})
        else:
            if c != d:
                issues.append({"section": number, "kind": "missing_expected",
                               "expected_numbers": expected[c:d],
                               "after_id": printed[a - 1]["id"] if a else None,
                               "before_id": printed[b]["id"] if b < len(printed) else None})
            for marker in printed[a:b]:
                current = marker["visual_number"]
                checks[marker["id"]] = {"section": number, "expected_number": None,
                                        "check": "unexpected_marker"}
                issues.append({"section": number, "kind": "unexpected_marker", "id": marker["id"],
                               "visual_number": current})
    for marker in printed:
        value = marker["visual_number"]
        if value is not None and repetitions[value] > 1:
            issues.append({"section": number, "kind": "duplicate_number",
                           "id": marker["id"], "visual_number": value})
    previous = None
    following = iter(printed)
    next_printed = next(following, None)
    for marker in markers:
        if marker["status"] == "empty":
            before = previous["visual_number"] if previous else None
            after = next_printed["visual_number"] if next_printed else None
            checks[marker["id"]] = {
                "section": number, "expected_number": None, "check": "empty_ornament",
                "previous_printed_id": previous["id"] if previous else None,
                "previous_visual_number": before,
                "next_printed_id": next_printed["id"] if next_printed else None,
                "next_visual_number": after,
                "between_consecutive_numbers": before is not None and after == before + 1,
            }
        else:
            previous = next_printed
            next_printed = next(following, None)
    return checks, issues


def audit_sequence(data, corpus):
    pages = data["pages"]
    headers = section_headers(pages)
    sections, overlaps = group_visual_sections(pages)
    if [p["page"] for p in pages] != list(range(1, 605)):
        local_checks, local_issues = {}, []
        for page in pages:
            local_sections, local_overlaps = group_visual_sections([page])
            if local_overlaps:
                local_issues.append({"kind": "header_overlap", "ids": local_overlaps})
            for section, markers in local_sections.items():
                previous = None
                for marker in markers:
                    value = marker["visual_number"]
                    wanted = previous + 1 if previous is not None else 1 if section else None
                    if marker["status"] == "empty":
                        wanted = None
                        status = "empty_ornament"
                    elif value is None:
                        status = "unrecognized"
                        previous = None
                    else:
                        status = "local_anchor" if wanted is None else "match" if value == wanted else "local_jump"
                        previous = value
                    check = {"section": None, "local_expected_number": wanted, "check": status}
                    local_checks[marker["id"]] = check
                    if status in {"local_jump", "unrecognized"}:
                        local_issues.append({"kind": status, "id": marker["id"], "visual_number": value,
                                             "local_expected_number": wanted})
        return {
            "status": "incomplete_page_scope", "headers": headers,
            "checks": local_checks, "issues": local_issues,
        }
    if len(headers) != len(corpus) or sections.keys() != corpus.keys() or overlaps:
        return {
            "status": "uncertain_section_boundaries", "headers": headers, "checks": {},
            "issues": [{"kind": "header_count_or_geometry", "header_count": len(headers),
                        "expected_sections": len(corpus), "markers_overlapping_headers": overlaps}],
        }
    checks, issues, transitions = {}, [], []
    for section, expected in corpus.items():
        markers = sections[section]
        local_checks, local_issues = audit_section(section, markers, expected)
        checks.update(local_checks)
        issues.extend(local_issues)
        numbered = [m for m in markers if m["status"] == "numbered"]
        transitions.append({
            "section": section, "header": headers[section - 1],
            "first_marker": numbered[0]["id"] if numbered else None,
            "last_marker": numbered[-1]["id"] if numbered else None,
            "visual_count": len(numbered), "expected_count": len(expected),
            "verified": not local_issues,
        })
    return {"status": "match" if not issues else "discrepancies", "sections": transitions,
            "checks": checks, "issues": issues}


def alternative_locations(comparison, detections, templates, images, manifest):
    items = []
    for page in comparison["pages"]:
        number = page["page"]
        accepted = [m["box_prepared"] for m in detections[number]["markers"]]
        candidates = defaultdict(list)
        proposal_sets = {
            "template": page["baseline_template_boxes"],
            "contour": page["contour_boxes"],
            "rejected": [item["box_prepared"] for item in page["rejected_candidates"]],
        }
        for source, proposals in proposal_sets.items():
            for box in proposals:
                if any(nearby(box, prior) for prior in accepted):
                    continue
                key = next((b for b in candidates if nearby(box, b)), tuple(box))
                candidates[key].append(source)
        if not candidates:
            continue
        gray = read_gray(images, manifest[number])
        for box, sources in candidates.items():
            reading = recognize(crop(gray, box), templates, ornament_supported=False)
            items.append({
                "page": number, "box_prepared": box, "center_prepared": center(box),
                "sources": sources, "reading": reading,
                "assessment": "possible_missed_numbered_marker" if reading["status"] == "numbered"
                else "no_reliable_visual_number",
            })
    return items


def score_reference(reference, markers):
    if not reference.keys() <= markers.keys():
        raise ValueError("Visual reference IDs must be present in the recognition results")
    stats = {}
    for method in ("selected", "projection", "components"):
        errors, correct, numeric_correct, numeric_labeled = [], 0, 0, 0
        for key, expected in reference.items():
            marker = markers[key]
            if method == "selected":
                actual = marker["visual_number"]
                matched = actual == expected and marker["status"] in {"empty", "numbered"}
            else:
                evidence = marker["evidence"].get(method)
                if method == "projection" and evidence:
                    evidence = evidence[0]
                actual = evidence["number"] if evidence else None
                matched = actual == expected and (expected is not None or marker["status"] == "empty")
            correct += matched
            numeric_labeled += expected is not None
            numeric_correct += matched and expected is not None
            if not matched:
                errors.append({"id": key, "expected": expected, "visual": actual})
        stats[method] = {"total": len(reference), "correct": correct,
                         "numeric_labeled": numeric_labeled, "numeric_correct": numeric_correct,
                         "errors": errors}
    return stats


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recognition", type=Path, required=True)
    parser.add_argument("--detections", type=Path, default=DETECTIONS_PATH)
    parser.add_argument("--comparison", type=Path)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    visual = read_json(args.recognition)
    manifest = load_manifest(args.manifest)
    detections = load_detections(args.detections, manifest)
    verified_recognition(visual, detections)
    sequence = audit_sequence(visual, load_corpus(args.corpus))
    markers = {m["id"]: m for p in visual["pages"] for m in p["markers"]}
    alternatives = []
    if args.comparison:
        templates = DigitTemplates.from_pages(read_json(CALIBRATION), args.images, detections, manifest)
        comparison = read_json(args.comparison)
        scope = {page["page"] for page in visual["pages"]}
        alternatives = alternative_locations(
            {"pages": [page for page in comparison["pages"] if page["page"] in scope]},
            detections, templates, args.images, manifest,
        )
    expected_by_context = {
        marker_id: check["expected_number"]
        for marker_id, check in sequence["checks"].items()
        if check.get("expected_number") is not None
    }
    write_json(args.output, {
        "format_version": 1, "corpus_sha256": CORPUS_SHA256,
        "visual_results_sha256": hashlib.sha256(args.recognition.read_bytes()).hexdigest(),
        "visual_status_counts": dict(Counter(m["status"] for m in markers.values())),
        "visual_certainty_counts": dict(Counter(m["certainty"] for m in markers.values())),
        "geometric_ids_out_of_reading_order": sum(
            int(m["id"].rsplit("-", 1)[1]) != m["reading_index_in_page"] for m in markers.values()
        ),
        "sequence": sequence, "alternative_locations": alternatives,
        "method_context_scores": score_reference(expected_by_context, markers) if expected_by_context else {},
        "visual_reference_scores": {
            path.stem: score_reference(read_json(path), markers) for path in args.reference
        },
    })
    print(f"{len(markers)} visual records, context {sequence['status']}, {len(sequence['issues'])} sequence issues")


if __name__ == "__main__":
    main()
