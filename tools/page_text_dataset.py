"""Build or verify the 604 textual pages from the approved MASTER-606 inputs."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import perf_counter

from jsonschema import Draft202012Validator

from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, load_manifest
from tools.ayah_page_continuation import (
    ATTRIBUTION, AUDIT_SHA256, CORPUS_SHA256, NUMBER_PATH, RECOGNITION_SHA256,
    fixed_json, load_inputs,
)


CONTINUATION_PATH = ROOT / "generated/ayah-page-continuation-01"
BOUNDARY_SHA256 = "440d2610c6218af078abc98232af2d8bce041adb26ee968d7e9143804728e07c"
CATALOG_SHA256 = "78fe4e8d1b2d6e72db1f55a40c948c17c6ac5fa2f23134d74cb4c5c35cefe7df"
SCHEMA_PATH = ROOT / "schemas/et-v4-page-text-v1.schema.json"
SCHEMA_VERSION = "et-v4-page-text/1"
PAGE_NUMBERS = range(1, 605)
APPROVED_CUTS = {536: (85, 86, 135), 2434: (317, 318, 162),
                 2824: (354, 355, 120), 2830: (355, 356, 324)}
METADATA_FILES = {"schema.json", "pagination.json", "pagination-differences.json", "validation.json"}
SOURCE_DIGESTS = {
    "corpus_sha256": CORPUS_SHA256,
    "prepared_manifest_sha256": MANIFEST_SHA256,
    "recognition_sha256": RECOGNITION_SHA256,
    "recognition_audit_sha256": AUDIT_SHA256,
    "boundary_inventory_sha256": BOUNDARY_SHA256,
    "continuations_sha256": CATALOG_SHA256,
}


@dataclass(frozen=True)
class Sources:
    manifest: dict
    recognition: list
    corpus: dict
    cuts: dict
    headers: dict


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def read_json(path):
    return json.loads(path.read_bytes())


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def page_path(number):
    return f"pages/{number:03}.json"


def checked_cuts(inventory, catalog, anchors, corpus):
    boundaries = inventory["boundaries"]
    expected_pairs = [[n, n + 1] for n in range(1, 604)]
    if ([boundary["pages"] for boundary in boundaries] != expected_pairs
            or inventory["boundary_count"] != len(expected_pairs)
            or inventory["interword_separator_policy"] != ATTRIBUTION
            or catalog["interword_separator_policy"] != ATTRIBUTION):
        raise ValueError("The continuation inputs must cover all approved boundaries")
    positive = []
    for boundary in boundaries:
        left, right = boundary["pages"]
        if (boundary["last_numbered_left"] != anchors[left]["last"]
                or boundary["first_numbered_right"] != anchors[right]["first"]):
            raise ValueError(f"Different visual anchors in the approved boundary {left}")
        if boundary["status"] == "continuation":
            positive.append(boundary)
        elif boundary["status"] != "no_continuation":
            raise ValueError(f"Unresolved boundary {left}")
    if positive != catalog["continuations"] or catalog["continuation_count"] != len(positive):
        raise ValueError("The continuation catalog disagrees with the boundary inventory")
    cuts = {}
    for boundary in positive:
        left, right = boundary["pages"]
        verse_id, cut = boundary["verse"]["id"], boundary["cut_unicode"]
        row = corpus[verse_id]
        original = row["aya_text"]
        fragments = boundary["fragments"]
        if (boundary["verse"] != {"id": verse_id, "sura": row["sura_no"], "ayah": row["aya_no"]}
                or anchors[right]["first"]["corpus_id"] != verse_id
                or boundary["text_length"] != len(original)
                or not boundary["recomposes_original"]
                or boundary["original_text_sha256_utf8"] != hashlib.sha256(original.encode()).hexdigest()
                or fragments != [{"page": left, "span_unicode": [0, cut], "text": original[:cut]},
                                 {"page": right, "span_unicode": [cut, len(original)], "text": original[cut:]}]
                or boundary["separator_span_unicode"] != [cut - 2, cut]
                or boundary["separator_codepoints"] != ["U+0020", "U+0020"]
                or not (2 <= cut < len(original)) or original[cut - 2:cut] != "  "
                or original[cut].isspace()):
            raise ValueError(f"Invalid source spans in the approved continuation of {verse_id}")
        cuts[verse_id] = (left, right, cut)
    if cuts != APPROVED_CUTS:
        raise ValueError("The catalog must match the four cuts approved for this mission")
    return cuts


def load_sources(args):
    manifest = load_manifest(args.manifest)
    recognition, anchors, corpus = load_inputs(args.corpus, args.recognition, args.audit)
    inventory = fixed_json(args.boundaries, BOUNDARY_SHA256)
    catalog = fixed_json(args.continuations, CATALOG_SHA256)
    cuts = checked_cuts(inventory, catalog, anchors, corpus)
    audit = fixed_json(args.audit, AUDIT_SHA256)
    headers = defaultdict(list)
    for section in audit["sequence"]["sections"]:
        header = section["header"]
        headers[header["page"]].append({"sura": section["section"],
                                       "band_prepared_y": header["band_prepared_y"]})
    for page in recognition:
        n = page["page"]
        if page["png_sha256"] != manifest[n]["prepared_sha256"]:
            raise ValueError(f"Recognition and prepared image differ at page {n}")
        if [item["band_prepared_y"] for item in headers[n]] != page["header_bands_prepared_y"]:
            raise ValueError(f"Audited and recognized header bands differ at page {n}")
    return Sources(manifest, recognition, corpus, cuts, dict(headers))


def marker_reference(marker):
    return {"id": marker["id"], "box_prepared": marker["box_prepared"], "box_native": marker["box_native"]}


def image_reference(page, entry):
    return {"filename": f"{page:03}.png", "sha256": entry["prepared_sha256"],
            "size_prepared": entry["prepared_size"], "size_native": entry["native_size"],
            "crop_native": entry["crop_box"]}


def encoded_signs(text, start, end):
    units = []
    for i in range(start, end):
        char = text[i]
        if i == len(text) - 1:
            kind = "encoded_verse_end"
        elif char == "\u06de":
            kind = "rub_al_hizb_sign"
        elif char == "\u06e9":
            kind = "sajdah_sign"
        else:
            continue
        units.append({"kind": kind, "span_unicode": [i, i + 1], "codepoint": f"U+{ord(char):04X}"})
    return units


def fragment(row, kind, start, end, marker):
    return {
        "id": row["id"], "sura": row["sura_no"], "ayah": row["aya_no"],
        "kind": kind, "span_unicode": [start, end], "text": row["aya_text"][start:end],
        "numbered_marker": marker_reference(marker) if marker is not None else None,
        "encoded_signs": encoded_signs(row["aya_text"], start, end),
    }


def make_pages(sources):
    corpus = iter(sources.corpus.values())
    ending_here = {left: (verse_id, cut) for verse_id, (left, _, cut) in sources.cuts.items()}
    for recognized in sources.recognition:
        n = recognized["page"]
        fragments, empty = [], []
        for marker in recognized["markers"]:
            if marker["status"] == "empty":
                empty.append(marker_reference(marker))
                continue
            row = next(corpus)
            cut = sources.cuts.get(row["id"])
            start = cut[2] if cut else 0
            fragments.append(fragment(row, "final" if cut else "complete", start, len(row["aya_text"]), marker))
        if n in ending_here:
            verse_id, end = ending_here[n]
            row = sources.corpus[verse_id]
            fragments.append(fragment(row, "initial", 0, end, None))
        entry = sources.manifest[n]
        yield {
            "schema_version": SCHEMA_VERSION, "page": n, "pdf_page": entry["pdf_page"],
            "image": image_reference(n, entry), "fragments": fragments,
            "editorial": {"sura_headers": sources.headers[n], "empty_ornaments": empty},
        }


def expected_locations(sources):
    """Derive intervals by ayah first, independently of page record construction."""
    finish = (
        (page["page"], marker) for page in sources.recognition for marker in page["markers"]
        if marker["status"] == "numbered"
    )
    locations = defaultdict(list)
    for (verse_id, row), (page, marker) in zip(sources.corpus.items(), finish, strict=True):
        if marker["visual_number"] != row["aya_no"]:
            raise ValueError(f"Numbered marker does not correspond to ayah {verse_id}")
        if verse_id in sources.cuts:
            left, right, cut = sources.cuts[verse_id]
            if page != right:
                raise ValueError(f"Verse {verse_id} does not end on its approved page")
            locations[left].append((verse_id, "initial", [0, cut], None))
            locations[right].append((verse_id, "final", [cut, len(row["aya_text"])], marker_reference(marker)))
        else:
            locations[page].append((verse_id, "complete", [0, len(row["aya_text"])], marker_reference(marker)))
    return locations


def original_page_audit(sources, observed):
    # This is the only use of the corpus pagination field.
    differences = []
    pages_affected = set()
    directions = Counter()
    for verse_id, row in sources.corpus.items():
        label = row["page"]
        if not re.fullmatch(r"[1-9][0-9]{0,2}(?:-[1-9][0-9]{0,2})?", label):
            raise ValueError(f"Unrecognized legacy page label for ayah {verse_id}")
        bounds = [int(value) for value in label.split("-")]
        old = list(range(bounds[0], bounds[-1] + 1))
        if not old or old[-1] > 604:
            raise ValueError(f"Legacy page range out of bounds for ayah {verse_id}")
        actual = [p for p, _, _ in observed[verse_id]]
        if old != actual:
            differences.append({"id": verse_id, "sura": row["sura_no"], "ayah": row["aya_no"],
                                "legacy_page_label": label, "master_pages": actual})
            pages_affected.update(old + actual)
            directions.update([str(actual[0] - old[0])])
    return {"format_version": 1, "affected_ayahs": len(differences),
            "affected_pages": sorted(pages_affected), "first_page_offsets": dict(directions),
            "differences": differences}


def verify_pages(root, sources, images, schema, *, validate_page=None):
    validator = Draft202012Validator(schema, format_checker=None)
    expected = expected_locations(sources)
    disk_names = {path.name for path in (root / "pages").iterdir() if path.is_file()}
    if disk_names != {f"{p:03}.json" for p in PAGE_NUMBERS}:
        raise ValueError("Exactly 604 named page JSON files are required")
    page_index, observed = [], defaultdict(list)
    kinds, signs, source_codepoints = Counter(), Counter(), Counter()
    pending_ornaments, headers, utf8_bytes, marker_count = 0, 0, 0, 0
    for n, recognized in enumerate(sources.recognition, 1):
        path = root / page_path(n)
        raw = path.read_bytes()
        page = json.loads(raw)
        validator.validate(page)
        if raw != json_bytes(page):
            raise ValueError(f"{path} differs from the canonical JSON serialization")
        entry = sources.manifest[n]
        if (page["page"] != n or page["pdf_page"] != entry["pdf_page"]
                or page["image"] != image_reference(n, entry)
                or file_hash(images / page["image"]["filename"]) != entry["prepared_sha256"]):
            raise ValueError(f"Invalid page image association at page {n}")
        editorial = page["editorial"]
        expected_empty = [marker_reference(m) for m in recognized["markers"] if m["status"] == "empty"]
        if editorial["empty_ornaments"] != expected_empty or editorial["sura_headers"] != sources.headers[n]:
            raise ValueError(f"Editorial references differ from the approved data on page {n}")
        pending_ornaments += len(expected_empty)
        headers += len(editorial["sura_headers"])
        fragments = page["fragments"]
        if len(fragments) != len(expected[n]):
            raise ValueError(f"Missing or extra fragments in page {n}")
        index_fragments = []
        for item, (verse_id, kind, span, marker) in zip(fragments, expected[n], strict=True):
            row = sources.corpus[verse_id]
            text = row["aya_text"]
            start, end = span
            if (item["id"], item["sura"], item["ayah"], item["kind"], item["span_unicode"],
                    item["text"], item["numbered_marker"], item["encoded_signs"]) != (
                    verse_id, row["sura_no"], row["aya_no"], kind, span, text[start:end], marker,
                    encoded_signs(text, start, end)):
                raise ValueError(f"Unexpected fragment or references on page {n}, ayah {verse_id}")
            observed[verse_id].append((n, span, item["text"]))
            kinds[kind] += 1
            signs.update(sign["kind"] for sign in item["encoded_signs"])
            source_codepoints.update(item["text"])
            utf8_bytes += len(item["text"].encode("utf-8"))
            marker_count += marker is not None
            index_fragments.append({
                "id": verse_id, "span_unicode": span, "kind": kind,
                "numbered_marker_id": marker["id"] if marker else None,
            })
        if validate_page is not None:
            validate_page(page, entry)
        page_index.append({"page": n, "pdf_page": page["pdf_page"], "file": page_path(n),
                           "image_sha256": entry["prepared_sha256"], "fragments": index_fragments})

    original_codepoints = Counter()
    if list(observed) != list(sources.corpus):
        raise ValueError("Ayahs changed order or coverage in the dataset")
    for verse_id, row in sources.corpus.items():
        text = row["aya_text"]
        position = 0
        for _, (start, end), item_text in observed[verse_id]:
            if start != position or end - start != len(item_text):
                raise ValueError(f"Gap or overlap in ayah {verse_id}")
            position = end
        if position != len(text) or "".join(part[2] for part in observed[verse_id]).encode() != text.encode():
            raise ValueError(f"Ayah {verse_id} does not recompose byte for byte")
        original_codepoints.update(text)
    if source_codepoints != original_codepoints:
        raise ValueError("The Unicode character census has changed")
    counts = (len(sources.corpus), marker_count, sum(kinds.values()), pending_ornaments, headers)
    if counts != (6214, 6214, 6218, 12, 114):
        raise ValueError(f"Unexpected dataset totals: {counts}")
    if kinds != {"complete": 6210, "initial": 4, "final": 4} or signs["encoded_verse_end"] != marker_count:
        raise ValueError("Unexpected fragment or encoded marker totals")
    pagination = {"format_version": 1, "schema_version": SCHEMA_VERSION,
                  "page_count": len(page_index), "pages": page_index}
    differences = original_page_audit(sources, observed)
    validation = {
        "format_version": 1, "status": "verified",
        "page_files": len(page_index), "image_sha256_verified": len(page_index),
        "original_ayahs": len(sources.corpus), "ayahs_recomposed_utf8_exactly": len(observed),
        "fragment_records": sum(kinds.values()), "fragment_kinds": dict(kinds),
        "numbered_markers": marker_count, "empty_ornaments": pending_ornaments, "sura_headers": headers,
        "page_boundaries_checked_against_approved_inventory": len(page_index) - 1,
        "approved_continuations": len(sources.cuts), "encoded_sign_counts": dict(signs),
        "original_codepoints_preserved": sum(source_codepoints.values()), "utf8_bytes_preserved": utf8_bytes,
        "codepoint_census": {f"U+{ord(char):04X}": count for char, count in sorted(source_codepoints.items())},
        "legacy_different_ayahs": differences["affected_ayahs"],
        "legacy_affected_pages": len(differences["affected_pages"]),
    }
    return {"schema.json": schema, "pagination.json": pagination,
            "pagination-differences.json": differences, "validation.json": validation}


def integrity_manifest(root, metadata):
    paths = sorted(METADATA_FILES | {page_path(n) for n in PAGE_NUMBERS})
    files = []
    for name in paths:
        reading = root / name
        files.append({"file": name, "bytes": reading.stat().st_size, "sha256": file_hash(reading)})
    return {
        "format_version": 1, "mission": "ET-V4 — PAGE-TEXT-DATASET-01",
        "schema_version": SCHEMA_VERSION, "source_digests": SOURCE_DIGESTS,
        "unicode_convention": "zero-based code-point offsets in source aya_text, half-open spans",
        "separator_policy": ATTRIBUTION, "page_count": metadata["validation.json"]["page_files"],
        "files": files,
    }


def verify(root, sources, images, schema):
    metadata = verify_pages(root, sources, images, schema)
    for name, value in metadata.items():
        if (root / name).read_bytes() != json_bytes(value):
            raise ValueError(f"{name} disagrees with the verified page files")
    manifest = integrity_manifest(root, metadata)
    if (root / "manifest.json").read_bytes() != json_bytes(manifest):
        raise ValueError("The integrity manifest disagrees with the files or sources")
    expected = {item["file"] for item in manifest["files"]} | {"manifest.json"}
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if expected != actual:
        raise ValueError("Unexpected or missing dataset files")
    return metadata["validation.json"]


def generate(root, sources, images, schema):
    root.parent.mkdir(parents=True, exist_ok=True)
    if root.exists():
        raise ValueError(f"Output already exists: {root}. Use verify or a fresh destination.")
    with TemporaryDirectory(prefix=".page-text-", dir=root.parent) as temp:
        stage = Path(temp) / "dataset"
        (stage / "pages").mkdir(parents=True)
        for page in make_pages(sources):
            (stage / page_path(page["page"])).write_bytes(json_bytes(page))
        metadata = verify_pages(stage, sources, images, schema)
        for name, value in metadata.items():
            (stage / name).write_bytes(json_bytes(value))
        (stage / "manifest.json").write_bytes(json_bytes(integrity_manifest(stage, metadata)))
        stage.rename(root)
    return metadata["validation.json"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("generate", "verify"))
    parser.add_argument("--dataset", type=Path, default=ROOT / "generated/page-text-dataset-01/dataset")
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--recognition", type=Path, default=NUMBER_PATH / "recognition.json")
    parser.add_argument("--audit", type=Path, default=NUMBER_PATH / "audit.json")
    parser.add_argument("--boundaries", type=Path, default=CONTINUATION_PATH / "boundary-inventory.json")
    parser.add_argument("--continuations", type=Path, default=CONTINUATION_PATH / "continuations.json")
    args = parser.parse_args()
    start = perf_counter()
    sources = load_sources(args)
    schema = read_json(SCHEMA_PATH)
    Draft202012Validator.check_schema(schema)
    operation = generate if args.command == "generate" else verify
    validation = operation(args.dataset, sources, args.images, schema)
    print(f"{validation['page_files']} pages, {validation['fragment_records']} fragments, "
          f"{validation['ayahs_recomposed_utf8_exactly']} exact ayahs in {perf_counter() - start:.3f} seconds")


if __name__ == "__main__":
    main()
