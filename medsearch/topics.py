"""Body area of a caption or article, read from its words. The most-mentioned area wins.

Used only to test the map (checks/check_map.py). It never influences where dots are placed."""
import re

OTHER = "General / other"
AREAS = {
    "Brain and nerves": (
        r"brain|cerebr|cerebell|cranial|intracrani|neuro|hippocamp|mening|ventriculomeg|hydroceph|"
        r"pituitar|stroke|epilep|seizure|dementia|alzheimer|parkinson|ataxia|basal ganglia|frontal lobe|"
        r"temporal lobe|parietal|occipital|subdural|subarachnoid|gliom"
    ),
    "Spine": (
        r"spine|spinal|vertebr|lumbar|cervical spine|\b[cltT]\d{1,2}[-–/][cltT]?\d|\bl[1-5]\b|sacr(um|al|"
        r"oil)|scolio|intervertebral|\bdisc\b"
    ),
    "Heart and vessels": (
        r"heart|cardi|coronar|aort|ventric(le|ular) (?!hemorr)|atri(al|um)|valv|mitral|artery|arteri|"
        r"\bvein|venous|vascular|aneurysm|thromb"
    ),
    "Lungs and chest": r"lung|pulmon|pleura|bronch|trache|thora(x|c)|chest|pneumo|respirat|asthma|mediastin|airway",
    "Digestive system": (
        r"liver|hepat|bile|biliar|gallbladder|cholecyst|pancrea|stomach|gastr|bowel|intestin|colon|"
        r"colorect|duoden|jejun|ileum|ileal|esophag|oesophag|append|rect(um|al)|spleen|splenic|periton|"
        r"crohn|hernia"
    ),
    "Kidneys and bladder": r"kidney|renal|nephr|ureter|urinar|bladder(?<!gallbladder)|urethr|\burin|hydroneph",
    "Reproductive and pregnancy": (
        r"uter(us|ine)|ovar|pregnan|fet(al|us)|foet|placent|prostat|testi[sc]|gestation|vagin|endometr|"
        r"breast|mammo|scrot|menstr|cervix"
    ),
    "Bones and joints": (
        r"bone|fractur|femur|femoral (neck|head|shaft)|tibia|fibula|humer|radius|ulna|knee|hip\b|"
        r"shoulder|elbow|wrist|ankle|foot|hand\b|joint|arthr|osteo|skelet|cartilage|ligament|tendon|"
        r"muscul|muscle"
    ),
    "Teeth and jaw": (
        r"tooth|teeth|dental|molar|incisor|canine|mandib|maxill|jaw|periapical|implant site|"
        r"alveolar (bone|ridge)|orthodont|root canal"
    ),
    "Eyes, ears, nose, throat": (
        r"\beye|ocular|orbit|retin|vision|optic|cornea|glaucom|\bear\b|hearing|cochlea|nasal|sinus(es|"
        r"itis)?\b|throat|laryn|pharyn|thyroid|parotid|tonsil"
    ),
    "Skin, blood, immune": (
        r"\bskin|dermat|rash|hair\b|blood cell|an(a)?emia|leuk(a)?emia|lymphom|platelet|hemophil|immun|"
        r"bleeding disorder|bone marrow"
    ),
}
PATTERNS = {name: re.compile(pattern, re.I) for name, pattern in AREAS.items()}


def area(text, title=""):
    """A mention in the title counts three times. Ties and no mention give "General / other"."""
    score = {name: len(p.findall(text)) + 3 * len(p.findall(title)) for name, p in PATTERNS.items()}
    first, second = sorted(score.values(), reverse=True)[:2]
    return max(score, key=score.get) if first > second else OTHER
