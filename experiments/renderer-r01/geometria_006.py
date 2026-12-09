"""Mide la deformación horizontal aplicada por la reconstrucción 006."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import xml.etree.ElementTree as ET
from zipfile import ZipFile


CHECKPOINT_SHA256 = "478c8747d1f26a3faa314801f4077e411750d602d1e024256abeb3eddd1dce78"
SVG_NS = "{http://www.w3.org/2000/svg}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if sha256(args.checkpoint.read_bytes()).hexdigest() != CHECKPOINT_SHA256:
        raise ValueError("El checkpoint 006 no coincide con la versión analizada")
    member = "corregida/reconstruccion.svg"
    with ZipFile(args.checkpoint) as archive:
        source = archive.read(member)
    ratios = []
    word_keys = ("data-ayah", "data-start", "data-end")
    for group in ET.fromstring(source).iter(f"{SVG_NS}g"):
        if not all(key in group.attrib for key in word_keys):
            continue
        transforms = [
            match for child in group.findall(f"{SVG_NS}g")
            if (match := re.search(r"scale\(([-.0-9]+) ([-.0-9]+)\)", child.get("transform", "")))
        ]
        if len(transforms) != 1:
            raise ValueError(f"Se esperaba una transformación para {group.attrib}")
        sx, sy = map(float, transforms[0].groups())
        ratios.append({
            "ayah_id": int(group.get("data-ayah")),
            "span": [int(group.get("data-start")), int(group.get("data-end"))],
            "scale_ratio": sx / abs(sy),
        })
    if len(ratios) != 138:
        raise ValueError("Se esperaban las 138 palabras del checkpoint 006")
    values = [entry["scale_ratio"] for entry in ratios]
    result = {
        "checkpoint_sha256": CHECKPOINT_SHA256,
        "svg_member": member,
        "svg_sha256": sha256(source).hexdigest(),
        "words": len(ratios),
        "min": min(values),
        "median": median(values),
        "max": max(values),
        "outside_interval": sum(not 0.8 <= value <= 1.2 for value in values),
        "diagnostic_interval": [0.8, 1.2],
        "ratios": ratios,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
