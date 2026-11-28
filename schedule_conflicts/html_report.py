"""Render a self-contained HTML report from a validated schedule and analysis."""

from html import escape

from .core import DAYS, Lesson

DAY_NAMES = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")

STYLE = """
:root { color-scheme: light; --ink:#17243b; --muted:#5c687b; --line:#dce2ea;
  --accent:#444cd5; --red:#a7353d; --red-bg:#fff1f1; --green:#226449; }
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
body { margin:0; background:#f5f6f8; color:var(--ink);
  font:16px/1.55 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
a { color:var(--accent); text-underline-offset:3px; }
a:focus-visible { outline:3px solid #8f98ff; outline-offset:4px; }
.wrap { width:min(1120px,calc(100% - 48px)); margin:auto; }
.top { border-bottom:1px solid var(--line); background:#fff; }
.top .wrap { display:flex; flex-wrap:wrap; gap:16px; align-items:center;
  justify-content:space-between; padding:20px 0; }
.brand { font-weight:750; letter-spacing:-.4px; }
.brand span { color:var(--accent); }
nav { display:flex; gap:22px; font-size:14px; }
nav a { color:var(--muted); text-decoration:none; }
main { padding:44px 0 32px; }
.eyebrow { margin:0 0 8px; text-transform:uppercase; letter-spacing:1.8px;
  font-size:12px; font-weight:700; color:var(--accent); }
h1 { font-size:clamp(30px,5vw,46px); letter-spacing:-1.7px; line-height:1.15;
  margin:0 0 14px; }
.intro { max-width:720px; color:var(--muted); margin:0; }
.source { margin:12px 0 0; font-size:13px; color:var(--muted); overflow-wrap:anywhere; }
.stats { display:grid; grid-template-columns:repeat(3,1fr); gap:16px; margin:28px 0 22px; }
.stat { background:#fff; padding:22px 24px; border:1px solid var(--line);
  border-radius:14px; }
.stat span { display:block; font-size:13px; color:var(--muted); }
.stat strong { display:block; font-size:36px; letter-spacing:-1px; margin-top:6px; }
.stat.alert strong { color:var(--red); }
.notice { border-radius:12px; padding:16px 20px; background:#eaf5ef;
  color:var(--green); border-left:4px solid var(--green); }
.notice.alert { background:var(--red-bg); color:var(--red); border-color:var(--red); }
.notice strong { display:block; }
.notice p { margin:3px 0 0; font-size:14px; }
section { margin-top:36px; scroll-margin-top:20px; }
.section-head { display:flex; flex-wrap:wrap; gap:8px 20px; align-items:baseline;
  justify-content:space-between; margin-bottom:14px; }
h2 { font-size:23px; letter-spacing:-.5px; margin:0; }
.section-head p { color:var(--muted); font-size:13px; margin:0; }
.conflicts { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
.conflict { background:#fff; border:1px solid #ebcfd1; border-radius:14px; padding:22px; }
.conflict h3 { font-size:15px; color:var(--red); margin:0 0 14px; }
.pair { display:grid; gap:10px; margin:0 0 14px; }
.pair a { font-weight:650; overflow-wrap:anywhere; }
.pair span { display:block; color:var(--muted); font-size:13px; margin-top:2px; }
.reason { margin:0; color:var(--muted); font-size:13px; overflow-wrap:anywhere; }
.reason + .reason { margin-top:4px; }
.empty { background:#fff; border:1px dashed var(--line); padding:22px;
  border-radius:14px; color:var(--muted); }
.table-wrap { overflow-x:auto; border:1px solid var(--line); border-radius:14px;
  background:#fff; }
table { width:100%; border-collapse:collapse; font-size:14px; }
caption { text-align:left; padding:16px 18px; font-weight:650; }
th { text-align:left; font-weight:600; color:var(--muted); font-size:12px;
  padding:12px 18px; border-top:1px solid var(--line); background:#f9fafc; }
td { padding:16px 18px; border-top:1px solid var(--line); vertical-align:top; }
td:first-child { font-weight:650; }
td small { display:block; font-size:12px; font-weight:400; color:var(--muted); }
td .identifier { overflow-wrap:anywhere; }
tr.conflicting { background:var(--red-bg); }
tr.cancelled { color:var(--muted); background:#f7f8fa; }
tr:target { outline:2px solid var(--accent); outline-offset:-2px; }
.badge { display:inline-block; border-radius:6px; padding:3px 8px; font-size:12px;
  white-space:nowrap; background:#edf5f0; color:var(--green); }
.badge.alert { background:#f9dfe1; color:var(--red); }
.badge.cancelled { background:#e9edf2; color:var(--muted); }
.note { font-size:13px; color:var(--muted); margin:12px 0 0; }
footer { display:flex; flex-wrap:wrap; gap:12px; justify-content:space-between;
  border-top:1px solid var(--line); margin-top:36px; padding-top:20px;
  color:var(--muted); font-size:13px; }
footer p { margin:0; }
@media (max-width:640px) {
  .wrap { width:calc(100% - 28px); } main { padding-top:28px; }
  .stats { gap:8px; } .stat { padding:16px 12px; } .stat strong { font-size:28px; }
  .stat span { font-size:12px; } .conflicts { grid-template-columns:1fr; }
  th,td { padding:12px; } table { min-width:680px; }
}
@media print {
  body { background:#fff; font-size:11pt; } .wrap { width:100%; }
  nav { display:none; } main { padding-top:20px; }
  .stat,.conflict { break-inside:avoid; } .table-wrap { overflow:visible; }
  table { min-width:0; } a { color:inherit; text-decoration:none; }
  tr { break-inside:avoid; } thead { display:table-header-group; }
}
"""


def _period(lesson: Lesson) -> str:
    """Show the ending day explicitly when the interval crosses midnight."""
    end = (lesson.start_minute + lesson.duration) % (7 * 1440)
    end_day, minute = divmod(end, 1440)
    hour, minute = divmod(minute, 60)
    start_day = DAYS.index(lesson.day)
    end_time = f"{hour:02}:{minute:02}"
    if start_day == end_day:
        return f"{DAY_NAMES[start_day]}, {lesson.time}–{end_time}"
    return f"{DAY_NAMES[start_day]}, {lesson.time} — {DAY_NAMES[end_day]}, {end_time}"


def render_html(lessons: tuple[Lesson, ...], report: dict, *, source_name: str) -> str:
    """Render lessons and the result of analyze_schedule() for those lessons.

    All input-derived strings are escaped. IDs in fragment links are generated
    from positions, rather than taken from untrusted lesson identifiers.
    """
    summary = report["summary"]
    conflicts = report["conflicts"]
    by_id = {lesson.id: lesson for lesson in lessons}
    anchors = {lesson.id: f"lesson-{index}" for index, lesson in enumerate(lessons, 1)}
    conflicting_ids = {
        identifier for conflict in conflicts for identifier in conflict["lesson_ids"]
    }
    if conflicts:
        notice_title = "В расписании есть пересечения"
        notice_text = "Проверьте отмеченные занятия: у участников совпадает время."
    elif not summary["active_lesson_count"]:
        notice_title = "Нет активных занятий для проверки"
        notice_text = (
            "Добавьте занятия со статусом scheduled, чтобы проверить расписание."
        )
    else:
        notice_title = "Пересечений не найдено"
        notice_text = "Активные занятия преподавателей и учеников не пересекаются."

    cards = []
    for number, conflict in enumerate(conflicts, 1):
        left, right = (by_id[identifier] for identifier in conflict["lesson_ids"])
        pair = "".join(
            f'<div><a href="#{anchors[lesson.id]}">{escape(lesson.id)}</a>'
            f"<span>{_period(lesson)} · {lesson.duration} мин</span></div>"
            for lesson in (left, right)
        )
        reasons = []
        if "teacher" in conflict["reasons"]:
            reasons.append(f"Общий преподаватель: {escape(left.teacher_id)}")
        if "student" in conflict["reasons"]:
            reasons.append(f"Общий ученик: {escape(left.student_id)}")
        explanations = "".join(f'<p class="reason">{text}</p>' for text in reasons)
        cards.append(
            f'<article class="conflict"><h3>Пересечение {number:02}</h3>'
            f'<div class="pair">{pair}</div>{explanations}</article>'
        )
    conflict_content = (
        '<div class="conflicts">' + "".join(cards) + "</div>"
        if cards
        else '<p class="empty">Конфликтующих пар нет.</p>'
    )

    rows = []
    for lesson in sorted(lessons, key=lambda item: item.start_minute):
        if lesson.status == "cancelled":
            row_class, badge_class, status = "cancelled", "cancelled", "Отменено"
        elif lesson.id in conflicting_ids:
            row_class, badge_class, status = "conflicting", "alert", "Пересечение"
        else:
            row_class, badge_class, status = "", "", "Без пересечений"
        rows.append(
            f'<tr id="{anchors[lesson.id]}" class="{row_class}">'
            f'<td><span class="identifier">{escape(lesson.id)}</span></td>'
            f"<td>{_period(lesson)}</td>"
            f'<td><span class="identifier">{escape(lesson.teacher_id)}</span>'
            f'<small>Преподаватель</small><span class="identifier">'
            f"{escape(lesson.student_id)}</span><small>Ученик</small></td>"
            f'<td>{lesson.duration} мин</td><td><span class="badge {badge_class}">'
            f"{status}</span></td></tr>"
        )
    schedule_content = (
        "".join(rows) or '<tr><td colspan="5">Занятий пока нет.</td></tr>'
    )
    alert = "alert" if conflicts else ""
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Отчёт по расписанию — Schedule Conflicts</title>
<style>{STYLE}</style>
</head>
<body>
<header class="top"><div class="wrap">
<div class="brand">Schedule <span>Conflicts</span></div>
<nav aria-label="Разделы отчёта"><a href="#conflicts">Пересечения</a>
<a href="#schedule">Расписание</a></nav></div></header>
<main class="wrap">
<p class="eyebrow">Проверка недельного расписания</p>
<h1>Отчёт по расписанию</h1>
<p class="intro">Отчёт показывает, где преподаватель или ученик записан
на несколько занятий одновременно.</p>
<p class="source">Источник: {escape(source_name)}</p>
<div class="stats" aria-label="Сводка">
<div class="stat"><span>Всего занятий</span><strong>{summary["lesson_count"]}</strong></div>
<div class="stat"><span>Активных</span><strong>{summary["active_lesson_count"]}</strong></div>
<div class="stat {alert}"><span>Конфликтующих пар</span>
<strong>{summary["conflict_count"]}</strong></div></div>
<div class="notice {alert}"><strong>{notice_title}</strong><p>{notice_text}</p></div>
<section id="conflicts"><div class="section-head"><h2>Пересечения</h2>
<p>Одна карточка — одна пара занятий</p></div>{conflict_content}</section>
<section id="schedule"><div class="section-head"><h2>Расписание</h2>
<p>Занятия по порядку от понедельника к воскресенью</p></div>
<div class="table-wrap" tabindex="0" role="region" aria-label="Таблица расписания">
<table><caption>Занятия из входного файла</caption><thead><tr>
<th scope="col">Занятие</th><th scope="col">День и время</th>
<th scope="col">Участники</th><th scope="col">Длительность</th>
<th scope="col">Статус</th></tr></thead><tbody>{schedule_content}</tbody></table></div>
<p class="note">Отменённые занятия не занимают время.
Занятия вплотную друг к другу не считаются пересечением.</p></section>
<footer><p>Недельное расписание · единый часовой пояс</p>
<p>Основано на логике <a href="https://best-um.ru/about_new/">BestUm</a></p></footer>
</main></body></html>
"""
