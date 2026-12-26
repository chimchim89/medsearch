"""Does every dot open the right title, description and picture?

Run with: python -m checks.check_dots   (the app must be running)
"""
from concurrent.futures import ThreadPoolExecutor

from checks.client import get, get_bytes
from medsearch.common import INDEX, load_json, nice_question
from medsearch.labels import label_images


def main():
    images, passages, points = load_json("images.json"), load_json("passages.json"), load_json("map3d.json")
    labels = label_images(images)
    expected = [("img", i) for i in range(len(images))] + [("cap", i) for i in range(len(images))]
    expected += [("psg", i) for i in range(len(passages))]
    assert [(p["t"], p["id"]) for p in points] == expected, "the map file is in the wrong order"

    def is_right(point):
        kind, i = point["t"], point["id"]
        shown = get(f"/api/item/{kind}/{i}")
        if kind == "psg":
            return (shown["title"], shown["text"]) == (nice_question(passages[i]["question"]), passages[i]["text"])
        title = labels[i][0]
        same = (shown["title"], shown["text"], shown["source"]) == (title, images[i]["caption"], images[i]["image_id"])
        return same and get_bytes(shown["thumb"]) == (INDEX / "thumbs" / f"{i}.jpg").read_bytes()

    with ThreadPoolExecutor(8) as pool:
        right = sum(pool.map(is_right, points))
    print(f"{right} of {len(points)} dots open the right record")
    assert right == len(points)


if __name__ == "__main__":
    main()
