"""Optimize the published B2 partition and render an E4 block on demand."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, load_manifest
from tools.color_palette import read_rgb, tagged_bytes
from tools.line_blocks import KINDS, write_json


B2_SHA256 = "0b67b27695c20fb2672a5214872a9dac8d009313fb3aff016854408077ad6e69"
TARGET = 4
ID_PATTERN = re.compile(r"([0-9]{3})/E([0-9]{2})")
E4_RELEASE = ROOT / "sources/line-segmentation-e4.json"


def load_pages(path, expected_hash=None):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            data = archive.read("bloques.jsonl")
    else:
        data = path.read_bytes()
    if expected_hash is not None and sha256(data).hexdigest() != expected_hash:
        raise ValueError(f"Unexpected inventory hash: {path}")
    pages = [json.loads(line) for line in data.splitlines()]
    if [page["page"] for page in pages] != list(range(1, 605)):
        raise ValueError("Expected the approved 604-page order")
    return pages


def load_approved(path):
    release = json.loads(E4_RELEASE.read_bytes())
    if release["status"] != "approved":
        raise ValueError("E4 is not approved")
    inventory = release["inventory"]
    if path.suffix.lower() == ".zip":
        tagged_bytes(path, inventory["sha256"])
    return load_pages(path, inventory["jsonl_sha256"]), inventory["jsonl_sha256"]


def native_box(box, entry):
    dx, dy = entry["crop_box"][:2]
    x0, y0, x1, y1 = box
    return [x0 + dx, y0 + dy, x1 + dx, y1 + dy]


def check_page(page, entry):
    width, height = entry["prepared_size"]
    if (page["page"], page["pdf_page"], page["dimensions"], page["prepared_png_sha256"]) != (
            entry["image"], entry["pdf_page"], [width, height], entry["prepared_sha256"]):
        raise ValueError(f"Page {page['page']}: manifest mismatch")
    previous_y, previous_band = 0, 0
    for i, block in enumerate(page["blocks"], 1):
        start, stop = block["source_bands"]
        kinds = block["band_kinds"]
        box = block["box_prepared"]
        bottom = box[3]
        if (block["block"] != i or start != previous_band + 1 or len(kinds) != stop - start + 1
                or not kinds or set(kinds) - KINDS or block["text_lines"] != kinds.count("text")
                or box != [0, previous_y, width, bottom] or not previous_y < bottom <= height
                or block["box_native"] != native_box(box, entry)):
            raise ValueError(f"Page {page['page']}, block {i}: invalid partition or native coordinates")
        previous_y, previous_band = bottom, stop
    if previous_y != height:
        raise ValueError(f"Page {page['page']}: incomplete page coverage")


def optimal_ranges(lines):
    """Maximize quartets, minimize units, then balance equally efficient remainders."""
    size = len(lines)
    best = [None] * size + [(0, 0, 0)]
    ends = [0] * size
    for start in range(size - 1, -1, -1):
        total, text_blocks = 0, 0
        for i in range(start, size):
            total += lines[i]
            text_blocks += lines[i] > 0
            if total > TARGET and text_blocks > 1:
                break
            ready, fewer, balance = best[i + 1]
            score = (ready + (total == TARGET), fewer - 1, balance - max(0, TARGET - total)**2)
            if best[start] is None or score > best[start]:
                best[start], ends[start] = score, i + 1
    first = 0
    while first < size:
        end = ends[first]
        yield first, end
        first = end


def describe_b2(block, entry):
    """Recover original band boundaries from the safe partition and its removed cuts."""
    first, last = block["source_bands"]
    width = entry["prepared_size"][0]
    top, bottom = block["box_prepared"][1::2]
    cuts = block["removed_cuts"]
    edges = [top] + [cut["y"] for cut in cuts] + [bottom]
    if ([cut["cut"] for cut in cuts] != list(range(first, last))
            or any(cut["status"] not in {"doubtful", "problematic"} for cut in cuts)
            or any(a >= b for a, b in zip(edges, edges[1:]))):
        raise ValueError(f"Page {entry['image']}, B2 block {block['block']}: invalid internal cuts")
    for i, (kind, y0, y1) in enumerate(zip(block["band_kinds"], edges, edges[1:]), first):
        if kind != "text":
            box = [0, y0, width, y1]
            yield {"source_band": i, "kind": kind, "box_prepared": box, "box_native": native_box(box, entry)}


def group(page, entry):
    check_page(page, entry)
    original = page["blocks"]
    editorials = [list(describe_b2(block, entry)) for block in original]
    blocks = []
    for i, (start, end) in enumerate(optimal_ranges([b["text_lines"] for b in original]), 1):
        group_b2 = original[start:end]
        first, last = group_b2[0], group_b2[-1]
        box = first["box_prepared"][:3] + last["box_prepared"][3:]
        blocks.append({"block": i, "id": f"{page['page']:03}/E{i:02}", "source_b2_blocks": list(range(start+1, end+1)),
                       "source_bands": [first["source_bands"][0], last["source_bands"][1]],
                       "band_kinds": [kind for b in group_b2 for kind in b["band_kinds"]],
                       "text_lines": sum(b["text_lines"] for b in group_b2),
                       "editorial": [element for items in editorials[start:end] for element in items],
                       "box_prepared": box, "box_native": native_box(box, entry)})
    return {**page, "blocks": blocks}


def verify_page(original, result, entry):
    check_page(result, entry)
    used = []
    for b in result["blocks"]:
        ids = b["source_b2_blocks"]
        if not ids or ids != list(range(len(used) + 1, len(used) + len(ids) + 1)):
            raise ValueError(f"{b['id']}: B2 gaps, overlaps or incorrect order")
        source = original["blocks"][len(used):len(used) + len(ids)]
        if len(source) != len(ids):
            raise ValueError(f"{b['id']}: unknown B2 block")
        first, last = source[0], source[-1]
        if (b["id"] != f"{original['page']:03}/E{b['block']:02}"
                or b["box_prepared"] != first["box_prepared"][:3] + last["box_prepared"][3:]
                or b["box_native"] != first["box_native"][:3] + last["box_native"][3:]
                or b["source_bands"] != [first["source_bands"][0], last["source_bands"][1]]
                or b["band_kinds"] != [kind for old in source for kind in old["band_kinds"]]
                or b["editorial"] != [item for old in source for item in describe_b2(old, entry)]):
            raise ValueError(f"{b['id']}: B2 provenance mismatch")
        if b["text_lines"] > TARGET and sum(old["text_lines"] > 0 for old in source) != 1:
            raise ValueError(f"{b['id']}: joined a large text block with more text")
        used.extend(ids)
    if used != list(range(1, len(original["blocks"]) + 1)):
        raise ValueError(f"Page {original['page']}: incomplete B2 coverage")


def statistics(pages):
    blocks = [b for page in pages for b in page["blocks"]]
    distribution = Counter(b["text_lines"] for b in blocks)
    return {"blocks": len(blocks), "internal_cuts": len(blocks) - len(pages),
            "blocks_by_text_lines": dict(sorted(distribution.items())),
            "text_lines": sum(b["text_lines"] for b in blocks),
            "four_line_share": distribution[TARGET] / len(blocks),
            "editorial_bands": dict(sorted(Counter(kind for b in blocks for kind in b["band_kinds"] if kind != "text").items())),
            "mixed_units": sum(0 < b["text_lines"] < len(b["band_kinds"]) for b in blocks),
            "page_pixels_covered": sum(b["box_prepared"][2] * (b["box_prepared"][3] - b["box_prepared"][1]) for b in blocks)}


def inventory_bytes(pages):
    return "".join(json.dumps(p, separators=(",", ":"), allow_nan=False) + "\n" for p in pages).encode("utf-8")


def crop(pages, identifier, manifest, images, destination):
    page, block = find_block(pages, identifier, manifest)
    page_number = page["page"]
    entry = manifest[page_number]
    rgb = read_rgb(images, entry)
    if sha256(rgb.tobytes()).hexdigest() != entry["retained_rgb_sha256"]:
        raise ValueError(f"Decoded RGB differs from official PNG: {page_number:03}")
    _, top, _, bottom = block["box_prepared"]
    patch = rgb[top:bottom]
    with destination.open("xb") as output:
        Image.fromarray(patch).save(output, format="PNG")
    with Image.open(destination) as saved:
        if saved.mode != "RGB" or saved.size != (rgb.shape[1], bottom - top) or saved.tobytes() != patch.tobytes():
            raise ValueError(f"RGB mismatch in generated crop: {destination}")
    return {"page": page_number, **block, "rgb_sha256": sha256(patch.tobytes()).hexdigest()}


def find_block(pages, identifier, manifest):
    match = ID_PATTERN.fullmatch(identifier)
    if not match:
        raise ValueError("Expected an E4 ID such as 003/E01")
    page_number, block_number = map(int, match.groups())
    if not (1 <= page_number <= len(pages) and 1 <= block_number <= len(pages[page_number-1]["blocks"])):
        raise ValueError(f"Unknown E4 ID: {identifier}")
    page = pages[page_number - 1]
    entry = manifest[page_number]
    check_page(page, entry)
    block = page["blocks"][block_number - 1]
    if block["id"] != identifier:
        raise ValueError(f"Inventory ID mismatch: {identifier}")
    return page, block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "verify", "crop"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
        if name != "crop":
            cmd.add_argument("--b2", type=Path, required=True)
        if name != "build":
            cmd.add_argument("--inventory", type=Path, required=True)
        if name != "verify":
            cmd.add_argument("--output", type=Path, required=True)
        if name == "crop":
            cmd.add_argument("--images", type=Path, default=PREPARED / "prepared")
            cmd.add_argument("--id", required=True)
    args = parser.parse_args()
    manifest = load_manifest(args.manifest)
    if args.command == "crop":
        pages, _ = load_approved(args.inventory)
        print(json.dumps(crop(pages, args.id, manifest, args.images, args.output)))
        return
    original = load_pages(args.b2, B2_SHA256)
    result = [group(page, manifest[page["page"]]) for page in original]
    data = inventory_bytes(result)
    digest = sha256(data).hexdigest()
    expected = result if args.command == "build" else load_pages(args.inventory, digest)
    for before, after in zip(original, expected):
        verify_page(before, after, manifest[before["page"]])
    if expected != result:
        raise ValueError("The supplied E4 inventory differs from the deterministic optimization")
    before_stats, after_stats = statistics(original), statistics(result)
    for metric in ("page_pixels_covered", "text_lines", "editorial_bands"):
        if before_stats[metric] != after_stats[metric]:
            raise ValueError(f"Global conservation failed: {metric}")
    report = {"variant": "E4", "pages": len(result), "source_b2_sha256": B2_SHA256,
              "prepared_manifest_sha256": MANIFEST_SHA256, "inventory_sha256": digest,
              "new_cuts": 0, "removed_b2_cuts": before_stats["blocks"] - after_stats["blocks"],
              "unit_reduction": 1 - after_stats["blocks"] / before_stats["blocks"],
              "b2": before_stats, "e4": after_stats}
    if args.command == "build":
        args.output.mkdir(parents=True, exist_ok=False)
        (args.output / "bloques.jsonl").write_bytes(data)
        write_json(args.output / "estadisticas.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
