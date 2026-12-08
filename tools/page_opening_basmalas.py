"""Reuse the independently audited basmala positions and corroborate them in the raster."""

from collections import defaultdict
import json
from zipfile import ZipFile

import cv2 as cv

from tools.ayah_markers import native_box
from tools.page_text_dataset import file_hash


AUDIT_SHA256 = "4a104592912d51aaa6b77ad74866ff9639d61fa9fba361202b69ee89da194493"
AUDIT_COMMIT = "b5c09cb1dbad784d5d2dbffd0ab2168fa75db53f"
TEMPLATES = {1: (84, 223, 552, 298), 106: (215, 586, 760, 652)}
PADDING_X = 12
PADDING_Y = 4
MIN_SIMILARITY = 0.70


def half(image):
    return cv.resize(image, None, fx=0.5, fy=0.5, interpolation=cv.INTER_AREA)


def template_page(page):
    return 1 if page <= 2 else 106


def template_from_pixels(gray, exemplar):
    x, y, right, bottom = TEMPLATES[exemplar]
    return half(gray[y:bottom, x:right])


def check_basmala_pixels(gray, basmala, template):
    x, y = basmala["box_prepared"][:2]
    h, w = template.shape
    x += PADDING_X
    y += PADDING_Y
    patch = half(gray[y:y + 2 * h, x:x + 2 * w])
    scores = cv.matchTemplate(patch, template, cv.TM_CCOEFF_NORMED)
    score = float(scores[0, 0])
    if not score >= MIN_SIMILARITY:
        raise ValueError(f"{basmala['id']}: basmala pixel similarity {score:.5f} is below {MIN_SIMILARITY}")
    return score


def load_basmalas(path, sources):
    if file_hash(path) != AUDIT_SHA256:
        raise ValueError("The audit evidence ZIP does not match the independent audit checkpoint")
    with ZipFile(path) as archive:
        witness = json.loads(archive.read("visual.json"))
    matches = sorted(witness["basmala_matches"], key=lambda item: (item["page"], item["y"]))
    headers = {item["sura"]: (page, item["band_prepared_y"])
               for page, bands in sources.headers.items() for item in bands}
    expected = [n for n in range(1, 115) if n != 9]
    by_page = defaultdict(list)
    cross_page, identities = 0, []
    for association, match in zip(witness["basmala_to_headers"], matches, strict=True):
        sura = association["sura"]
        page = association["basmala_page"]
        header_page, (_, header_end) = headers[sura]
        exemplar = template_page(page)
        x, y = match["x"], match["y"]
        if ((page, y) != (match["page"], association["basmala_y"])
                or header_page != association["header_page"] or match["template_page"] != exemplar
                or match["score"] < MIN_SIMILARITY):
            raise ValueError(f"Basmala audit and headers disagree for sura {sura}")
        if page == header_page:
            valid_position = 0 <= y - header_end <= 100
        else:
            valid_position = page == header_page + 1 and header_end > 1250 and y < 35
            cross_page += 1
        if not valid_position:
            raise ValueError(f"Basmala position relative to its header is invalid for sura {sura}")
        tx, ty, tr, tb = TEMPLATES[exemplar]
        w, h = 2 * round((tr - tx) / 2), 2 * round((tb - ty) / 2)
        box = [x - PADDING_X, y - PADDING_Y, x + w + PADDING_X, y + h + PADDING_Y]
        page_width, page_height = sources.manifest[page]["prepared_size"]
        if not (0 <= box[0] < box[2] <= page_width and 0 <= box[1] < box[3] <= page_height):
            raise ValueError(f"Basmala box is outside page {page}")
        if page == header_page and box[1] < header_end:
            raise ValueError(f"Basmala box overlaps its header for sura {sura}")
        by_page[page].append({
            "id": f"basmala-s{sura:03}", "sura": sura, "header_page": header_page,
            "box_prepared": box, "box_native": list(native_box(box, sources.manifest[page]["crop_box"])),
        })
        identities.append(sura)
    if identities != expected or cross_page != 21:
        raise ValueError("The basmala catalog does not cover the 113 audited openings and 21 cross-page cases")
    return dict(by_page)
