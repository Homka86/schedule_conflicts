"""Strict JSON input validation and a JSON-compatible analysis result."""

import json
import re
from pathlib import Path

from .core import DAYS, Lesson, find_conflicts

REQUIRED_FIELDS = {"id", "teacher_id", "student_id", "day", "time", "duration"}
TIME_PATTERN = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


class ScheduleError(ValueError):
    """An invalid input file or an unsupported schedule format."""


def _check_fields(
    value: dict, required: set[str], optional: set[str], location: str
) -> None:
    missing = required - value.keys()
    if missing:
        raise ScheduleError(
            f"{location}: отсутствуют поля {', '.join(sorted(missing))}"
        )
    unknown = value.keys() - required - optional
    if unknown:
        raise ScheduleError(
            f"{location}: неизвестные поля {', '.join(sorted(unknown))}"
        )


def _identifier(value: object, location: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ScheduleError(
            f"{location}: ожидается непустая строка без пробелов по краям"
        )
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise ScheduleError(f"{location}: недопустимые символы Unicode") from error
    return value


def parse_schedule(data: object) -> tuple[Lesson, ...]:
    """Validate the whole document before checking any lessons."""
    if not isinstance(data, dict):
        raise ScheduleError("Расписание: ожидается JSON-объект")
    _check_fields(data, {"schema_version", "lessons"}, set(), "Расписание")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ScheduleError("schema_version: поддерживается только целое число 1")
    if not isinstance(data["lessons"], list):
        raise ScheduleError("lessons: ожидается массив занятий")

    lessons = []
    seen_ids = set()
    for index, item in enumerate(data["lessons"]):
        location = f"lessons[{index}]"
        if not isinstance(item, dict):
            raise ScheduleError(f"{location}: ожидается объект занятия")
        _check_fields(item, REQUIRED_FIELDS, {"status"}, location)
        identifiers = {
            field: _identifier(item[field], f"{location}.{field}")
            for field in ("id", "teacher_id", "student_id")
        }
        if identifiers["id"] in seen_ids:
            raise ScheduleError(f"{location}.id: повторяющийся ID {identifiers['id']}")
        seen_ids.add(identifiers["id"])
        if item["day"] not in DAYS:
            raise ScheduleError(f"{location}.day: допустимы {', '.join(DAYS)}")
        if not isinstance(item["time"], str) or not TIME_PATTERN.fullmatch(
            item["time"]
        ):
            raise ScheduleError(
                f"{location}.time: ожидается время HH:MM от 00:00 до 23:59"
            )
        if type(item["duration"]) is not int or not 1 <= item["duration"] <= 1440:
            raise ScheduleError(
                f"{location}.duration: ожидается целое число от 1 до 1440"
            )
        status = item.get("status", "scheduled")
        if status not in ("scheduled", "cancelled"):
            raise ScheduleError(f"{location}.status: допустимы scheduled и cancelled")
        lessons.append(
            Lesson(
                **identifiers,
                day=item["day"],
                time=item["time"],
                duration=item["duration"],
                status=status,
            )
        )
    return tuple(lessons)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScheduleError(f"JSON: повторяющееся поле {key}")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ScheduleError(f"JSON: недопустимое значение {value}")


def load_schedule(path: str | Path) -> tuple[Lesson, ...]:
    """Read UTF-8 (also UTF-8 with BOM, common on Windows)."""
    try:
        with Path(path).open(encoding="utf-8-sig") as source:
            data = json.load(
                source,
                object_pairs_hook=_unique_object,
                parse_constant=_invalid_constant,
            )
    except json.JSONDecodeError as error:
        raise ScheduleError(
            f"Некорректный JSON: строка {error.lineno}, столбец {error.colno}: {error.msg}"
        ) from error
    except UnicodeError as error:
        raise ScheduleError("Входной файл должен быть сохранён в UTF-8") from error
    return parse_schedule(data)


def analyze_schedule(lessons: tuple[Lesson, ...]) -> dict:
    """Return a serializable report. Conflict count means pairs, not reasons."""
    conflicts = find_conflicts(lessons)
    return {
        "schema_version": 1,
        "summary": {
            "lesson_count": len(lessons),
            "active_lesson_count": sum(x.status == "scheduled" for x in lessons),
            "conflict_count": len(conflicts),
        },
        "conflicts": [
            {"lesson_ids": list(x.lesson_ids), "reasons": list(x.reasons)}
            for x in conflicts
        ],
    }
