"""Weekly interval logic adapted from BestUm's schedule_conflicts.py.

Source and scope of extraction: docs/ORIGIN.md.
This module has no dependency on BestUm, storage, bots or the current date.
"""

from dataclasses import dataclass
from itertools import combinations

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEK_MINUTES = 7 * 24 * 60


@dataclass(frozen=True)
class Lesson:
    """A validated weekly lesson; construct from JSON with parse_schedule()."""

    id: str
    teacher_id: str
    student_id: str
    day: str
    time: str
    duration: int
    status: str = "scheduled"

    @property
    def start_minute(self) -> int:
        hour, minute = map(int, self.time.split(":"))
        return DAYS.index(self.day) * 1440 + hour * 60 + minute


@dataclass(frozen=True)
class Conflict:
    lesson_ids: tuple[str, str]
    reasons: tuple[str, ...]


def _weekly_overlap(
    start: int, duration: int, other_start: int, other_duration: int
) -> bool:
    """Compare half-open intervals, including the neighboring weekly copies."""
    return any(
        start < shifted + other_duration and shifted < start + duration
        for shifted in (
            other_start - WEEK_MINUTES,
            other_start,
            other_start + WEEK_MINUTES,
        )
    )


def find_conflicts(lessons: tuple[Lesson, ...]) -> tuple[Conflict, ...]:
    """Find each conflicting pair once, for teachers and individual students.

    Use validated lessons returned by parse_schedule() or load_schedule().
    Adjacent lessons are allowed. Cancelled lessons do not reserve any time.
    """
    active = [lesson for lesson in lessons if lesson.status == "scheduled"]
    conflicts = []
    for left, right in combinations(active, 2):
        reasons = []
        if left.teacher_id == right.teacher_id:
            reasons.append("teacher")
        if left.student_id == right.student_id:
            reasons.append("student")
        if reasons and _weekly_overlap(
            left.start_minute, left.duration, right.start_minute, right.duration
        ):
            conflicts.append(Conflict((left.id, right.id), tuple(reasons)))
    return tuple(conflicts)
