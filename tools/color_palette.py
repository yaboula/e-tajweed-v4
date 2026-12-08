"""Survey and verify the colors visible in the approved MASTER-606 PNGs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw

from tools.ayah_markers import MANIFEST_SHA256, PREPARED, ROOT, load_manifest
from tools.page_text_dataset_v2 import DEFAULT_DATASET


CATALOG = ROOT / "catalogs/palette.json"
TEXT_MANIFEST_SHA256 = "6ebb00288cb0dda3ed0326586a653cb26e3df68ba9b0360f792ee4ba0dc0cda5"
BOX_MARGIN = 6
FLATNESS = 32
KERNEL = np.ones((3, 3), dtype=np.uint8)
UNKNOWN, BACKGROUND, EDITORIAL = -1, -2, -3


def tagged_bytes(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"SHA-256 differs from the approved publication: {path}")
    return raw


def read_rgb(images, entry):
    path = images / f"{entry['image']:03}.png"
    raw = tagged_bytes(path, entry["prepared_sha256"])
    png = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_UNCHANGED)
    width, height = entry["prepared_size"]
    if png is None or png.shape != (height, width, 3) or png.dtype != np.uint8:
        raise ValueError(f"Expected approved RGB PNG dimensions: {path}")
    return cv.cvtColor(png, cv.COLOR_BGR2RGB)


def text_area(shape, page):
    """Keep the page body, masking known editorial geometry with a small margin."""
    height, width = shape[:2]
    mask = np.ones((height, width), dtype=bool)
    editorial = page["editorial"]
    for band in editorial["sura_headers"]:
        y0, y1 = band["band_prepared_y"]
        mask[max(0, y0 - BOX_MARGIN):min(height, y1 + BOX_MARGIN)] = False
    numbered = [f["numbered_marker"] for f in page["fragments"] if f["numbered_marker"]]
    for item in numbered + editorial["empty_ornaments"] + editorial["opening_basmalas"]:
        x0, y0, x1, y1 = item["box_prepared"]
        mask[max(0, y0 - BOX_MARGIN):min(height, y1 + BOX_MARGIN),
             max(0, x0 - BOX_MARGIN):min(width, x1 + BOX_MARGIN)] = False
    return mask


def page_inputs(args, numbers=None):
    manifest = load_manifest(args.manifest)
    index = json.loads(tagged_bytes(args.text / "manifest.json", TEXT_MANIFEST_SHA256))
    page_hashes = {item["file"]: item["sha256"] for item in index["files"]}
    for number, entry in sorted(manifest.items()):
        if numbers is not None and number not in numbers:
            continue
        name = f"pages/{number:03}.json"
        page = json.loads(tagged_bytes(args.text / name, page_hashes[name]))
        rgb = read_rgb(args.images, entry)
        yield number, rgb, text_area(rgb.shape, page)


def flat_pixels(rgb, threshold=FLATNESS):
    spread = cv.dilate(rgb, KERNEL) - cv.erode(rgb, KERNEL)
    return spread.max(axis=2) <= threshold


def rgb_bins(rgb):
    q = (rgb >> 3).astype(np.int32)
    return (q[..., 0] << 10) | (q[..., 1] << 5) | q[..., 2]


def survey(args):
    # RGB histograms use bins eight levels wide. Each page keeps its own counts.
    groups = {name: [] for name in ("body", "body_flat", "editorial_flat")}
    pixel_counts = []
    for _, rgb, body in page_inputs(args):
        pixel_counts.append(body.size)
        flat = flat_pixels(rgb)
        bins = rgb_bins(rgb)
        groups["body"].append(np.bincount(bins[body], minlength=32768))
        groups["body_flat"].append(np.bincount(bins[body & flat], minlength=32768))
        groups["editorial_flat"].append(np.bincount(bins[~body & flat], minlength=32768))
    np.savez_compressed(args.output, image_manifest=MANIFEST_SHA256, text_manifest=TEXT_MANIFEST_SHA256,
                        image_pixels=np.asarray(pixel_counts, dtype=np.uint32),
                        **{name: np.asarray(values, dtype=np.uint32) for name, values in groups.items()})


def lab(rgb):
    array = np.asarray(rgb, dtype=np.float32)
    return cv.cvtColor((array / 255).reshape(-1, 1, 3), cv.COLOR_RGB2LAB).reshape(array.shape)


class Palette:
    def __init__(self, path=CATALOG):
        self.catalog = json.loads(path.read_bytes())
        entries = self.catalog["recognition"]
        self.ids = tuple(entries)
        self.rgb = np.asarray([entries[key]["rgb"] for key in self.ids], dtype=np.uint8)
        expected = {key: "#" + bytes(rgb).hex().upper() for key, rgb in zip(self.ids, self.rgb, strict=True)}
        if expected != self.catalog["colors"] or len(set(expected.values())) != len(expected):
            raise ValueError("The palette RGB and HEX tables disagree")
        self.centers = lab(self.rgb)
        self.radii = np.asarray([entries[key]["max_delta_e76"] for key in self.ids])
        self.policy = self.catalog["recognition_policy"]
        if self.policy["editorial_exclusion_margin_px"] != BOX_MARGIN:
            raise ValueError("The palette must use the geometry of the approved survey")

    def classify_rgb(self, rgb):
        """Return compatible pigment indices, or an abstention, using only color."""
        rgb = np.asarray(rgb)
        if rgb.dtype != np.uint8 or rgb.ndim < 2 or rgb.shape[-1] != 3:
            raise ValueError("Expected an RGB uint8 array with three channels")
        result = np.full(rgb.shape[:-1], UNKNOWN, dtype=np.int16)
        dark = rgb.min(axis=-1)
        spread = rgb.max(axis=-1) - dark
        policy = self.policy
        result[(dark >= policy["background_min_channel"]) & (spread <= policy["background_max_spread"])] = BACKGROUND
        candidate = dark < policy["max_darkest_ink_channel"]
        if not candidate.any():
            return result
        values = lab(rgb[candidate])
        closest = np.full(len(values), np.inf, dtype=np.float32)
        second = closest.copy()
        winner = np.zeros(len(values), dtype=np.int16)
        for i, center in enumerate(self.centers):
            distance = np.linalg.norm(values - center, axis=1)
            better = distance < closest
            second = np.minimum(second, np.where(better, closest, distance))
            closest = np.minimum(closest, distance)
            winner[better] = i
        reliable = (closest <= self.radii[winner]) & ((second - closest) >= policy["min_margin_delta_e76"])
        result[candidate] = np.where(reliable, winner, UNKNOWN)
        return result

    def classify_image(self, rgb, body):
        """Require local RGB support in an explicitly supplied body mask."""
        if rgb.ndim != 3 or body.shape != rgb.shape[:2] or body.dtype != bool:
            raise ValueError("Expected an RGB image and a boolean body mask")
        raw = self.classify_rgb(rgb)
        raw[~body] = EDITORIAL
        result = raw.copy()
        flat = flat_pixels(rgb, self.policy["flat_3x3_max_channel_range"])
        result[(raw == BACKGROUND) & ~flat] = UNKNOWN
        for i, key in enumerate(self.ids):
            matches = raw == i
            count = cv.filter2D(matches.astype(np.uint8), -1, KERNEL, borderType=cv.BORDER_CONSTANT)
            reliable = flat & (count >= self.policy["flat_neighbors_including_center"])
            if key not in ("black", "gray"):
                reliable |= count >= self.policy["nonflat_chromatic_neighbors_including_center"]
            result[matches & ~reliable] = UNKNOWN
        return result

    def counts(self, classes):
        statuses = zip(range(EDITORIAL, len(self.ids)), ("editorial", "background", "unresolved", *self.ids), strict=True)
        return {key: int((classes == i).sum()) for i, key in statuses}


def histogram_evidence(path, palette):
    # Bin centers give indicative counts, independent of automatic crop classifications.
    indices = np.indices((32, 32, 32)).reshape(3, -1).T
    colors = (indices * 8 + 4).astype(np.uint8)
    compatible = palette.classify_rgb(colors)
    with np.load(path) as arrays:
        if arrays["image_manifest"].item() != MANIFEST_SHA256 or arrays["text_manifest"].item() != TEXT_MANIFEST_SHA256:
            raise ValueError("The survey provenance differs from the approved manifests")
        report = {"image_pixels": int(arrays["image_pixels"].sum())}
        for name in ("body", "body_flat", "editorial_flat"):
            counts = arrays[name]
            if counts.shape != (604, 32768):
                raise ValueError("Expected an RGB histogram for each of the 604 pages")
            rows = {"pixels": int(counts.sum()), "colors": {}}
            for i, key in enumerate(palette.ids):
                per_page = counts[:, compatible == i].sum(axis=1)
                flat_holdout = per_page[4::5]
                rows["colors"][key] = {"compatible_pixels_in_bins": int(per_page.sum()),
                                       "pages_with_at_least_5": int(np.count_nonzero(per_page >= 5)),
                                       "holdout_pages_with_at_least_5": int(np.count_nonzero(flat_holdout >= 5))}
            report[name] = rows
        for name, minimum in (("body_flat", 9), ("body", 100)):
            counts = arrays[name].sum(axis=0)
            report[name]["chromatic_peaks"] = chromatic_peaks(counts, colors, compatible, palette.ids, minimum)
    return report


def chromatic_peaks(counts, colors, compatible, ids, minimum):
    histogram = counts.reshape((32, 32, 32))
    padded = np.pad(histogram, 1)
    neighbors = np.maximum.reduce([padded[r:r+32, g:g+32, b:b+32]
                                   for r in range(3) for g in range(3) for b in range(3)])
    peaks = (histogram == neighbors).ravel() & (counts >= minimum)
    chromatic = (np.ptp(colors, axis=1) >= 40) & (colors.min(axis=1) <= 180)
    return [{"rgb_bin_center": colors[i].tolist(), "pixels_in_bin": int(counts[i]),
             "compatible_color": ids[compatible[i]] if compatible[i] >= 0 else None}
            for i in sorted(np.flatnonzero(peaks & chromatic), key=lambda n: int(counts[n]), reverse=True)]


def examine_samples(args, palette):
    references = palette.catalog["evidence"]["samples"]
    by_page = {entry["page"] for entries in references.values() for entry in entries}
    report, crops = {}, {}
    # Reuse the official digest and geometry checks for the exact reference coordinates.
    pages = {number: (rgb, body) for number, rgb, body in page_inputs(args, by_page)}
    for key, entries in references.items():
        result = []
        crops[key] = []
        expected = (palette.ids.index(key) if key in palette.ids else
                    {"background": BACKGROUND, "unresolved": UNKNOWN, "editorial": EDITORIAL}[key])
        for entry in entries:
            page = entry["page"]
            x, y = entry["xy_prepared"]
            rgb, body = pages[page]
            x0, y0 = max(0, x - 38), max(0, y - 25)
            patch = rgb[y0:y+26, x0:x+39]
            local = palette.classify_image(patch, body[y0:y+26, x0:x+39])
            px, py = x-x0, y-y0
            point = rgb[y, x]
            match = int(local[py, px]) == expected
            if not match:
                raise ValueError(f"{key} evidence did not match at page {page}, ({x}, {y}): {local[py, px]}")
            item = {**entry, "rgb_observed": point.tolist()}
            if expected >= 0:
                dx = np.linalg.norm(lab(patch) - palette.centers[expected], axis=2)
                item["delta_e76"] = round(float(dx[py, px]), 3)
                # The ring reports variation around a supported core. It may include paper or other ink.
                yy, xx = np.ogrid[:patch.shape[0], :patch.shape[1]]
                near = (abs(xx-px) <= 6) & (abs(yy-py) <= 6)
                accepted = (local == expected) & near
                ring = (cv.dilate(accepted.astype(np.uint8), KERNEL) > 0) & near & ~accepted
                if ring.any():
                    item["adjacent_ring_delta_e76_median"] = round(float(np.median(dx[ring])), 3)
            result.append(item)
            crops[key].append((entry, patch, px, py))
        report[key] = result
        if expected >= 0:
            calibration = [item["rgb_observed"] for item in result if item["role"] == "calibration"]
            holdout = [item for item in result if item["role"] == "holdout"]
            if (len(calibration) != 3 or len(holdout) != 3
                    or any((item["page"] % 5 == 0) != (item["role"] == "holdout") for item in result)
                    or not np.array_equal(np.median(calibration, axis=0), palette.rgb[expected])):
                raise ValueError(f"Calibration or holdout references disagree for {key}")
    if args.sheet is not None:
        write_sheet(palette, crops, args.sheet)
    return report


def write_sheet(palette, crops, path):
    # A single private contact sheet carries the evidence without copying pages.
    sheet = Image.new("RGB", (646, 72 * len(crops) + 35), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), "MASTER-606 | observed RGB | crop at source scale", fill="#161616")
    for i, (key, items) in enumerate(crops.items()):
        y = 31 + 72 * i
        color = palette.catalog["colors"].get(key)
        if color:
            draw.rectangle((10, y + 3, 50, y + 35), fill=color, outline="#ABABAB")
        draw.text((60, y+1), key, fill="#161616")
        draw.text((60, y+17), color or "control", fill="#424242")
        first = next((item for item in items if item[0]["role"] == "calibration"), items[0])
        second = next((item for item in items if item[0]["role"] == "holdout"), items[-1])
        selected = (first, second) if len(items) > 1 else (first,)
        for column, (entry, patch, px, py) in enumerate(selected):
            x = 180 + 220 * column
            sheet.paste(Image.fromarray(patch), (x, y))
            draw.rectangle((x+px-3, y+py-3, x+px+3, y+py+3), outline="#7369C8")
            draw.text((x+83, y), f"p{entry['page']:03}", fill="#161616")
            draw.text((x+83, y+16), str(tuple(entry["xy_prepared"])), fill="#424242")
        draw.line((10, y+65, 636, y+65), fill="#E3E3E3")
    sheet.save(path)


def verify(args, palette):
    samples = examine_samples(args, palette)
    report = {"samples": samples, "histograms": histogram_evidence(args.histograms, palette)}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return f"{sum(len(items) for items in samples.values())} geometric samples checked; 604 histograms checked"


def inspect(args, palette):
    _, rgb, body = next(page_inputs(args, {args.page}))
    x0, y0, x1, y1 = args.box
    if not (0 <= x0 < x1 <= rgb.shape[1] and 0 <= y0 < y1 <= rgb.shape[0]):
        raise ValueError("The box is outside the prepared PNG")
    # Include context beyond the requested rectangle to avoid false crop-border abstentions.
    region = (slice(max(0, y0-1), y1+1), slice(max(0, x0-1), x1+1))
    classified = palette.classify_image(rgb[region], body[region])
    dx, dy = int(x0 > 0), int(y0 > 0)
    counts = palette.counts(classified[dy:dy+y1-y0, dx:dx+x1-x0])
    data = {"page": args.page, "box_prepared": args.box, "pixel_counts": counts}
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return f"Page {args.page}: {counts}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("survey", "verify", "inspect"))
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--text", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--histograms", type=Path)
    parser.add_argument("--sheet", type=Path)
    parser.add_argument("--page", type=int, choices=range(1, 605), metavar="1–604")
    parser.add_argument("--box", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cv.setNumThreads(1)
    start = perf_counter()
    if args.command == "survey":
        if args.page is not None or args.output.suffix != ".npz":
            parser.error("survey expects all pages and an .npz output")
        survey(args)
        message = "604 pages surveyed"
    elif args.command == "verify":
        if args.histograms is None:
            parser.error("verify requires --histograms from survey")
        message = verify(args, Palette(args.catalog))
    else:
        if args.page is None or args.box is None:
            parser.error("inspect requires --page and --box")
        message = inspect(args, Palette(args.catalog))
    print(f"{message} in {perf_counter() - start:.3f}s")


if __name__ == "__main__":
    main()
