"""The photo trial of 30 December 2026: its split, its scores and its result follow from the saved records."""

import hashlib
import json
import unittest
from pathlib import Path

RECORDS = Path(__file__).resolve().parents[1] / "design" / "trials" / "photos"


def _read(name):
    return json.loads((RECORDS / name).read_text(encoding="utf-8"))


class PhotoTrial(unittest.TestCase):
    def test_the_split_follows_its_rule_and_came_before_the_answers(self):
        record = _read("cars.json")
        for group in ("marked", "clean"):
            cars = sorted(
                (car for car in record["cars"] if car["group"] == group),
                key=lambda car: hashlib.sha256(car["id"].encode()).hexdigest(),
            )
            self.assertEqual(len(cars), 20)
            self.assertEqual([car["half"] for car in cars], ["TUNE", "HOLD"] * 10)
            for car in cars:
                self.assertEqual(bool(car["marks"]), group == "marked")
                self.assertTrue(set(car["marks"].values()) <= {"W2", "W3", "XX"})
                self.assertTrue(all(int(px.split("x")[0]) >= 800 for px in car["photo_px"]))
        for prompt in ("current", "sharper"):
            for half in ("tune", "hold"):
                self.assertLess(record["split_written"], _read(f"answers_{prompt}_{half}.json")["made"])

    def test_the_result_is_what_the_answers_give(self):
        cars = {car["id"]: car for car in _read("cars.json")["cars"]}
        result = _read("result.json")
        for prompt in ("current", "sharper"):
            for half in ("TUNE", "HOLD"):
                answers = {row["id"]: set(row["answer"]["repaired"]) for row in _read(f"answers_{prompt}_{half.lower()}.json")["answers"]}
                self.assertEqual(set(answers), {key for key, car in cars.items() if car["half"] == half})
                marked = [key for key in answers if cars[key]["group"] == "marked"]
                clean = [key for key in answers if cars[key]["group"] == "clean"]
                panels = sum(len(cars[key]["marks"]) for key in marked)
                found = sum(len(answers[key] & set(cars[key]["marks"])) for key in marked)
                alarms = sum(bool(answers[key]) for key in clean)
                self.assertEqual(
                    result[prompt][half],
                    {
                        "marked_panels": panels,
                        "found": found,
                        "clean_cars": len(clean),
                        "false_alarms": alarms,
                        "pass": found * 2 >= panels and alarms * 5 <= len(clean),
                    },
                )

    def test_no_photo_is_kept(self):
        self.assertEqual({path.suffix for path in RECORDS.iterdir()}, {".json", ".txt", ".md"})


if __name__ == "__main__":
    unittest.main()
