import unittest

from schedule_conflicts import analyze_schedule, parse_schedule


def lesson(identifier, **changes):
    item = {
        "id": identifier,
        "teacher_id": "teacher-1",
        "student_id": "student-1",
        "day": "mon",
        "time": "12:00",
        "duration": 60,
    }
    item.update(changes)
    return item


def analyze(*items):
    return analyze_schedule(
        parse_schedule({"schema_version": 1, "lessons": list(items)})
    )


class ConflictTests(unittest.TestCase):
    def test_teacher_and_student_reasons(self):
        cases = [
            ({"student_id": "student-2"}, ["teacher"]),
            ({"teacher_id": "teacher-2"}, ["student"]),
            ({}, ["teacher", "student"]),
        ]
        for changes, reasons in cases:
            with self.subTest(changes=changes):
                result = analyze(lesson("a"), lesson("b", time="12:30", **changes))
                self.assertEqual(
                    result["conflicts"],
                    [{"lesson_ids": ["a", "b"], "reasons": reasons}],
                )
                self.assertEqual(result["summary"]["conflict_count"], 1)

    def test_different_resources_are_independent(self):
        result = analyze(
            lesson("a"),
            lesson("b", teacher_id="teacher-2", student_id="student-2"),
        )
        self.assertEqual(result["conflicts"], [])

    def test_teacher_and_student_identifiers_are_separate_roles(self):
        result = analyze(
            lesson("a", teacher_id="person-a", student_id="person-b"),
            lesson("b", teacher_id="person-b", student_id="person-a"),
        )
        self.assertEqual(result["conflicts"], [])

    def test_interval_edges_and_containment(self):
        cases = [
            ("11:00", 60, False),
            ("11:59", 1, False),
            ("11:59", 2, True),
            ("12:00", 60, True),
            ("12:15", 10, True),
            ("11:00", 180, True),
            ("12:59", 1, True),
            ("13:00", 60, False),
        ]
        for time, duration, expected in cases:
            for reverse in (False, True):
                with self.subTest(time=time, duration=duration, reverse=reverse):
                    pair = [lesson("a"), lesson("b", time=time, duration=duration)]
                    if reverse:
                        pair.reverse()
                    self.assertEqual(bool(analyze(*pair)["conflicts"]), expected)

    def test_midnight_and_week_boundary(self):
        for day, following in (("mon", "tue"), ("sun", "mon")):
            for reverse in (False, True):
                with self.subTest(day=day, reverse=reverse):
                    pair = [
                        lesson("night", day=day, time="23:30", duration=90),
                        lesson("morning", day=following, time="00:15"),
                    ]
                    if reverse:
                        pair.reverse()
                    self.assertEqual(analyze(*pair)["summary"]["conflict_count"], 1)
                    pair = [
                        lesson("night", day=day, time="23:30", duration=90),
                        lesson("morning", day=following, time="01:00"),
                    ]
                    self.assertEqual(analyze(*pair)["conflicts"], [])

    def test_same_time_on_separate_days_is_allowed(self):
        self.assertEqual(analyze(lesson("a"), lesson("b", day="tue"))["conflicts"], [])

    def test_cancelled_lesson_reserves_no_time(self):
        result = analyze(lesson("a"), lesson("b", status="cancelled"))
        self.assertEqual(result["conflicts"], [])
        self.assertEqual(result["summary"]["lesson_count"], 2)
        self.assertEqual(result["summary"]["active_lesson_count"], 1)

    def test_every_pair_once(self):
        result = analyze(lesson("a"), lesson("b"), lesson("c"))
        self.assertEqual(
            [item["lesson_ids"] for item in result["conflicts"]],
            [["a", "b"], ["a", "c"], ["b", "c"]],
        )

    def test_empty_and_single_lesson(self):
        self.assertEqual(
            analyze()["summary"],
            {"lesson_count": 0, "active_lesson_count": 0, "conflict_count": 0},
        )
        self.assertEqual(analyze(lesson("a"))["conflicts"], [])
