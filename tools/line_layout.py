"""Geometry and validation for full-width straight cuts in MASTER-606."""

from collections import Counter
from hashlib import sha256

import cv2 as cv
import numpy as np

from tools.line_segmentation import THRESHOLDS, SENSITIVITY, mask_metrics, crossing_components


def anchors(page, width):
    editorial = page["editorial"]
    fixed = [{"kind": "header", "id": f"header-s{part['sura']:03}",
              "box": [0, part["band_prepared_y"][0], width, part["band_prepared_y"][1]]}
             for part in editorial["sura_headers"]]
    fixed += [{"kind": "basmala", "id": part["id"], "box": part["box_prepared"]}
              for part in editorial["opening_basmalas"]]
    markers = [{"kind": "marker", "id": f["numbered_marker"]["id"], "box": f["numbered_marker"]["box_prepared"]}
               for f in page["fragments"] if f["numbered_marker"]]
    markers += [{"kind": "empty_ornament", "id": part["id"], "box": part["box_prepared"]}
                for part in editorial["empty_ornaments"]]
    return sorted(fixed, key=lambda a: a["box"][1]), markers


def text_blocks(height, fixed):
    blocks, cursor = [], 0
    for item in fixed:
        _, start, _, stop = item["box"]
        if start > cursor:
            blocks.append((cursor, start))
        cursor = max(cursor, stop)
    if cursor < height:
        blocks.append((cursor, height))
    return blocks


def profiles(darkest, blocks):
    core = np.zeros(len(darkest), dtype=np.float64)
    broad = core.copy()
    for start, stop in blocks:
        patch = darkest[start:stop]
        for signal, threshold in ((core, 175), (broad, 205)):
            rows = (patch <= threshold).sum(axis=1).astype(np.float64)
            signal[start:stop] = cv.GaussianBlur(rows[:, None], (1, 31), 1, sigmaY=5,
                                                  borderType=cv.BORDER_CONSTANT)[:, 0]
    return core, broad


def pitch_from_blocks(profile, blocks):
    candidates = []
    for lag in range(60, 135):
        pairs = [(profile[start:stop-lag], profile[start+lag:stop])
                 for start, stop in blocks if stop - start >= lag + 25]
        if pairs:
            upper, lower = (np.concatenate(part) for part in zip(*pairs, strict=True))
            if np.ptp(upper) and np.ptp(lower):
                candidates.append((float(np.corrcoef(upper, lower)[0, 1]), lag))
    return max(candidates, default=(0.0, 92))


def block_peaks(profile, block, pitch, width):
    start, stop = block
    guard = round(pitch * 0.14)
    if stop - start < round(pitch * 0.53):
        return []
    floor = max(width * 0.057, profile.max() * 0.22)
    maxima = [y for y in range(start + guard, stop - guard)
              if profile[y] >= floor and profile[y] == profile[y-1:y+2].max()]
    picks = []
    for y in sorted(maxima, key=lambda row: (-profile[row], row)):
        if all(abs(y - old) >= pitch * 0.64 for old in picks):
            picks.append(y)
    return sorted(picks)


def layout_targets(darkest, fixed, markers):
    height, width = darkest.shape
    blocks = text_blocks(height, fixed)
    profile, broad = profiles(darkest, blocks)
    correlation, pitch = pitch_from_blocks(profile, blocks)
    issues = []
    if correlation < 0.55:
        issues.append({"reason": "weak_pitch_evidence", "correlation": round(correlation, 6)})
    targets = [{**item, "center": (item["box"][1] + item["box"][3]) // 2} for item in fixed]
    for start, stop in blocks:
        peaks = block_peaks(profile, (start, stop), pitch, width)
        alternative = block_peaks(broad, (start, stop), pitch, width)
        if len(peaks) != len(alternative) or any(abs(a-b) > pitch / 5 for a, b in zip(peaks, alternative)):
            issues.append({"reason": "projection_disagreement", "block_y": [start, stop],
                           "core_peaks": peaks, "broad_peaks": alternative})
        for a, b in zip(peaks, peaks[1:]):
            if not 0.72 * pitch <= b - a <= 1.32 * pitch:
                issues.append({"reason": "irregular_line_pitch", "between_peaks_y": [a, b]})
        targets.extend({"kind": "text", "center": center} for center in peaks)
        guard = round(pitch * 0.14)
        if not peaks and stop - start >= 0.72 * pitch:
            interior = profile[start + guard:stop - guard]
            if np.count_nonzero(interior >= width * 0.06) >= round(pitch * 0.12):
                issues.append({"reason": "text_signal_without_peak", "block_y": [start, stop]})
    peaks = sorted(item["center"] for item in targets if item["kind"] == "text")
    if not peaks:
        issues.append({"reason": "no_text_peaks"})
    for marker in markers:
        y = (marker["box"][1] + marker["box"][3]) / 2
        if not any(abs(peak - y) <= pitch * 0.55 for peak in peaks):
            issues.append({"reason": "marker_without_text_peak", "id": marker["id"], "center_y": y})
    return sorted(targets, key=lambda item: item["center"]), pitch, round(correlation, 6), issues


def seam_candidates(upper, lower, pitch):
    pad = pitch // 5
    first = upper["center"] + pad if upper["kind"] == "text" else upper["box"][3]
    last = lower["center"] - pad if lower["kind"] == "text" else lower["box"][1]
    if first <= last:
        return range(first, last + 1), False
    return range(upper["center"] + 1, lower["center"] + 1), True


def affected_boxes(y, protected):
    return [item["id"] for item in protected if item["box"][1] < y < item["box"][3]]


def select_cuts(targets, protected, pitch, occupied, links):
    cuts = []
    for n, (upper, lower) in enumerate(zip(targets, targets[1:]), 1):
        choices, fallback = seam_candidates(upper, lower, pitch)
        if not choices:
            raise ValueError("Two segmentation targets have the same center coordinate")
        middle = (choices.start + choices.stop - 1) / 2
        boxes = {y: affected_boxes(y, protected) for y in choices}

        clear = [row for row in choices if not boxes[row] and links[235][row] == 0]
        runs = {}
        if clear:
            for run in np.split(clear, np.flatnonzero(np.diff(clear) > 1) + 1):
                for row in run:
                    runs[row] = (len(run), min(row-run[0], run[-1]-row))

        def rank(y):
            length, clearance = runs.get(y, (0, 0))
            return (len(boxes[y]), tuple(links[t][y] for t in THRESHOLDS), -length, -clearance,
                    occupied[225][y], occupied[235][y], abs(y - middle), y)

        y = min(choices, key=rank)
        baseline = min(choices, key=lambda row: (occupied[175][row], abs(row - middle), row))
        cuts.append({"cut": n, "y": y, "between": [upper["kind"], lower["kind"]],
                     "projection_y": baseline, "projection_ink_links_235": int(links[235][baseline]),
                     "search_y": [choices.start, choices.stop], "compressed_search": fallback,
                     "clear_positions_235": len(clear), "contiguous_clear_margin_235": runs.get(y, (0, 0))[0],
                     "protected_boxes_crossed": boxes[y],
                     "ink_links": {t: int(links[t][y]) for t in links},
                     "ink_adjacent": {t: int(occupied[t][y]) for t in occupied}})
    return cuts


def sign_candidates(darkest, cuts, markers):
    """Record compact components in the immediate cut neighborhood independently of links."""
    _, _, stats, _ = cv.connectedComponentsWithStats((darkest <= 205).astype(np.uint8), connectivity=8)
    compact = stats[1:][(stats[1:, 4] >= 7) & (stats[1:, 4] <= 230)
                        & (stats[1:, 2] <= 27) & (stats[1:, 3] <= 23)]
    body = stats[1:][(stats[1:, 4] >= 100) & (stats[1:, 3] >= 13)]
    for cut in cuts:
        y = cut["y"]
        x, top, width, height, area = compact.T
        bottom = top + height
        selected = compact[((bottom <= y) & (y - bottom <= 3)) | ((top >= y) & (top - y <= 3))]
        result = []
        for x, top, width, height, area in selected.tolist():
            right, bottom = x + width, top + height
            side = "upper" if bottom <= y else "lower"
            if any(a <= x and b <= top and right <= c and bottom <= d for a, b, c, d in markers):
                continue
            near = body[(body[:, 0] <= right + 12) & (body[:, 0] + body[:, 2] >= x - 12)
                        & (body[:, 1] < bottom + 45) & (body[:, 1] + body[:, 3] > top - 45)]
            support = {}
            for name, eligible in (("upper", near[:, 1]+near[:, 3] <= y), ("lower", near[:, 1] >= y)):
                candidates = near[eligible]
                if candidates.size:
                    dx = np.maximum(0, np.maximum(candidates[:, 0]-right, x-candidates[:, 0]-candidates[:, 2]))
                    dy = np.maximum(0, np.maximum(candidates[:, 1]-bottom, top-candidates[:, 1]-candidates[:, 3]))
                    support[name] = round(float(np.hypot(dx, dy).min()), 2)
            other = "lower" if side == "upper" else "upper"
            opposite = support.get(other, 99)
            risk = opposite <= 12 and opposite + 3 < support.get(side, 99)
            result.append({"box_prepared": [x, top, right, bottom], "pixels_205": area, "side": side,
                           "nearest_body_distance_px": support, "ownership_risk": risk})
        cut["nearby_compact_components"] = result


def classify(cut):
    links = cut["ink_links"]
    reasons = []
    if cut["protected_boxes_crossed"]:
        reasons.append("protected_box_crossed")
    if links[175]:
        reasons.append("core_ink_link")
    if cut["compressed_search"]:
        reasons.append("compressed_search")
    if reasons:
        return "problematic", reasons
    if links[235]:
        reasons.append("peripheral_ink_link")
    if cut["contiguous_clear_margin_235"] == 1:
        reasons.append("narrow_clear_margin")
    if any(item["ownership_risk"] for item in cut["nearby_compact_components"]):
        reasons.append("compact_component_ownership_risk")
    return ("doubtful", reasons) if reasons else ("safe", [])


def page_result(rgb, entry, page):
    darkest = rgb.min(axis=2)
    height, width = darkest.shape
    fixed, markers = anchors(page, width)
    targets, pitch, correlation, issues = layout_targets(darkest, fixed, markers)
    occupied, links = mask_metrics(darkest)
    cuts = select_cuts(targets, fixed + markers, pitch, occupied, links)
    crossing_components(rgb, cuts, links)
    sign_candidates(darkest, cuts, [item["box"] for item in markers])
    dx, dy = entry["crop_box"][:2]
    for cut in cuts:
        cut["y_native"] = cut["y"] + dy
        cut["status"], cut["reasons"] = classify(cut)
    edges = [0, *(item["y"] for item in cuts), height]
    bands = []
    reconstructed = sha256()
    for i, (start, stop) in enumerate(zip(edges, edges[1:])):
        if stop <= start:
            raise ValueError("Cut rows are not strictly increasing")
        data = rgb[start:stop].tobytes()
        reconstructed.update(data)
        target = targets[i] if targets else {"kind": "unresolved"}
        bands.append({"band": i+1, "kind": target["kind"], "anchor_y": target.get("center"),
                      "editorial_id": target.get("id"), "box_prepared": [0, start, width, stop],
                      "box_native": [dx, start+dy, width+dx, stop+dy], "rgb_sha256": sha256(data).hexdigest()})
    if reconstructed.hexdigest() != entry["retained_rgb_sha256"]:
        raise ValueError("The straight bands do not preserve the approved raster")
    for item in fixed + markers:
        _, top, _, bottom = item["box"]
        item["band"] = next((band["band"] for band in bands
                             if band["box_prepared"][1] <= top and bottom <= band["box_prepared"][3]), None)
        allowed = "text" if item in markers else item["kind"]
        if item["band"] is None or bands[item["band"]-1]["kind"] != allowed:
            issues.append({"reason": "protected_element_band_conflict", "id": item["id"], "band": item["band"]})
    counts = Counter(item["status"] for item in cuts)
    status = "uncertain_layout" if issues else next((key for key in ("problematic", "doubtful") if counts[key]), "safe")
    return {"page": entry["image"], "pdf_page": entry["pdf_page"], "dimensions": [width, height],
            "prepared_png_sha256": entry["prepared_sha256"], "pitch_px": pitch,
            "pitch_correlation": correlation, "text_lines": sum(item["kind"] == "text" for item in bands),
            "layout_issues": issues, "status": status, "cuts": cuts, "bands": bands,
            "protected_elements": fixed + markers, "rgb_sha256_recomposed": reconstructed.hexdigest()}
