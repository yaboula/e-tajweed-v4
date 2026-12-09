"""Sonda R01: mide el efecto de pintar por partes sin recomponer texto."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
import numpy as np
import pymupdf
import uharfbuzz as hb


FONT_HASH = "18b3516609807a12a1e74c790678c9ad2b976e90d5626aaaacb28b447d0ed490"
SAMPLES = (
    ("\u0629", "uni0629", "simple"),
    ("\u064a\u0651\u064e", "uni0651064E", "compound"),
    ("\u0644\u064e\u0627", "uni06440627", "compound"),
)


def partition(font, glyphs, name, kind):
    if kind == "compound":
        paths = []
        for component in font["glyf"][name].components:
            part_name, transform = component.getComponentInfo()
            pen = SVGPathPen(glyphs)
            glyphs[part_name].draw(TransformPen(pen, transform))
            paths.append(pen.getCommands())
        return paths

    # Tāʾ marbūṭa: el cuerpo y su hueco conservan la regla de relleno conjunta.
    # Esta agrupación se revisó para la muestra y no se extrapola a otros glifos.
    recording = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(recording)
    contours = []
    for operation, points in recording.value:
        if operation == "moveTo":
            contour = RecordingPen()
            contours.append(contour)
        getattr(contour, operation)(*points)
    outer, counter, dots = contours
    body = SVGPathPen(glyphs)
    outer.replay(body)
    counter.replay(body)
    dot_path = SVGPathPen(glyphs)
    dots.replay(dot_path)
    return [body.getCommands(), dot_path.getCommands()]


def svg(bounds, upem, em_px, passes):
    x0, y0, x1, y1 = bounds
    scale = em_px / upem
    width = ceil((x1 - x0) * scale) + 8
    height = ceil((y1 - y0) * scale) + 8
    paths = "".join(f'<path fill="{color}" d="{path}"/>' for path, color in passes)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<g transform="translate({4 - x0 * scale} {4 + y1 * scale}) '
        f'scale({scale} {-scale})">{paths}</g></svg>'
    )


def raster(svg_text):
    with pymupdf.open(stream=svg_text.encode("ascii"), filetype="svg") as document:
        pixmap = document[0].get_pixmap(alpha=True)
    pixels = np.frombuffer(pixmap.samples, dtype=np.uint8)
    return pixels.reshape(pixmap.height, pixmap.width, 4), pixmap


def compare(bounds, upem, em_px, original, parts, label, evidence):
    original_svg = svg(bounds, upem, em_px, [(original, "#000000")])
    colors = ("#000000", "#0CA039", "#026890")
    colored_svg = svg(bounds, upem, em_px, zip(parts, colors, strict=False))
    reverse_svg = svg(bounds, upem, em_px, reversed(list(zip(parts, colors, strict=False))))
    neutral, _ = raster(original_svg)
    split, pixmap = raster(colored_svg)
    reverse, _ = raster(reverse_svg)
    part_masks = [
        raster(svg(bounds, upem, em_px, [(part, "#000000")]))[0][:, :, 3]
        for part in parts
    ]

    base_alpha = neutral[:, :, 3]
    split_alpha = split[:, :, 3]
    base_ink = base_alpha >= 128
    split_ink = split_alpha >= 128
    opaque_overlap = np.count_nonzero(np.sum(np.stack(part_masks) == 255, axis=0) > 1)
    if em_px == 512:
        (evidence / f"{label}-monocromo.svg").write_text(original_svg, encoding="utf-8")
        (evidence / f"{label}-capas.svg").write_text(colored_svg, encoding="utf-8")
        pixmap.save(str(evidence / f"{label}-capas.png"))
    return {
        "px_per_em": em_px,
        "reference_ink_pixels_alpha_ge_128": int(np.count_nonzero(base_ink)),
        "changed_alpha_pixels": int(np.count_nonzero(base_alpha != split_alpha)),
        "missing_ink_pixels_alpha_ge_128": int(np.count_nonzero(base_ink & ~split_ink)),
        "added_ink_pixels_alpha_ge_128": int(np.count_nonzero(split_ink & ~base_ink)),
        "opaque_overlap_pixels": int(opaque_overlap),
        "changed_pixels_when_reversing_layers": int(np.count_nonzero(np.any(split != reverse, axis=2))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    font_bytes = args.font.read_bytes()
    if sha256(font_bytes).hexdigest() != FONT_HASH:
        raise ValueError("La fuente difiere del perfil experimental 0.005")
    args.out.mkdir(parents=True, exist_ok=True)
    hfont = hb.Font(hb.Face(font_bytes))
    results = {"font_sha256": FONT_HASH, "harfbuzz": hb.version_string(), "rasterizer": pymupdf.__version__,
               "upem": hfont.face.upem, "samples": []}
    with TTFont(args.font) as font:
        glyphs = font.getGlyphSet()
        for sample, name, kind in SAMPLES:
            buffer = hb.Buffer()
            buffer.add_codepoints(list(map(ord, sample)))
            buffer.direction = "rtl"
            buffer.script = "arab"
            buffer.cluster_level = hb.BufferClusterLevel.CHARACTERS
            hb.shape(hfont, buffer, {"cv62": 1})
            shaped = [(font.getGlyphName(info.codepoint), info.cluster) for info in buffer.glyph_infos]
            if name not in {glyph_name for glyph_name, _ in shaped}:
                raise ValueError(f"La muestra no produjo {name}")
            bounds = BoundsPen(glyphs)
            pen = SVGPathPen(glyphs)
            glyphs[name].draw(bounds)
            glyphs[name].draw(pen)
            parts = partition(font, glyphs, name, kind)
            if len(parts) not in (2, 3):
                raise ValueError(f"Número de capas inesperado para la sonda de {name}")
            results["samples"].append({
                "code_points": [f"U+{ord(char):04X}" for char in sample],
                "shaped_glyphs": shaped,
                "glyph_measured": name,
                "kind": kind,
                "parts": len(parts),
                "raster_comparisons": [
                    compare(bounds.bounds, hfont.face.upem, size, pen.getCommands(), parts, name, args.out)
                    for size in (32, 128, 512)
                ],
            })
    (args.out / "sonda-vectorial.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
