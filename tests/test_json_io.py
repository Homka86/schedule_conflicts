import json
import tempfile
import unittest
from pathlib import Path

from schedule_conflicts import ScheduleError, load_schedule, parse_schedule


def document(**changes):
    item = {
        "id": "lesson-1",
        "teacher_id": "teacher-1",
        "student_id": "student-1",
        "day": "mon",
        "time": "12:00",
        "duration": 60,
    }
    item.update(changes)
    return {"schema_version": 1, "lessons": [item]}


class ValidationTests(unittest.TestCase):
    def test_wrong_document_shape_or_version(self):
        cases = [
            None,
            [],
            "schedule",
            {},
            {"schema_version": 2, "lessons": []},
            {"schema_version": True, "lessons": []},
            {"schema_version": 1, "lessons": {}},
            {"schema_version": 1, "lessons": [None]},
            {"schema_version": 1, "lessons": [], "timezone": "UTC"},
        ]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ScheduleError):
                parse_schedule(value)

    def test_invalid_fields_have_a_location(self):
        cases = {
            "duration": [0, -1, 1441, True, "60", 1.5, None],
            "time": ["24:00", "12:60", "9:00", "12:00:00", "12:0", 1200, None],
            "day": ["Monday", "MON", "", None, []],
            "status": ["canceled", "completed", "", None],
            "id": ["", " ", " lesson-1", "lesson-1 ", "\ud800", 1, None],
            "teacher_id": ["", 10, None],
            "student_id": ["", False, None],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ScheduleError) as error:
                        parse_schedule(document(**{field: value}))
                    self.assertIn(f"lessons[0].{field}", str(error.exception))

    def test_missing_unknown_and_duplicate_fields(self):
        data = document()
        del data["lessons"][0]["duration"]
        with self.assertRaisesRegex(ScheduleError, "отсутствуют поля duration"):
            parse_schedule(data)
        with self.assertRaisesRegex(ScheduleError, "неизвестные поля duraton"):
            parse_schedule(document(duraton=60))
        data = document()
        data["lessons"].append(dict(data["lessons"][0]))
        with self.assertRaisesRegex(ScheduleError, "повторяющийся ID"):
            parse_schedule(data)

    def test_duration_boundaries_and_non_ascii_identifiers(self):
        for duration in (1, 1440):
            parsed = parse_schedule(document(id="математика-1", duration=duration))
            self.assertEqual(parsed[0].id, "математика-1")
            self.assertEqual(parsed[0].status, "scheduled")

    def test_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "schedule.json"
            path.write_text(json.dumps(document()), encoding="utf-8-sig")
            self.assertEqual(load_schedule(path)[0].id, "lesson-1")

    def test_malformed_json_duplicate_keys_and_encoding(self):
        cases = [
            (b'{"lessons": [}', "строка"),
            (
                b'{"schema_version": 1, "schema_version": 1, "lessons": []}',
                "повторяющееся поле",
            ),
            (b'{"schema_version": 1, "lessons": NaN}', "недопустимое значение"),
            (b"\xff\xfe", "UTF-8"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "schedule.json"
            for raw, message in cases:
                with self.subTest(raw=raw):
                    path.write_bytes(raw)
                    with self.assertRaisesRegex(ScheduleError, message):
                        load_schedule(path)
