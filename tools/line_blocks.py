"""Group the existing MASTER-606 bands, retaining only automatically safe cuts."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from tools.ayah_markers import PREPARED, load_manifest
from tools.color_palette import read_rgb


SOURCE_SHA256 = "7fec31fded86560b587e646a5525fbd2abe5f8b2f9c2305dedf9a3f61c6c8b9a"
STATUSES = {"safe", "doubtful", "problematic"}
KINDS = {"text", "header", "basmala"}
SAMPLES = {
    (1, 3): "special_opening_single",
    (3, 2): "regular_single_with_marker",
    (6, 9): "single_at_bottom_edge",
    (196, 5): "two_with_ownership_warning",
    (455, 9): "two_with_crossed_green_descender",
    (604, 2): "two_text_rows_with_basmala",
    (6, 3): "three_with_crossed_black_descender",
    (109, 8): "three_with_misassigned_kasra",
    (119, 2): "three_with_crossed_small_sign",
    (305, 1): "editorial_only_crossed_header_rim",
    (340, 2): "nine_text_rows_stress_sample",
}


def load_source(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            data = archive.read("inventario.jsonl")
    else:
        data = path.read_bytes()
    if sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("The source inventory differs from the published LINE-SEGMENTATION-02 inventory")
    return [json.loads(line) for line in data.splitlines()]


def group(page, entry):
    width, height = entry["prepared_size"]
    dx, dy = entry["crop_box"][:2]
    if (page["page"], page["pdf_page"], page["dimensions"], page["prepared_png_sha256"],
            page["rgb_sha256_recomposed"]) != (entry["image"], entry["pdf_page"], [width, height],
                                                entry["prepared_sha256"], entry["retained_rgb_sha256"]):
        raise ValueError(f"Page {entry['image']}: inventory provenance mismatch")
    bands, cuts = page["bands"], page["cuts"]
    if len(cuts) + 1 != len(bands):
        raise ValueError(f"Page {entry['image']}: missing band or cut")
    last = 0
    ends = [0]
    for i, band in enumerate(bands, 1):
        _, start, _, stop = band["box_prepared"]
        if (band["band"] != i or band["kind"] not in KINDS or start != last or not start < stop <= height
                or band["box_prepared"] != [0, start, width, stop]
                or band["box_native"] != [dx, start+dy, width+dx, stop+dy]):
            raise ValueError(f"Page {entry['image']}: invalid band {i}")
        last = stop
        if i <= len(cuts):
            cut = cuts[i-1]
            if (cut["cut"], cut["y"], cut["y_native"]) != (i, stop, stop+dy) or cut["status"] not in STATUSES:
                raise ValueError(f"Page {entry['image']}: invalid cut {i}")
            if cut["status"] == "safe":
                ends.append(i)
    if last != height:
        raise ValueError(f"Page {entry['image']}: incomplete page partition")
    ends.append(len(bands))
    blocks = []
    for i, (start, stop) in enumerate(zip(ends, ends[1:]), 1):
        underlying = bands[start:stop]
        kinds = [band["kind"] for band in underlying]
        y0, y1 = underlying[0]["box_prepared"][1], underlying[-1]["box_prepared"][3]
        blocks.append({"block": i, "source_bands": [start+1, stop], "band_kinds": kinds,
                       "text_lines": kinds.count("text"), "box_prepared": [0, y0, width, y1],
                       "box_native": [dx, y0+dy, width+dx, y1+dy],
                       "removed_cuts": [{"cut": cut["cut"], "y": cut["y"], "status": cut["status"]}
                                        for cut in cuts[start:stop-1]]})
    return {"page": page["page"], "pdf_page": page["pdf_page"], "dimensions": [width, height],
            "prepared_png_sha256": entry["prepared_sha256"], "blocks": blocks}


def summary(results):
    blocks = [block for page in results for block in page["blocks"]]
    by_text = Counter(block["text_lines"] for block in blocks)
    return {"variant": "B2", "source_inventory_sha256": SOURCE_SHA256, "pages": len(results),
            "blocks": len(blocks), "kept_safe_cuts": len(blocks)-len(results),
            "removed_cuts": dict(Counter(cut["status"] for block in blocks for cut in block["removed_cuts"])),
            "text_lines": sum(block["text_lines"] for block in blocks),
            "blocks_by_text_lines": dict(sorted(by_text.items())),
            "blocks_with_more_than_three_text_lines": sum(n for k, n in by_text.items() if k > 3),
            "blocks_by_total_bands": dict(sorted(Counter(len(b["band_kinds"]) for b in blocks).items())),
            "blocks_with_editorial_bands": sum(len(b["band_kinds"]) > b["text_lines"] for b in blocks),
            "page_pixels_covered_by_coordinates": sum((b["box_prepared"][2]-b["box_prepared"][0]) *
                                                       (b["box_prepared"][3]-b["box_prepared"][1]) for b in blocks)}


def render_samples(results, pages, manifest, images, destination):
    per_page = defaultdict(list)
    for (number, block), purpose in SAMPLES.items():
        per_page[number].append((block, purpose))
    samples = []
    directory = destination / "muestras"
    directory.mkdir()
    for number, choices in sorted(per_page.items()):
        rgb = read_rgb(images, manifest[number])
        for i, purpose in choices:
            block = results[number-1]["blocks"][i-1]
            _, y0, _, y1 = block["box_prepared"]
            first, final = block["source_bands"]
            for band in pages[number-1]["bands"][first-1:final]:
                _, top, _, bottom = band["box_prepared"]
                if sha256(rgb[top:bottom].tobytes()).hexdigest() != band["rgb_sha256"]:
                    raise ValueError("The sample pixels differ from LINE-SEGMENTATION-02")
            path = directory / f"p{number:03}-b{i:02}.png"
            crop = rgb[y0:y1]
            data = crop.tobytes()
            Image.fromarray(crop).save(path)
            with Image.open(path) as saved:
                if saved.mode != "RGB" or saved.tobytes() != data:
                    raise ValueError("The sample PNG does not preserve the source pixels")
            samples.append({"page": number, **block, "purpose": purpose, "file": path.relative_to(destination).as_posix(),
                            "rgb_sha256": sha256(data).hexdigest(), "png_sha256": sha256(path.read_bytes()).hexdigest()})
    return samples


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--samples", action="store_true", help="render the fixed visual sample at original RGB scale")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pages = load_source(args.inventory)
    manifest = load_manifest(args.manifest)
    if [page["page"] for page in pages] != list(range(1, 605)) or set(manifest) != set(range(1, 605)):
        raise ValueError("Expected the approved 604-page inventory in page order")
    results = [group(page, manifest[page["page"]]) for page in pages]
    stats = summary(results)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "bloques.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for page in results:
            stream.write(json.dumps(page, separators=(",", ":"), allow_nan=False) + "\n")
    write_json(args.output / "estadisticas.json", stats)
    if args.samples:
        write_json(args.output / "muestras.json", render_samples(results, pages, manifest, args.images, args.output))
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
