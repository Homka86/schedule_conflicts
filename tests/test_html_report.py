import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from schedule_conflicts import analyze_schedule, load_schedule, parse_schedule
from schedule_conflicts.html_report import render_html

ROOT = Path(__file__).resolve().parents[1]


class ReportInspector(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = []
        self.local_links = []
        self.rows = []
        self.conflict_cards = 0
        self.resource_tags = []
        self.strong_text = []
        self.in_strong = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and attrs.get("href", "").startswith("#"):
            self.local_links.append(attrs["href"][1:])
        if tag == "tr" and "id" in attrs:
            self.rows.append(attrs)
        if tag == "article" and attrs.get("class") == "conflict":
            self.conflict_cards += 1
        if tag in ("script", "link", "img", "iframe"):
            self.resource_tags.append(tag)
        if tag == "strong":
            self.in_strong = True

    def handle_endtag(self, tag):
        if tag == "strong":
            self.in_strong = False

    def handle_data(self, data):
        if self.in_strong:
            self.strong_text.append(data)


def render_document(document, source_name="example.json"):
    lessons = parse_schedule(document)
    return render_html(lessons, analyze_schedule(lessons), source_name=source_name)


class HtmlReportTests(unittest.TestCase):
    def test_example_matches_json_analysis_and_highlights_only_affected_lessons(self):
        lessons = load_schedule(ROOT / "data/schedule.json")
        html = render_html(
            lessons, analyze_schedule(lessons), source_name="schedule.json"
        )
        parsed = ReportInspector(html)
        self.assertEqual(parsed.strong_text[:3], ["5", "4", "2"])
        self.assertEqual(len(parsed.rows), 5)
        self.assertEqual(parsed.conflict_cards, 2)
        self.assertEqual(sum(row["class"] == "conflicting" for row in parsed.rows), 3)
        self.assertEqual(sum(row["class"] == "cancelled" for row in parsed.rows), 1)
        self.assertIn("Общий преподаватель: teacher-1", html)
        self.assertIn("Общий ученик: student-1", html)
        self.assertIn("Источник: schedule.json", html)
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        self.assertTrue(set(parsed.local_links) <= set(parsed.ids))

    def test_valid_schedule_has_success_state(self):
        lessons = load_schedule(ROOT / "data/schedule_valid.json")
        html = render_html(lessons, analyze_schedule(lessons), source_name="valid.json")
        self.assertIn("Пересечений не найдено", html)
        self.assertEqual(ReportInspector(html).conflict_cards, 0)
        self.assertNotIn('class="conflicting"', html)

    def test_empty_and_cancelled_only_schedules_have_no_active_state(self):
        document = json.loads((ROOT / "data/schedule.json").read_text())
        cancelled = document["lessons"][-1]
        for lessons in ([], [cancelled]):
            with self.subTest(lessons=lessons):
                html = render_document({"schema_version": 1, "lessons": lessons})
                self.assertIn("Нет активных занятий для проверки", html)
                self.assertEqual(len(ReportInspector(html).rows), len(lessons))
        self.assertIn(
            "Занятий пока нет.", render_document({"schema_version": 1, "lessons": []})
        )

    def test_untrusted_identifiers_and_source_name_are_text(self):
        document = json.loads((ROOT / "data/schedule_valid.json").read_text())
        left, right = document["lessons"]
        left["id"] = '<script>alert("id")</script>'
        left["teacher_id"] = '<img src=x onerror="alert(1)">'
        right["teacher_id"] = left["teacher_id"]
        right["student_id"] = left["student_id"] = '<b id="injected">ученик</b>'
        right["time"] = "12:30"
        html = render_document(document, '</p><script>alert("source")</script>')
        parsed = ReportInspector(html)
        self.assertEqual(parsed.resource_tags, [])
        self.assertNotIn("injected", parsed.ids)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;img", html)
        self.assertIn("&lt;b id=&quot;injected&quot;&gt;", html)
        self.assertTrue(set(parsed.local_links) <= set(parsed.ids))

    def test_both_reasons_are_explained_in_one_card(self):
        document = json.loads((ROOT / "data/schedule_valid.json").read_text())
        document["lessons"][1]["time"] = "12:30"
        html = render_document(document)
        self.assertEqual(ReportInspector(html).conflict_cards, 1)
        self.assertIn("Общий преподаватель: teacher-1", html)
        self.assertIn("Общий ученик: student-1", html)

    def test_period_shows_midnight_and_week_boundary(self):
        document = json.loads((ROOT / "data/schedule_valid.json").read_text())
        document["lessons"][0].update(day="sun", time="23:30", duration=90)
        document["lessons"][1].update(day="mon", time="00:15")
        html = render_document(document)
        self.assertIn("Вс, 23:30 — Пн, 01:00", html)
        self.assertEqual(ReportInspector(html).conflict_cards, 1)

    def test_schedule_sorted_by_start_not_input_order(self):
        document = json.loads((ROOT / "data/schedule_valid.json").read_text())
        document["lessons"].reverse()
        html = render_document(document)
        self.assertLess(html.index('id="lesson-2"'), html.index('id="lesson-1"'))

    def test_standalone_report_has_no_external_resources(self):
        html = render_document({"schema_version": 1, "lessons": []})
        self.assertEqual(ReportInspector(html).resource_tags, [])
        self.assertIn('<meta charset="utf-8">', html)
        self.assertIn('<html lang="ru">', html)
        self.assertIn("@media (max-width:640px)", html)
        self.assertIn("@media print", html)
