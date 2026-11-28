"""Command line interface: JSON file -> conflict analysis -> JSON report."""

import argparse
import json
import sys
from pathlib import Path

from .json_io import ScheduleError, analyze_schedule, load_schedule


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Найти пересечения занятий преподавателей и учеников"
    )
    parser.add_argument("--input", required=True, type=Path, help="Расписание в JSON")
    parser.add_argument("--output", type=Path, help="JSON-отчёт; по умолчанию — stdout")
    parser.add_argument(
        "--fail-on-conflicts",
        action="store_true",
        help="Вернуть код 1 при найденных конфликтах (отчёт сохраняется)",
    )
    args = parser.parse_args(argv)
    try:
        if args.output and args.input.resolve() == args.output.resolve():
            raise ScheduleError("Входной файл и файл отчёта должны различаться")
        result = analyze_schedule(load_schedule(args.input))
        serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized, encoding="utf-8")
        else:
            sys.stdout.write(serialized)
    except (ScheduleError, OSError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    return int(args.fail_on_conflicts and result["summary"]["conflict_count"] > 0)
