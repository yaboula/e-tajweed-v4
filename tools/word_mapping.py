"""Prepare official E4 blocks and validate word locations supplied by a visual agent."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
from statistics import median
from unicodedata import category

from PIL import Image

from tools.ayah_markers import PREPARED, ROOT, load_manifest
from tools.ayah_page_continuation import CORPUS_SHA256, fixed_json
from tools.line_blocks_e4 import crop, find_block, load_approved, native_box
from tools.page_text_contract import correspondence_spans
from tools.page_text_dataset import json_bytes, page_path, read_json
from tools.page_text_dataset_v2 import DEFAULT_DATASET, SCHEMA_VERSION


TEXT_RELEASE = ROOT / "sources/page-text-release.json"
SCHEMA = "et-v4-word-mapping/1"
TOKEN = re.compile(r"\S+")


def fragment_words(fragment, original):
    """List reference intervals only; where they appear in the image is unknown."""
    words = []
    eligible = correspondence_spans(fragment, original)
    excluded = sorted(sign["span_unicode"] for sign in fragment["encoded_signs"]
                      if sign["kind"] != "encoded_verse_end")
    for start, end in eligible:
        cursor = start
        for left, right in [*excluded, [end, end]]:
            if not cursor <= left <= right <= end:
                raise ValueError(f"Invalid encoded sign in fragment {fragment['id']}")
            for match in TOKEN.finditer(original, cursor, left):
                text = match[0]
                if all(category(char) == "Cf" for char in text):
                    continue
                x, y = match.span()
                words.append({"id": f"{fragment['id']}:{x}-{y}", "ayah_id": fragment["id"],
                              "sura": fragment["sura"], "ayah": fragment["ayah"],
                              "span_unicode": [x, y], "text": text})
            cursor = right
    return words


def prepare_context(identifier, inventory, dataset, corpus, manifest):
    pages, inventory_hash = load_approved(inventory)
    page, block = find_block(pages, identifier, manifest)
    number = page["page"]
    active = read_json(TEXT_RELEASE)["active"]
    text_manifest = fixed_json(dataset / "manifest.json", active["manifest_sha256"])
    if active["schema_version"] != SCHEMA_VERSION or text_manifest["schema_version"] != SCHEMA_VERSION:
        raise ValueError("The page-text release does not match the v2 consumption contract")
    file = page_path(number)
    digest = next(item["sha256"] for item in text_manifest["files"] if item["file"] == file)
    text_page = fixed_json(dataset / file, digest)
    entry = manifest[number]
    image = text_page["image"]
    if (text_page["schema_version"], text_page["page"], text_page["pdf_page"], image["sha256"],
            image["size_prepared"], image["crop_native"]) != (SCHEMA_VERSION, number, entry["pdf_page"],
            entry["prepared_sha256"], entry["prepared_size"], entry["crop_box"]):
        raise ValueError(f"Page {number}: the text release and the prepared PNG disagree")
    originals = {row["id"]: row for row in fixed_json(corpus, CORPUS_SHA256)}
    words = []
    for fragment in text_page["fragments"]:
        original = originals[fragment["id"]]
        if (fragment["sura"], fragment["ayah"]) != (original["sura_no"], original["aya_no"]):
            raise ValueError(f"Original ayah metadata mismatch: {fragment['id']}")
        words.extend(fragment_words(fragment, original["aya_text"]))
    uid = {"block_id": identifier, "page": number, "inventory_sha256": inventory_hash,
           "page_text_manifest_sha256": active["manifest_sha256"], "page_text_sha256": digest,
           "prepared_png_sha256": entry["prepared_sha256"], "original_corpus_sha256": CORPUS_SHA256}
    context = {"source": uid, "block": block, "image": image, "fragments": text_page["fragments"],
               "words": words, "editorial": text_page["editorial"]}
    return context, pages


def check_box(box, width, height):
    if not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box):
        raise ValueError("Expected a half-open box of four integer pixel coordinates")
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError(f"Region outside the image: {box}")


def intersects(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def make_record(context, proposal):
    if set(proposal) != {"block_id", "first_word", "last_word", "words"}:
        raise ValueError("Proposal must contain block_id, first_word, last_word and words")
    block = context["block"]
    if proposal["block_id"] != block["id"]:
        raise ValueError("Proposal and context identify different blocks")
    indices = {word["id"]: index for index, word in enumerate(context["words"])}
    first, last = (indices.get(proposal[key]) for key in ("first_word", "last_word"))
    if first is None or last is None or first > last:
        raise ValueError("Invalid visually declared word boundaries")
    expected = context["words"][first:last + 1]
    pairs = proposal["words"]
    if [pair.get("id") for pair in pairs] != [word["id"] for word in expected]:
        raise ValueError("The proposed word IDs must cover the declared interval once and in source order")
    origin_x, origin_y, right, bottom = block["box_prepared"]
    native_origin = {"crop_box": context["image"]["crop_native"]}
    saved, positions, row_heights, seen, notices = [], {}, {}, set(), []
    previous_row = 0
    markers = [f["numbered_marker"] for f in context["fragments"] if f["numbered_marker"]]
    markers += context["editorial"]["empty_ornaments"]
    for word, pair in zip(expected, pairs):
        if set(pair) - {"id", "row", "box_block", "note"} or not {"id", "row", "box_block"} <= set(pair):
            raise ValueError(f"Unexpected or missing fields for {word['id']}")
        row, box = pair["row"], pair["box_block"]
        if type(row) is not int or not max(1, previous_row) <= row <= block["text_lines"]:
            raise ValueError(f"Invalid textual row for {word['id']}")
        check_box(box, right - origin_x, bottom - origin_y)
        if tuple(box) in seen:
            raise ValueError(f"Duplicate word region: {word['id']}")
        seen.add(tuple(box))
        x0, y0, x1, y1 = box
        if row in positions and x0 + x1 >= positions[row][-1]:
            raise ValueError(f"Word regions are out of right-to-left order on row {row}")
        positions.setdefault(row, []).append(x0 + x1)
        row_heights.setdefault(row, []).append(y0 + y1)
        previous_row = row
        prepared = [x0 + origin_x, y0 + origin_y, x1 + origin_x, y1 + origin_y]
        item = {**word, "row": row, "box_block": box, "box_prepared": prepared,
                "box_native": native_box(prepared, native_origin)}
        if "note" in pair:
            if not isinstance(pair["note"], str) or not pair["note"].strip():
                raise ValueError(f"Empty or invalid review note for {word['id']}")
            item["note"] = pair["note"]
        saved.append(item)
        for marker in markers:
            if intersects(prepared, marker["box_prepared"]):
                notices.append({"kind": "marker_overlap", "word": word["id"], "marker": marker["id"]})
        for element in block["editorial"]:
            if intersects(prepared, element["box_prepared"]):
                notices.append({"kind": "editorial_band_overlap", "word": word["id"],
                                "source_band": element["source_band"]})
    if set(positions) != set(range(1, block["text_lines"] + 1)):
        raise ValueError("At least one textual row has no registered words")
    centers = [median(row_heights[row]) for row in row_heights]
    if any(upper >= lower for upper, lower in zip(centers, centers[1:])):
        raise ValueError("Word regions are out of top-to-bottom row order")
    for left, right in combinations(saved, 2):
        if intersects(left["box_block"], right["box_block"]):
            notices.append({"kind": "word_box_overlap", "words": [left["id"], right["id"]]})
    return {"schema_version": SCHEMA, "source": context["source"], "coverage": {
                "first_word": proposal["first_word"], "last_word": proposal["last_word"],
                "selection": "visually_declared", "word_count": len(saved)},
            "words": saved, "warnings": notices}


def verify_record(context, record):
    pairs = [{key: item[key] for key in ("id", "row", "box_block", "note") if key in item}
             for item in record["words"]]
    proposal = {"block_id": record["source"]["block_id"], "first_word": record["coverage"]["first_word"],
                "last_word": record["coverage"]["last_word"], "words": pairs}
    if make_record(context, proposal) != record:
        raise ValueError("Saved mapping differs from the original text, coordinates or source provenance")
    return {"source": record["source"], "word_count": len(record["words"]),
            "words_per_row": dict(Counter(word["row"] for word in record["words"])),
            "warnings": record["warnings"]}


def detail(image, box, scale, output):
    with Image.open(image) as source:
        if source.mode != "RGB":
            raise ValueError("Expected an RGB block PNG")
        check_box(box, source.width, source.height)
        region = source.crop(box)
        if scale != 1:
            region = region.resize((region.width * scale, region.height * scale), Image.Resampling.NEAREST)
        with output.open("xb") as stream:
            region.save(stream, format="PNG")
    return {"source_box": box, "scale": scale, "size": list(region.size),
            "rgb_sha256": sha256(region.tobytes()).hexdigest()}


def write_new(path, value):
    with path.open("xb") as stream:
        stream.write(json_bytes(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "record", "verify"):
        command = actions.add_parser(name)
        command.add_argument("--inventory", type=Path, required=True)
        command.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
        command.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
        command.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
        if name != "verify":
            command.add_argument("--output", type=Path, required=True)
        if name == "prepare":
            command.add_argument("--id", required=True)
            command.add_argument("--images", type=Path, default=PREPARED / "prepared")
        if name == "record":
            command.add_argument("--proposal", type=Path, required=True)
        if name == "verify":
            command.add_argument("--mapping", type=Path, required=True)
    command = actions.add_parser("crop")
    command.add_argument("--image", type=Path, required=True)
    command.add_argument("--box", type=int, nargs=4, required=True)
    command.add_argument("--scale", type=int, choices=range(1, 9), default=1)
    command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "crop":
        print(json.dumps(detail(args.image, args.box, args.scale, args.output)))
        return
    if args.action == "prepare":
        identifier = args.id
    elif args.action == "record":
        proposal = read_json(args.proposal)
        identifier = proposal["block_id"]
    else:
        record = read_json(args.mapping)
        identifier = record["source"]["block_id"]
    manifest = load_manifest(args.manifest)
    context, pages = prepare_context(identifier, args.inventory, args.dataset, args.corpus, manifest)
    if args.action == "prepare":
        args.output.mkdir(parents=True, exist_ok=False)
        block = crop(pages, identifier, manifest, args.images, args.output / "block.png")
        context["block_rgb_sha256"] = block["rgb_sha256"]
        write_new(args.output / "context.json", context)
    elif args.action == "record":
        record = make_record(context, proposal)
        write_new(args.output, record)
        print(json.dumps(verify_record(context, record)))
    else:
        print(json.dumps(verify_record(context, record)))


if __name__ == "__main__":
    main()
