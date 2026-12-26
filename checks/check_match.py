"""The "No good match" warning, on searches that were not used to choose its cutoffs.

Run with: python -m checks.check_match   (the app must be running)
"""
from checks.client import get

MEDICAL_1 = [
    "sprained ankle",
    "burning when I pee",
    "gluten makes me sick",
    "irregular heartbeat",
    "shadow on the lung",
    "yellow skin and eyes",
    "child swallowed a battery",
    "dislocated shoulder",
    "slipped disc",
    "wisdom tooth coming in sideways",
    "water in the belly",
    "cataracts",
    "ovarian cancer treatment",
    "blood in urine",
    "swollen legs",
    "is cystic fibrosis inherited",
    "cleft lip",
    "hip replacement x-ray",
    "narrowed spine",
    "bulge in the main artery",
    "cough that won't go away",
    "low blood sugar",
    "multiple sclerosis brain scan",
    "fractured skull",
    "ear infection in toddlers",
    "stiff neck and fever",
    "tired all the time",
    "hair loss",
    "gout",
    "tuberculosis",
]
OFF_TOPIC_1 = [
    "how to reset my router",
    "best cafes in Tokyo",
    "write a poem about autumn",
    "used bikes for sale",
    "zzxv plmk trewq",
    "who invented the telephone",
    "Taylor Swift tour dates",
    "how to grow tomatoes",
    "excel pivot table",
    "cheap running shoes",
    "solar eclipse 2027",
    "french verb conjugation",
    "house for rent in Pune",
    "IPL final winner",
    "how to play poker",
    "bus timetable",
    "dog names",
    "recipe for biryani",
    "install Windows 11",
    "what is inflation",
    "sdkfjh skdjfh",
    "Shakespeare sonnets",
    "garden shed plans",
    "how to whistle",
    "marathon training playlist",
    "bitcoin price",
    "origami crane",
    "learn to drive",
    "knitting pattern",
    "northern lights season",
]
# Written after the rule about scans was added to the warning.
MEDICAL_2 = [
    "plate and screws in a broken arm",
    "root canal x-ray",
    "dental implant",
    "stent in the bile duct",
    "catheter in the wrong place",
    "foreign body in the throat",
    "spinal fusion",
    "knee replacement x-ray",
    "enlarged spleen",
    "abscess in the liver",
    "breast implant",
    "twins on ultrasound",
    "bone tumour in the leg",
    "pacemaker leads",
    "narrow windpipe",
    "broken jaw",
    "nosebleeds",
    "cramps in my calf",
    "heartburn after eating",
    "shingles",
]
OFF_TOPIC_2 = [
    "tennis racket strings",
    "how to write a novel",
    "cheap hotel in Rome",
    "tractor parts",
    "piano lessons",
    "qwpo eiru",
    "passport renewal",
    "best action movies",
    "how to clean an oven",
    "kite flying",
    "birthday cake ideas",
    "map of Japan",
    "sudoku tips",
    "how to iron a shirt",
    "new phone release date",
    "camping checklist",
    "vvvv bbbb nnnn",
    "speed of light",
    "coffee grinder",
    "parking fine appeal",
]


def main():
    for medical, off_topic in ((MEDICAL_1, OFF_TOPIC_1), (MEDICAL_2, OFF_TOPIC_2)):
        wrongly_warned = [q for q in medical if not get("/api/search", q=q)["good"]]
        missed = [q for q in off_topic if get("/api/search", q=q)["good"]]
        print(f"medical searches shown normally: {len(medical) - len(wrongly_warned)}/{len(medical)}", wrongly_warned)
        print(f"off-topic searches warned: {len(off_topic) - len(missed)}/{len(off_topic)}", missed)


if __name__ == "__main__":
    main()
