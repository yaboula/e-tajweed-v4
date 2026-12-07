"""Componer las palabras y marcadores del piloto sobre sus líneas observadas."""

from dataclasses import dataclass
from html import escape
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
import uharfbuzz as hb


# Sustituciones comprobadas con la huella de la candidata 0.005.
# Los offsets se refieren a los puntos de código de entrada.
SUBSTITUTIONS = {
    "uni0651064E": [("\u0651\u064e", (0, 1))],
    "uni06440627": [("\u0644\u064e\u0627", (0, 2))],
    "uni0627": [("\u0623", (0,)), ("\u0625", (0,))],
    "uni0655": [("\u0625", (0,))],
    "uni0654064E": [("\u0623\u064e", (0, 1))],
    "uni0653.small": [("\u0627\u0653", (1,))],
}


@dataclass(frozen=True)
class Glyph:
    name: str
    indices: tuple[int, ...]
    x: int
    y: int


class Shaper:
    def __init__(self, path: Path, features):
        face = hb.Face(path.read_bytes())
        self.font = hb.Font(face)
        self.upem = face.upem
        self.font.scale = (self.upem, self.upem)
        hb.ot_font_set_funcs(self.font)
        self.ttfont = TTFont(path)
        self.glyphs = self.ttfont.getGlyphSet()
        self.cmap = self.ttfont.getBestCmap()
        self.features = features
        self.outlines = {}

    def outline(self, name):
        if name not in self.outlines:
            path = SVGPathPen(self.glyphs)
            bounds = BoundsPen(self.glyphs)
            self.glyphs[name].draw(path)
            self.glyphs[name].draw(bounds)
            if not path.getCommands() or bounds.bounds is None:
                raise ValueError(f"El glifo {name} carece de contorno")
            self.outlines[name] = (path.getCommands(), bounds.bounds)
        return self.outlines[name]

    def source_indices(self, text, index, name):
        base = self.cmap.get(ord(text[index]))
        if base and (name == base or name.startswith(base + ".")):
            return (index,)
        for expected, offsets in SUBSTITUTIONS.get(name, []):
            if text.startswith(expected, index):
                return tuple(index + offset for offset in offsets)
        raise ValueError(f"Correspondencia tipográfica sin resolver en {text!r}, {index}, {name}")

    def shape(self, text, start):
        buffer = hb.Buffer()
        buffer.add_codepoints([ord(char) for char in text])
        buffer.cluster_level = hb.BufferClusterLevel.CHARACTERS
        buffer.direction = "rtl"
        buffer.script = "arab"
        hb.shape(self.font, buffer, self.features)
        result = []
        cursor = 0
        for info, position in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
            if info.codepoint == 0:
                raise ValueError(f"Glifo ausente en {text!r}, posición {info.cluster + start}")
            name = self.ttfont.getGlyphName(info.codepoint)
            indices = self.source_indices(text, info.cluster, name)
            result.append(Glyph(name, tuple(index + start for index in indices),
                                cursor + position.x_offset, position.y_offset))
            cursor += position.x_advance
        expected = set(range(start, start + len(text)))
        if {index for glyph in result for index in glyph.indices} != expected:
            raise ValueError(f"Cobertura tipográfica incompleta en {text!r}")
        return result


def word_paths(shaper, text, start, inks, x_span, baseline, font_px, palette):
    paths = []
    bounds = []
    projected = []
    suppressed = []
    for glyph in shaper.shape(text, start):
        colors = {inks[index][0] for index in glyph.indices}
        if len(colors) != 1:
            raise ValueError(f"Colores distintos en {glyph.name} de {text!r}: {glyph.indices}")
        color = colors.pop()
        if color is None:
            suppressed.append({"glyph": glyph.name, "indices": glyph.indices})
            continue
        observations = sorted({oid for index in glyph.indices for oid in inks[index][1]})
        outline, (x0, y0, x1, y1) = shaper.outline(glyph.name)
        bounds.append((x0 + glyph.x, y0 + glyph.y, x1 + glyph.x, y1 + glyph.y))
        indices = ",".join(map(str, glyph.indices))
        refs = " ".join(observations)
        paths.append(
            f'<path class="ink" d="{outline}" transform="translate({glyph.x} {glyph.y})" '
            f'fill="{palette[color]}" data-color="{color}" data-glyph="{glyph.name}" '
            f'data-source-indices="{indices}" data-observations="{refs}"/>'
        )
        projected.append({"glyph": glyph.name, "indices": glyph.indices,
                          "color": color, "observations": observations})

    if not bounds:
        raise ValueError(f"La palabra {text!r} carece de tinta proyectada")
    xmin = min(bound[0] for bound in bounds)
    xmax = max(bound[2] for bound in bounds)
    ymin = min(bound[1] for bound in bounds)
    ymax = max(bound[3] for bound in bounds)
    left, right = x_span
    sx = (right - left) / (xmax - xmin)
    sy = font_px / shaper.upem
    letter_paths = (
        f'<g transform="translate({left - xmin * sx:.5f} {baseline}) '
        f'scale({sx:.8f} {-sy:.8f})">{"".join(paths)}</g>'
    )
    return letter_paths, [left, baseline - ymax * sy, right, baseline - ymin * sy], projected, suppressed


def marker_svg(number, region, observation_id):
    x0, y0, x1, y1 = region
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    radius = min(x1 - x0, y1 - y0) / 2 - 3
    return (
        f'<g class="verse-marker" transform="translate({x} {y})" '
        f'data-number="{number}" data-observation="{observation_id}" aria-label="Aleya {number}">'
        f'<circle r="{radius}" fill="#f3e7c2" stroke="#8c713e" stroke-width="1.5"/>'
        f'<circle r="{radius - 4}" fill="#e9f4f3" stroke="#477278" stroke-width="1"/>'
        f'<text y="1" dominant-baseline="central" text-anchor="middle" fill="#222b2c" '
        f'font-family="Georgia, serif" font-size="26">{number}</text></g>'
    )


def claims_for_word(claims, ayah, start, end):
    result = {}
    for index in range(start, end):
        observations = claims[ayah, index]
        colors = {observation["color"] for observation in observations}
        states = {observation["presence"] for observation in observations}
        if len(colors) != 1 or states not in ({"present"}, {"no_trace"}):
            raise ValueError(f"Tinta sin resolver en aleya {ayah}, índice {index}")
        result[index] = (next(iter(colors)), [o["id"] for o in observations])
    return result


def render_page(page, rows, claims, markers, palette, font_path, features):
    shaper = Shaper(font_path, features)
    layout = page["layout"]
    font_px = layout["font_px"]
    view_x, view_y, width, height = layout["view_box"]
    canvas = [view_x, view_y, view_x + width, view_y + height]
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_x} {view_y} {width} {height}" '
        'class="qrd-page" role="group" aria-labelledby="fatiha-title fatiha-desc">',
        '<title id="fatiha-title">Al-Fātiḥah</title>',
        '<desc id="fatiha-desc">Página coránica 1. Basmala editorial, seis líneas, '
        'siete aleyas y palabras enlazadas al corpus original.</desc>',
    ]
    words = {}
    bounds_by_line = {}
    basmala = layout["basmala"]
    pieces.append('<g data-line="1" aria-label="Basmala editorial">')
    bounds_by_line[1] = []
    for word in basmala["words"]:
        inks = {
            index: (run["color"], [basmala["observation"]])
            for run in word["runs"]
            for index in range(*run["span"])
        }
        paths, bounds, _, _ = word_paths(
            shaper, word["text"], 0, inks, word["x"], basmala["baseline"], font_px, palette
        )
        pieces.append(paths)
        bounds_by_line[1].append(bounds)
    pieces.append("</g>")

    word_id_by_ayah = dict.fromkeys(rows, 0)
    for line in layout["lines"]:
        number = line["number"]
        bounds_by_line[number] = []
        pieces.append(f'<g data-line="{number}">')
        for item in line["items"]:
            if "marker" in item:
                ayah = item["marker"]
                observation = markers[ayah]
                region = observation["regions"][0]
                pieces.append(marker_svg(rows[ayah]["aya_no"], region, observation["id"]))
                bounds_by_line[number].append(region)
                continue
            ayah, (start, end) = item["ayah"], item["span"]
            text = rows[ayah]["aya_text"][start:end]
            inks = claims_for_word(claims, ayah, start, end)
            paths, bounds, projected, suppressed = word_paths(
                shaper, text, start, inks, item["x"], line["baseline"], font_px, palette
            )
            word_id_by_ayah[ayah] += 1
            word_id = f"a{ayah:02d}-w{word_id_by_ayah[ayah]:02d}"
            x0, y0, x1, y1 = bounds
            label = escape(f"Aleya {rows[ayah]['aya_no']}. {text}", quote=True)
            pieces.append(
                f'<g id="{word_id}" class="word" data-word="{word_id}" data-ayah="{ayah}" '
                f'data-start="{start}" data-end="{end}" tabindex="0" role="button" '
                f'aria-label="{label}" aria-pressed="false">'
                f'<rect class="hit" x="{x0:.3f}" y="{y0 - 4:.3f}" '
                f'width="{x1 - x0:.3f}" height="{y1 - y0 + 8:.3f}" rx="6" fill="transparent"/>'
                f'{paths}</g>'
            )
            bounds_by_line[number].append(bounds)
            evidence = {}
            for index in range(start, end):
                for observation in claims[ayah, index]:
                    evidence[observation["id"]] = {
                        k: observation[k] for k in ("id", "part", "presence", "color", "regions", "refs")
                    }
            words[word_id] = {"ayah": ayah, "number": rows[ayah]["aya_no"], "text": text,
                              "span": [start, end], "line": number, "observations": list(evidence.values()),
                              "projected": projected, "suppressed": suppressed}
        pieces.append("</g>")

    previous_bottom = canvas[1]
    for line, bounds in bounds_by_line.items():
        top = min(box[1] for box in bounds)
        bottom = max(box[3] for box in bounds)
        if any(box[0] < canvas[0] or canvas[2] < box[2] for box in bounds):
            raise ValueError(f"Tinta fuera del ancho visible en la línea {line}")
        if top < previous_bottom or bottom > canvas[3]:
            raise ValueError(f"Línea {line} recortada o solapada: {top:.2f}–{bottom:.2f}")
        previous_bottom = bottom
    pieces.append("</svg>")
    return "\n".join(pieces), words
