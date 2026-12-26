"""Scan type (CT, MRI, ...) for each image, from the dataset's UMLS code.

Falls back to the caption if the code is missing. If they disagree, no type is given."""
import re

CODES = {
    "C0040405": "CT",
    "C1306645": "X-ray",
    "C0024485": "MRI",
    "C0041618": "Ultrasound",
    "C0002978": "Angiography",
    "C0032743": "PET",
}

CAPTION_RULES = {
    "PET": r"\bpet\b|positron emission|scintigra|\bspect\b|bone scan\b|\bfdg\b",
    "CT": r"\b(ce|nc|hr|cb|md|c)?ct\b|\bct[-/ ]|\bcta\b|\bctpa\b|comput(ed|eri[sz]ed) (axial )?tomogr|tomodensitom",
    "MRI": (
        r"\bmri?\b|\bf?mris?\b|\bmr[acv]\b|\bmrcp\b|\bcmr\b|magnetic resonance|\bt[12][- ]?w"
        r"|\bt[12]\b(?! (vertebra|level|spin|rib|nerve))|\bflair\b|\bstir\b"
    ),
    "Ultrasound": r"ultraso|sonogra|doppler|echocardio|echogra|\b(tte|tee|toe|pocus|evus|eus)\b",
    "Angiography": r"angiogra|angiogram|arteriogra|venogra|\bdsa\b|fluorosc",
    "X-ray": r"x-? ?ray|radiogra(ph|m)|\bcxr\b|chest film|orthopantomo|panoramic|mammogra|cephalomet",
}
UNKNOWN = "Type not stated"


def from_caption(caption):
    """Return the scan type named in a caption, or None if there is not exactly one."""
    caption = caption.lower()
    found = [name for name, pattern in CAPTION_RULES.items() if re.search(pattern, caption)]
    if "PET" in found and set(found) <= {"PET", "CT", "MRI"}:
        return "PET"  # a PET/CT is nuclear imaging
    if "Angiography" in found and len(found) == 2 and ("CT" in found or "MRI" in found):
        return found[0]  # "CT angiography" is a CT
    return found[0] if len(found) == 1 else None


def label_images(images):
    """Return (type, source) per image. Source is 'dataset', 'caption' or 'unknown'."""
    labels = []
    for image in images:
        codes = [CODES[c] for c in image["cui"] if c in CODES]
        said = from_caption(image["caption"])
        if not codes:
            labels.append((said, "caption") if said else (UNKNOWN, "unknown"))
        elif said and said not in codes and said != "Angiography":  # angiograms are coded as X-ray
            labels.append((UNKNOWN, "unknown"))
        else:
            labels.append((codes[0], "dataset"))
    return labels
