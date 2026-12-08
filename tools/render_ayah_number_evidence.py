"""Render focused visual evidence from approved PNGs and number audit records."""

import argparse
import hashlib
import math
from pathlib import Path

from PIL import Image, ImageDraw

from tools.audit_ayah_marker_numbers import read_json
from tools.ayah_markers import PREPARED


def source_image(images, number, expected_hash):
    path = images / f"{number:03}.png"
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_hash:
            raise ValueError(f"{path} does not match the approved image")
    with Image.open(path) as image:
        return image.convert("RGB")


def montage(items, pages, images, destination, columns=6):
    if not items:
        return
    canvas = Image.new("RGB", (columns * 202, math.ceil(len(items) / columns) * 186), "white")
    draw = ImageDraw.Draw(canvas)
    previous_page, image = None, None
    for i, item in enumerate(items):
        number = item["page"]
        if previous_page != number:
            image = source_image(images, number, pages[number]["png_sha256"])
            previous_page = number
        x0, y0, x1, y1 = item["box_prepared"]
        padding = item.get("padding", 3)
        patch = image.crop((max(0, x0 - padding), max(0, y0 - padding),
                            min(image.width, x1 + padding), min(image.height, y1 + padding)))
        scale = min(160 / patch.width, 134 / patch.height)
        dims = round(patch.width * scale), round(patch.height * scale)
        patch = patch.resize(dims, Image.Resampling.BICUBIC)
        x, y = i % columns * 202, i // columns * 186
        canvas.paste(patch, (x + (202 - dims[0]) // 2, y + 23))
        draw.text((x + 9, y + 4), item["title"], fill="#193944", font_size=13)
        draw.text((x + 9, y + 162), item["detail"], fill="#25353b", font_size=13)
    canvas.save(destination, optimize=True)


def word(candidates):
    if not candidates:
        return "s/l"
    value = candidates[0] if isinstance(candidates, list) else candidates
    return str(value["number"])


def evidence_items(pages, audit):
    decisions, empty = [], []
    for page in pages.values():
        for marker in page["markers"]:
            number = marker["visual_number"]
            if marker["certainty"] in {"projection_only", "components_only", "undecidable"}:
                projections = word(marker["evidence"].get("projection"))
                components = word(marker["evidence"].get("components"))
                decisions.append({
                    **marker, "title": f"{marker['id']}  |  {number if number is not None else 'Duda'}",
                    "detail": f"Perfil {projections}  |  Comp. {components}",
                })
            if marker["status"] == "empty":
                context = audit["sequence"]["checks"].get(marker["id"], {})
                left, right = context.get("previous_visual_number"), context.get("next_visual_number")
                empty.append({
                    **marker, "padding": 10, "title": f"{marker['id']}  |  Interior claro",
                    "detail": f"Entre {left} y {right}" if left is not None and right is not None else "Sin contexto completo",
                })
    rejected = [{
        **item, "padding": 18, "title": f"Imagen {item['page']:03}",
        "detail": "Propuesta alternativa",
    } for item in audit["alternative_locations"]]
    return decisions, empty, rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recognition", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    visual, audit = read_json(args.recognition), read_json(args.audit)
    if audit["visual_results_sha256"] != hashlib.sha256(args.recognition.read_bytes()).hexdigest():
        raise ValueError("Audit and visual results are from different executions")
    pages = {p["page"]: p for p in visual["pages"]}
    args.output.mkdir(parents=True, exist_ok=True)
    for items, name in zip(evidence_items(pages, audit),
                           ("lecturas-discrepantes.png", "interiores-vacios.png", "propuestas-alternativas.png")):
        montage(items, pages, args.images, args.output / name)


if __name__ == "__main__":
    main()
