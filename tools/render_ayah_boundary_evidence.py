"""Render boundary strips and compare reviewed pixels with MASTER-606."""

import argparse
import hashlib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw
import pymupdf

from tools.audit_ayah_marker_numbers import read_json
from tools.ayah_markers import PREPARED, load_manifest, native_box, write_json


MASTER_SHA256 = "49d1eb9d9fc4eec031c43abc125ee7767059f6309d4d683b88374d166fa93b44"


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_png(images, page, manifest):
    path = images / f"{page:03}.png"
    if file_hash(path) != manifest[page]["prepared_sha256"]:
        raise ValueError(f"{path} does not match the approved source")
    with Image.open(path) as source:
        return source.convert("RGB")


def annotated_strip(image, extent, boxes):
    strip = image.crop(extent)
    draw = ImageDraw.Draw(strip)
    a, b = extent[:2]
    for (x0, y0, x1, y1), color in boxes:
        draw.rectangle((x0 - a, y0 - b, x1 - a - 1, y1 - b - 1), outline=color, width=2)
    return strip


def render(record, left, right, path):
    witness = record.get("visual_witness", {})
    lbox = record["last_numbered_left"]["box_prepared"]
    rbox = record["first_numbered_right"]["box_prepared"]
    boxes = []
    for side, marker in (("left", lbox), ("right", rbox)):
        text_box = witness.get(f"{side}_box_prepared") if record["status"] == "continuation" else None
        boxes.append([(marker, "#176383")] + ([(text_box, "#496e1b")] if text_box else []))
    top = max(0, min(box[1] for box, _ in boxes[0]) - 14)
    bottom = min(right.height, max(box[3] for box, _ in boxes[1]) + 14)
    a = annotated_strip(left, (0, top, left.width, left.height), boxes[0])
    b = annotated_strip(right, (0, 0, right.width, bottom), boxes[1])
    canvas = Image.new("RGB", (max(a.width, b.width), a.height + b.height + 70), "white")
    canvas.paste(a, (0, 28))
    canvas.paste(b, (0, a.height + 60))
    draw = ImageDraw.Draw(canvas)
    labels = [f"Imagen {record['pages'][0]:03}  |  Ultimo marcador {record['last_numbered_left']['ayah']}",
              f"Imagen {record['pages'][1]:03}  |  Primer marcador {record['first_numbered_right']['ayah']}"]
    if "cut_unicode" in record:
        labels[1] += f"  |  ID {record['verse']['id']}  |  Corte Unicode {record['cut_unicode']}"
    for y, label in ((4, labels[0]), (a.height + 36, labels[1])):
        draw.text((8, y), label, fill="#173541", font_size=16)
    canvas.save(path, optimize=True)


def check_native(pdf, entry, image, box):
    native = native_box(box, entry["crop_box"])
    jpeg = pdf.xref_stream_raw(entry["pdf_image_xref"])
    if hashlib.sha256(jpeg).hexdigest() != entry["native_sha256"]:
        raise ValueError("Native JPEG differs from the geometry manifest")
    with Image.open(BytesIO(jpeg)) as source:
        expected = source.convert("RGB").crop(native).tobytes()
    observed = image.crop(box).tobytes()
    if expected != observed:
        raise ValueError("Reviewed prepared pixels differ from the native JPEG")
    return {
        "page": entry["image"], "pdf_page": entry["pdf_page"], "box_prepared": box,
        "box_native": native, "patch_rgb_sha256": hashlib.sha256(expected).hexdigest(),
    }


def build_evidence(inventory, manifest, images, destination, pdf=None, controls=()):
    records = inventory["boundaries"]
    reviewed = [r for r in records if r.get("visual_witness") or r["status"] == "continuation"]
    automatic = [r for r in records if r["resolution"] == "automatic_geometry"]
    if automatic:
        largest_residue = max(automatic, key=lambda r: sum(a["foreground_pixels"] for a in r["after_left_marker"]))
        reviewed += [largest_residue]
    included = {r["pages"][0] for r in reviewed}
    reviewed.extend(r for r in records if r["pages"][0] in controls and r["pages"][0] not in included)
    panels = []
    for record in reviewed:
        p, q = record["pages"]
        left, right = load_png(images, p, manifest), load_png(images, q, manifest)
        name = f"limite-{p:03}-{q:03}.png"
        render(record, left, right, destination / name)
        panel = {"file": name, "pages": record["pages"], "status": record["status"],
                 "resolution": record["resolution"]}
        if pdf is not None and record.get("visual_witness"):
            witness = record["visual_witness"]
            panel["native_rgb_checks"] = [
                check_native(pdf, manifest[p], left, witness["left_box_prepared"]),
                check_native(pdf, manifest[q], right, witness["right_box_prepared"]),
            ]
        panels.append(panel)
    write_json(destination / "evidence-index.json", {"format_version": 1, "panels": panels})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--master", type=Path)
    parser.add_argument("--control", type=int, action="append", default=[],
                        help="Also render the boundary after this page as a visual control")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inventory = read_json(args.inventory)
    manifest = load_manifest(args.manifest)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.master:
        if file_hash(args.master) != MASTER_SHA256:
            raise ValueError("MASTER-606 does not match the approved PDF")
        with pymupdf.open(args.master) as pdf:
            build_evidence(inventory, manifest, args.images, args.output, pdf, args.control)
    else:
        build_evidence(inventory, manifest, args.images, args.output, controls=args.control)


if __name__ == "__main__":
    main()
