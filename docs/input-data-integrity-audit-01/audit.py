"""Audit the published pages against the masters without importing production code."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import unicodedata as ud
from zipfile import ZipFile

import pymupdf
from PIL import Image, ImageChops
from jsonschema import Draft202012Validator

PAGE_COUNT = 604
PREPARED = "prepare-images-01/result"
DETECTION = "ayah-marker-detection-01"
NUMBER = "ayah-marker-number-recognition-01"
BOUNDARY = "ayah-page-continuation-01"
DATASET = "page-text-dataset-01/dataset"
SIGNED = {"\u06de": "rub_al_hizb_sign", "\u06e9": "sajdah_sign"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def unique_object(items):
    result = {}
    for key, value in items:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError(f"Non-JSON constant: {token}")


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"),
                      object_pairs_hook=unique_object, parse_constant=reject_constant)


def read(path):
    return decode(path.read_bytes())


def check_box(ref, prefix, entry):
    x, y, right, bottom = ref["box_prepared"]
    w, h = entry["prepared_size"]
    ox, oy, _, _ = entry["crop_box"]
    require(0 <= x < right <= w and 0 <= y < bottom <= h, f"{prefix}: invalid prepared box")
    require(ref["box_native"] == [x + ox, y + oy, right + ox, bottom + oy],
            f"{prefix}: translation differs")


def fragment_check(fragment, source, page, seen):
    verse_id = fragment["id"]
    text = source["aya_text"]
    start, end = fragment["span_unicode"]
    require(0 <= start < end <= len(text), f"{verse_id}: interval")
    require(fragment["text"].encode() == text[start:end].encode(), f"{verse_id}: source bytes")
    require((fragment["sura"], fragment["ayah"]) == (source["sura_no"], source["aya_no"]),
            f"{verse_id}: identity")
    expected = []
    for i, char in enumerate(text[start:end], start):
        role = "encoded_verse_end" if i == len(text) - 1 else SIGNED.get(char)
        if role:
            expected.append({"kind": role, "span_unicode": [i, i + 1], "codepoint": f"U+{ord(char):04X}"})
    require(fragment["encoded_signs"] == expected, f"{verse_id}: sign offsets")
    seen[verse_id].append((page, start, end, fragment["kind"], fragment["text"]))


def check_master_pixels(pdf, images, entries):
    def compare(item):
        entry, jpeg = item
        n = entry["image"]
        png = images / f"{n:03}.png"
        require(len(jpeg) == entry["native_bytes"] and sha256(jpeg).hexdigest() == entry["native_sha256"],
                f"{n}: DCT stream")
        require(png.stat().st_size == entry["prepared_bytes"] and
                digest(png) == entry["prepared_sha256"], f"{n}: PNG bytes")
        with png.open("rb") as stream:
            header = stream.read(33)
        require(header[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" and
                struct.unpack(">IIBB", header[16:26]) == (*entry["prepared_size"], 8, 2),
                f"{n}: PNG IHDR")
        with Image.open(BytesIO(jpeg)) as original, Image.open(png) as aligned:
            require(original.mode == aligned.mode == "RGB" and "transparency" not in aligned.info,
                    f"{n}: mode and transparency")
            require(list(original.size) == entry["native_size"], f"{n}: original dimensions")
            cropped = original.crop(entry["crop_box"])
            require(cropped.size == aligned.size and ImageChops.difference(cropped, aligned).getbbox() is None,
                    f"{n}: different RGB pixels")
            require(sha256(aligned.tobytes()).hexdigest() == entry["retained_rgb_sha256"], f"{n}: RGB digest")
            return cropped.width * cropped.height

    def raw_streams(doc):
        xrefs = set()
        for n, entry in enumerate(entries, 1):
            page = doc[n + 1]
            placements = page.get_image_info(xrefs=True)
            require(len(placements) == 1 and not page.get_text().strip() and not page.get_drawings()
                    and page.first_annot is None and page.rotation == 0, f"{n}: PDF overlays or placement")
            info = placements[0]
            xref = info["xref"]
            require(xref == entry["pdf_image_xref"] and xref not in xrefs and
                    doc.xref_get_key(xref, "Filter")[1] == "/DCTDecode" and
                    doc.xref_get_key(xref, "SMask")[0] == "null" and
                    doc.xref_get_key(xref, "Mask")[0] == "null", f"{n}: PDF source stream")
            a, b, c, d, _, _ = info["transform"]
            require(a > 0 and d > 0 and abs(b) < 0.001 and abs(c) < 0.001, f"{n}: unexpected affine transform")
            xrefs.add(xref)
            yield entry, doc.xref_stream_raw(xref)

    total = 0
    with pymupdf.open(pdf) as doc, ThreadPoolExecutor(max_workers=4) as pool:
        require(len(doc) == PAGE_COUNT + 2, "Unexpected number of physical PDF pages")
        source = raw_streams(doc)
        for start in range(0, PAGE_COUNT, 16):
            batch = [next(source) for _ in range(min(16, PAGE_COUNT - start))]
            total += sum(pool.map(compare, batch))
    return total


def audit(source_root, dataset, text_zip):
    generated = source_root / "generated"
    corpus_path = source_root / "warshData_v2-1.json"
    pdf = source_root / "tajwid-warsh.pdf"
    masters = read(Path("sources/manifest.json"))["inputs"]
    for entry in masters[:2]:
        path = source_root / entry["path"]
        require(path.stat().st_size == entry["bytes"] and digest(path) == entry["sha256"],
                f"Wrong master {path.name}")
    corpus = read(corpus_path)
    by_id = {r["id"]: r for r in corpus}
    require(list(by_id) == list(range(1, 6215)) and len(corpus) == 6214, "Corpus ID coverage and order")
    require(len({(r["sura_no"], r["aya_no"]) for r in corpus}) == len(corpus), "Duplicate sura/ayah")
    entries = read(generated / PREPARED / "manifest.json")["pages"]
    detections = read(generated / DETECTION / "detections.json")["pages"]
    readings = read(generated / NUMBER / "recognition.json")["pages"]
    boundaries = read(generated / BOUNDARY / "boundary-inventory.json")["boundaries"]
    catalog = read(generated / BOUNDARY / "continuations.json")["continuations"]
    manifest = read(dataset / "manifest.json")
    index = read(dataset / "pagination.json")["pages"]
    schema = read(Path("schemas/et-v4-page-text-v1.schema.json"))
    require(schema == read(dataset / "schema.json"), "Schema differs from Git baseline")
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    expected_names = {"manifest.json", "schema.json", "pagination.json", "pagination-differences.json",
                      "validation.json"} | {f"pages/{n:03}.json" for n in range(1, PAGE_COUNT + 1)}
    require({p.relative_to(dataset).as_posix() for p in dataset.rglob("*") if p.is_file()} == expected_names,
            "Dataset file set")
    with ZipFile(text_zip) as archive:
        require(len(archive.namelist()) == len(expected_names) and set(archive.namelist()) == expected_names,
                "Dataset ZIP members")
        for name in sorted(expected_names):
            require(archive.read(name) == (dataset / name).read_bytes(), f"Remote ZIP contents differ: {name}")
    members = {member["file"]: member for member in manifest["files"]}
    require(len(members) == len(manifest["files"]) and set(members) == expected_names - {"manifest.json"},
            "Dataset manifest membership")
    for name, member in members.items():
        path = dataset / name
        require(path.stat().st_size == member["bytes"] and digest(path) == member["sha256"],
                f"Manifest mismatch: {name}")
    seen, uses, numbers, counts = defaultdict(list), set(), [], Counter()
    anchors = {}
    headers = 0
    changed = []
    for n, (entry, found, readout, indexed) in enumerate(zip(entries, detections, readings, index, strict=True), 1):
        name = f"pages/{n:03}.json"
        page = read(dataset / name)
        validator.validate(page)
        require([entry["image"], found["page"], readout["page"], page["page"], indexed["page"]] == [n] * 5 and
                [entry["pdf_page"], found["pdf_page"], page["pdf_page"], indexed["pdf_page"]] == [n + 2] * 4,
                f"{n}: page identity")
        x0, y0, x1, y1 = entry["crop_box"]
        w, h = entry["native_size"]
        require(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h and [x1 - x0, y1 - y0] == entry["prepared_size"],
                f"{n}: crop bounds")
        image = page["image"]
        require(image == {"filename": f"{n:03}.png", "sha256": entry["prepared_sha256"],
                         "size_prepared": entry["prepared_size"], "size_native": entry["native_size"],
                         "crop_native": entry["crop_box"]} and image["sha256"] == found["png_sha256"] ==
                readout["png_sha256"] == indexed["image_sha256"] and indexed["file"] == name, f"{n}: image binding")
        markers = {m["id"]: m for m in found["markers"]}
        recognized = {m["id"]: m for m in readout["markers"]}
        require(len(markers) == len(found["markers"]) == len(recognized) == len(readout["markers"]) and
                markers.keys() == recognized.keys(), f"{n}: marker identity")
        for key, ref in recognized.items():
            check_box(ref, key, entry)
            for box in ("box_prepared", "box_native", "center_prepared", "center_native"):
                require(ref[box] == markers[key][box], f"{key}: changed detection geometry")
            require(ref["center_prepared"] == [(ref["box_prepared"][i] + ref["box_prepared"][i + 2]) / 2
                                                for i in (0, 1)], f"{key}: prepared center")
            require(ref["center_native"] == [ref["center_prepared"][0] + x0, ref["center_prepared"][1] + y0],
                    f"{key}: native center")
        page_marker_order, page_ayah_ends, reconstructed_index = [], [], []
        for f in page["fragments"]:
            fragment_check(f, by_id[f["id"]], n, seen)
            counts[f["kind"]] += 1
            counts.update(sign["kind"] for sign in f["encoded_signs"])
            ref = f["numbered_marker"]
            reconstructed_index.append({"id": f["id"], "span_unicode": f["span_unicode"], "kind": f["kind"],
                                        "numbered_marker_id": ref["id"] if ref else None})
            if ref:
                marker = recognized[ref["id"]]
                require(marker["status"] == "numbered" and marker["visual_number"] == f["ayah"],
                        f"{ref['id']}: reading differs")
                page_marker_order.append(ref["id"])
                page_ayah_ends.append((f["id"], ref["id"], ref["box_prepared"], marker["center_prepared"]))
                numbers.append(f["id"])
            else:
                require(f["kind"] == "initial", f"{n}: marker missing")
        require(reconstructed_index == indexed["fragments"] and page_marker_order ==
                [m["id"] for m in readout["markers"] if m["status"] == "numbered"], f"{n}: sequence or index")
        anchors[n] = (page_ayah_ends[0], page_ayah_ends[-1])
        editorial = page["editorial"]
        header_bands = [band["band_prepared_y"] for band in editorial["sura_headers"]]
        require(header_bands == readout["header_bands_prepared_y"], f"{n}: header bands")
        for band in editorial["sura_headers"]:
            headers += 1
            a, b = band["band_prepared_y"]
            require(band["sura"] == headers and 0 <= a < b <= image["size_prepared"][1], f"{n}: header position")
        empty = editorial["empty_ornaments"]
        require({m["id"] for m in empty} == {m["id"] for m in recognized.values() if m["status"] == "empty"},
                f"{n}: empty ornament coverage")
        refs = [f["numbered_marker"] for f in page["fragments"] if f["numbered_marker"]] + empty
        for ref in refs:
            key = ref["id"]
            require(key not in uses and
                    all(ref[field] == recognized[key][field] for field in ("box_prepared", "box_native")),
                    f"{key}: duplicate or changed reference")
            uses.add(key)
        require(len(refs) == len(markers), f"{n}: missing marker references")
    require(len(entries) == PAGE_COUNT and numbers == list(by_id), "Global ending order or coverage")
    continuations = {}
    for verse_id, row in by_id.items():
        items = seen[verse_id]
        require(items[0][1] == 0 and items[-1][2] == len(row["aya_text"]) and
                "".join(item[4] for item in items).encode() == row["aya_text"].encode(), f"{verse_id}: recomposition")
        pages = [item[0] for item in items]
        if len(items) == 2:
            left, right = items
            require(left[2] == right[1] and right[0] == left[0] + 1 and
                    [left[3], right[3]] == ["initial", "final"] and left[4].endswith("  ") and
                    not ud.category(right[4][0]).startswith("M") and not right[4][0].isspace(),
                    f"{verse_id}: invalid boundary")
            continuations[verse_id] = [*pages, left[2]]
        else:
            require(len(items) == 1 and items[0][3] == "complete", f"{verse_id}: fragments")
        old = [int(x) for x in row["page"].split("-")]
        if pages != list(range(old[0], old[-1] + 1)):
            changed.append({"id": verse_id, "sura": row["sura_no"], "ayah": row["aya_no"],
                            "legacy_page_label": row["page"], "master_pages": pages})
    require(changed == read(dataset / "pagination-differences.json")["differences"], "Legacy pagination delta")
    positives = []
    require(len(boundaries) == PAGE_COUNT - 1, "Boundary coverage")
    for n, border in enumerate(boundaries, 1):
        require(border["pages"] == [n, n + 1], f"{n}: boundary pages")
        for side, expected in (("last_numbered_left", anchors[n][1]), ("first_numbered_right", anchors[n + 1][0])):
            marker = border[side]
            require((marker["corpus_id"], marker["marker_id"], marker["box_prepared"], marker["center_prepared"]) == expected, f"{n}: boundary {side}")
        if border["status"] == "continuation":
            positives.append(border)
        else:
            require(border["status"] == "no_continuation", f"{n}: unresolved boundary")
    require(positives == catalog and continuations ==
            {b["verse"]["id"]: b["pages"] + [b["cut_unicode"]] for b in catalog}, "Continuation catalog")
    texts = [row["aya_text"] for row in corpus]
    require(all(ord(row["aya_text"][-1]) == 0xFBFF + row["aya_no"] for row in corpus), "Legacy terminal formula")
    census = Counter("".join(texts))
    validation = read(dataset / "validation.json")
    require(validation["codepoint_census"] == {f"U+{ord(c):04X}": n for c, n in census.items()},
            "Unicode census differs")
    pixels = check_master_pixels(pdf, generated / PREPARED / "prepared", entries)
    return {
        "pages": len(entries), "compared_rgb_pixels": pixels, "rgb_different_pixels": 0,
        "zip_entries_compared": len(expected_names), "ayas_recomposed": len(corpus),
        "codepoints": sum(census.values()), "utf8_bytes": sum(len(t.encode()) for t in texts),
        "fragment_and_sign_counts": dict(counts), "geometry_references": len(uses), "headers": headers,
        "legacy_different_ayas": len(changed), "boundaries": len(boundaries), "cuts": continuations,
        "unicode": {
            "database_version": ud.unidata_version, "distinct_codepoints": len(census),
            "nfc_changed_ayas": sum(ud.normalize("NFC", t) != t for t in texts),
            "nfc_length_changed_ayas": sum(len(ud.normalize("NFC", t)) != len(t) for t in texts),
            "nfkc_changed_ayas": sum(ud.normalize("NFKC", t) != t for t in texts),
            "nfkc_length_changed_ayas": sum(len(ud.normalize("NFKC", t)) != len(t) for t in texts),
            "terminal_distinct": len({t[-1] for t in texts}),
            "terminals_emitted_inside_body": sum(0xFC00 <= ord(c) <= 0xFD1C for t in texts for c in t[:-1]),
            "terminal_example": ud.name(texts[0][-1]),
            "terminal_example_nfkc": [f"U+{ord(c):04X}" for c in ud.normalize("NFKC", texts[0][-1])],
            "nonbreaking_spaces": census["\u00a0"], "right_to_left_marks": census["\u200f"],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--text-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.source, args.source / "generated" / DATASET, args.text_zip)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
