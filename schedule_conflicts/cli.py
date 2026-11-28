"""Command line interface: JSON file -> conflict analysis -> JSON report."""

import argparse
import json
import sys
from pathlib import Path

from .html_report import render_html
from .json_io import ScheduleError, analyze_schedule, load_schedule


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Найти пересечения занятий преподавателей и учеников"
    )
    parser.add_argument("--input", required=True, type=Path, help="Расписание в JSON")
    parser.add_argument("--output", type=Path, help="JSON-отчёт; по умолчанию — stdout")
    parser.add_argument("--html", type=Path, help="Дополнительно сохранить HTML-отчёт")
    parser.add_argument(
        "--fail-on-conflicts",
        action="store_true",
        help="Вернуть код 1 при найденных конфликтах (отчёт сохраняется)",
    )
    args = parser.parse_args(argv)
    try:
        paths = [
            path.resolve() for path in (args.input, args.output, args.html) if path
        ]
        if len(set(paths)) != len(paths):
            raise ScheduleError(
                "Входной файл, JSON-отчёт и HTML-отчёт должны различаться"
            )
        lessons = load_schedule(args.input)
        result = analyze_schedule(lessons)
        serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        html = (
            render_html(lessons, result, source_name=args.input.name)
            if args.html
            else None
        )
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized, encoding="utf-8")
        if args.html:
            args.html.parent.mkdir(parents=True, exist_ok=True)
            args.html.write_text(html, encoding="utf-8")
        if not args.output:
            sys.stdout.write(serialized)
    except (ScheduleError, OSError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    return int(args.fail_on_conflicts and result["summary"]["conflict_count"] > 0)
