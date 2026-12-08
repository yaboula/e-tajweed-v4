"""Regenerate contact sheets for the flagged and sampled straight cuts."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tools.ayah_markers import PREPARED, load_manifest
from tools.color_palette import read_rgb


SEED = 60620261208
SAMPLE_SIZE = 48
PILOT_PAGES = (1, 2, 6, 106, 207, 208, 355, 604)


def identifiers(pages):
    all_cuts = [(page["page"], cut) for page in pages for cut in page["cuts"]]
    safe = [(number, cut) for number, cut in all_cuts if cut["status"] == "safe"]
    sample = Random(SEED).sample(safe, min(len(safe), SAMPLE_SIZE))
    return all_cuts, sorted(sample, key=lambda pair: (pair[0], pair[1]["cut"]))


def event_positions(rgb, cut):
    y = cut["y"]
    darkest = rgb[max(0, y-2):y+2].min(axis=2)
    first = max(0, y-2)
    hit_columns = set()
    reason = cut["reasons"]
    if cut["ink_links"]["235"]:
        threshold = 175 if cut["ink_links"]["175"] else 235
        top, bottom = darkest[y-first-1:y-first+1] <= threshold
        lower = np.pad(bottom, 1)
        hit_columns.update(np.flatnonzero(top & (lower[:-2] | lower[1:-1] | lower[2:])))
    if "narrow_clear_margin" in reason:
        hit_columns.update(np.flatnonzero((darkest <= 235).any(axis=0)))
    for sign in cut["nearby_compact_components"]:
        if sign["ownership_risk"]:
            x0, _, x1, _ = sign["box_prepared"]
            hit_columns.add((x0+x1)//2)
    if not hit_columns:
        hit_columns.add(rgb.shape[1]//2)
    hits = sorted(hit_columns)
    groups = np.split(hits, np.flatnonzero(np.diff(hits) > 46) + 1)
    return [int(np.median(group)) for group in groups]


def patch_regions(rgb, cut, center, width=138, half_height=37):
    h, w = rgb.shape[:2]
    x0 = max(0, min(w-width, center-width//2))
    y = cut["y"]
    return [x0, max(0, y-half_height), min(w, x0+width), min(h, y+half_height)]


def contact(path, items, images, columns, tile_width, tile_height, max_rows):
    names = []
    capacity = columns * max_rows
    labelfont = ImageFont.load_default(size=13)
    for start in range(0, len(items), capacity):
        batch = items[start:start+capacity]
        sheet = Image.new("RGB", (columns*tile_width, ((len(batch)+columns-1)//columns)*tile_height), "#FAF8FA")
        draw = ImageDraw.Draw(sheet)
        for i, item in enumerate(batch):
            number, n, cut, box = item["page"], item["cut"], item["y"], item["box_prepared"]
            x0, y0, x1, y1 = box
            pixels = images[(number, *box)]
            x, y = (i%columns)*tile_width+8, (i//columns)*tile_height
            flag = "!" if item["status"] == "problematic" else "?" if item["status"] == "doubtful" else "."
            draw.text((x, y+1), f"{number:03}/{n:02} {flag}  y{cut} x{x0}", font=labelfont, fill="#292033")
            sheet.paste(Image.fromarray(pixels), (x, y+18))
            dy = y + 18 + cut - y0
            # At corpus scale keep the source pixels visible, marking the seam from both sides.
            draw.line((x-6, dy, x-1, dy), fill="#B22092", width=2)
            draw.line((x+x1-x0, dy, x+x1-x0+5, dy), fill="#B22092", width=2)
            item["sheet"] = f"{path.name}-{start//capacity+1:02}.png"
            item["tile"] = i+1
        destination = path.parent / batch[0]["sheet"]
        sheet.save(destination)
        names.append(destination.name)
    return names


def global_review(args):
    raw = args.inventory.read_bytes()
    pages = [json.loads(line) for line in raw.splitlines()]
    cuts, sample = identifiers(pages)
    manifest = load_manifest(args.manifest)
    sample_ids = {(page, cut["cut"]) for page, cut in sample}
    known = {(p["page"], c["cut"]) for p in pages for c in p["cuts"] if c["status"] != "safe"}
    flagged, safe, pilot = [], [], []
    chosen = defaultdict(list)
    for number, cut in cuts:
        if cut["status"] != "safe" or (number, cut["cut"]) in sample_ids or number in PILOT_PAGES:
            chosen[number].append(cut)
    dataset = {}
    for number, items in chosen.items():
        rgb = read_rgb(args.images, manifest[number])
        for cut in items:
            review_items = []
            y = cut["y"]
            fields = {"page": number, "cut": cut["cut"], "y": y, "status": cut["status"], "reasons": cut["reasons"]}
            if cut["status"] != "safe":
                patches = [{**fields, "box_prepared": patch_regions(rgb, cut, x)} for x in event_positions(rgb, cut)]
                flagged.extend(patches)
                review_items.extend(patches)
            if (number, cut["cut"]) in sample_ids:
                safe.append({**fields, "box_prepared": [0, max(0, y-40), rgb.shape[1], min(rgb.shape[0], y+40)]})
                review_items.append(safe[-1])
            if number in PILOT_PAGES:
                pilot.append({**fields, "box_prepared": [0, max(0, y-32), rgb.shape[1], min(rgb.shape[0], y+32)]})
                review_items.append(pilot[-1])
            for tile in review_items:
                x0, y0, x1, y1 = tile["box_prepared"]
                dataset[(number, x0, y0, x1, y1)] = rgb[y0:y1, x0:x1].copy()
    if known != {(tile["page"], tile["cut"]) for tile in flagged}:
        raise ValueError("The review misses flagged cuts")
    args.output.mkdir(parents=True, exist_ok=False)
    sheets = {"flagged": contact(args.output/"flags", flagged, dataset, 7, 154, 96, 12),
              "safe_sample": contact(args.output/"sample", safe, dataset, 1, 956, 103, 8),
              "pilot": contact(args.output/"pilot", pilot, dataset, 1, 956, 87, 12)}
    result = {"inventory_sha256": sha256(raw).hexdigest(), "seed": SEED, "sample_size": len(sample),
              "flagged_cuts": len(known), "sheets": sheets, "flagged_tiles": flagged,
              "safe_sample": safe, "pilot": pilot}
    (args.output/"review-plan.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{len(known)} flagged cuts in {len(flagged)} patches, {len(safe)} safe sample cuts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--output", type=Path, required=True)
    global_review(parser.parse_args())


if __name__ == "__main__":
    main()
