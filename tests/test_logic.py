from datetime import date, datetime

from rudn.core import config, tasks, timeutil as tu
from rudn.core.ui import clip_html


def test_schedule_config_is_valid_and_has_official_pairs():
    cfg = config.schedule()
    assert cfg.week_anchor == date(2026, 10, 26) and cfg.anchor_is_upper
    for code, lessons in cfg.days.items():
        for l in lessons:
            assert l.weeks in ("both", "upper", "lower"), (code, l)
            assert l.time and l.subject, (code, l)
    tue = [(l.time, l.subject, l.weeks) for l in cfg.days["ВТ"]]
    # ТУИС 03.12.2026: практика физики во вторник каждую неделю; лекция — по нижней
    assert ("16:30–17:50", "Физика", "both") in tue
    assert ("19:30–20:50", "Физика", "lower") in tue


def test_week_types():
    assert tu.week_type(date(2026, 10, 26)) == "upper"
    assert tu.week_type(date(2026, 11, 1)) == "upper"
    assert tu.week_type(date(2026, 11, 2)) == "lower"
    assert tu.week_type(date(2026, 10, 19)) == "lower"


def test_sunday_shows_next_week():
    assert tu.default_week_monday(date(2026, 11, 1)) == date(2026, 11, 2)
    assert tu.default_week_monday(date(2026, 10, 31)) == date(2026, 10, 26)
    assert tu.default_week_monday(date(2026, 10, 26)) == date(2026, 10, 26)


def test_parse_user_date():
    ref = date(2026, 10, 26)
    assert tu.parse_user_date("15.01", ref) == date(2027, 1, 15)
    assert tu.parse_user_date("28.10", ref) == date(2026, 10, 28)
    assert tu.parse_user_date("15.01.2027", ref) == date(2027, 1, 15)
    assert tu.parse_user_date("2027-01-15", ref) == date(2027, 1, 15)
    assert tu.parse_user_date("31.02", ref) is None
    assert tu.parse_user_date("привет", ref) is None


def test_deadline_grouping():
    today = date(2026, 10, 26)
    data = {"subjects": [{"name": "Химия"}], "homework": []}
    for offset, kind in [(-2, "hw"), (0, "lab"), (1, "hw"), (5, "lab"), (20, "hw")]:
        tasks.new_item(data, kind, 0, f"t{offset}", date.fromordinal(today.toordinal() + offset))
    tasks.new_item(data, "hw", 0, "nodate", None)
    tasks.new_item(data, "exam", 0, "экзамен", date(2026, 10, 27))
    done = tasks.new_item(data, "hw", 0, "done", today)
    tasks.mark_done(done)
    groups = tasks.group_deadlines(tasks.open_items(data), today)
    assert [g[0] for g in groups] == ["overdue", "today", "tomorrow", "week", "later", "nodate"]
    assert all(len(g[2]) == 1 for g in groups)
    counts = tasks.urgent_counts(data, today)
    assert counts["overdue"] == 1 and counts["today"] == 1
    assert [i["text"] for i in tasks.upcoming_exams(data, today)] == ["экзамен"]
    assert "done_at" in done
    tasks.mark_done(done, False)
    assert "done_at" not in done


def test_clip_html_keeps_tags():
    text = "\n".join(f"<b>строка {i}</b>" for i in range(1000))
    clipped = clip_html(text)
    assert len(clipped) <= 3900
    assert clipped.count("<b>") == clipped.count("</b>")
    long_line = "<b>" + "x" * 5000 + "</b>"
    assert "<b>" not in clip_html(long_line)


def test_lesson_state():
    moment = datetime(2026, 10, 26, 10, 0, tzinfo=tu.MSK)
    assert tu.lesson_state("09:00 – 10:20", moment) == "now"
    assert tu.lesson_state("10:30 – 11:50", moment) == "future"
    assert tu.lesson_state("08:00 – 09:20", moment) == "past"


def test_economics_is_every_thursday_in_person():
    cfg = config.schedule()
    thu = [(l.time, l.subject, l.weeks) for l in cfg.days["ЧТ"]]
    assert ("16:30–17:50", "Экономика", "both") in thu
    assert all(l.subject != "Экономика" for l in cfg.days["СБ"])
    # 19.11.2026 — четверг нижней недели; 29.10 — четверг верхней
    for day in (date(2026, 11, 19), date(2026, 10, 29)):
        econ = [l for l in tu.lessons_for(day) if l.subject == "Экономика"]
        assert len(econ) == 1 and econ[0].time == "16:30–17:50"
        assert "213" in econ[0].place and "219" not in econ[0].place
    assert all(l.subject != "Экономика" for l in tu.lessons_for(date(2026, 10, 31)))
    from rudn.features.schedule import day_lines
    text = "\n".join(
        day_lines({"homework": []}, date(2026, 11, 19), datetime(2026, 11, 19, 12, 0, tzinfo=tu.MSK), detailed=True)
    )
    assert "Экономика" in text and "16:30–17:50" in text
    assert "213" in text and "219" not in text

def test_math_seminar_friday_lower_week_room_147():
    cfg = config.schedule()
    fri = [(l.time, l.subject, l.place, l.weeks) for l in cfg.days["ПТ"]]
    assert ("13:30–14:50", "Математика", "ЕГФ ауд. 147", "lower") in fri
    # лекция по математике остаётся дистанционной
    thu = [(l.time, l.subject, l.place, l.weeks) for l in cfg.days["ЧТ"]]
    assert ("19:30–20:50", "Математика", "лек (ДОТ)", "upper") in thu
    # 20.11.2026 и 04.12.2026 — пятницы нижней недели; 27.11 — верхней, семинара нет
    for day in (date(2026, 11, 20), date(2026, 12, 4)):
        math = [l for l in tu.lessons_for(day) if l.subject == "Математика"]
        assert len(math) == 1 and math[0].time == "13:30–14:50"
        assert math[0].place == "ЕГФ ауд. 147"
    assert all(l.subject != "Математика" for l in tu.lessons_for(date(2026, 11, 27)))
    from rudn.features.schedule import day_lines
    text = "\n".join(
        day_lines({"homework": []}, date(2026, 11, 20), datetime(2026, 11, 20, 12, 0, tzinfo=tu.MSK), detailed=True)
    )
    assert "Математика" in text and "13:30–14:50" in text
    assert "147" in text and "404" not in text



def test_week_parity_matches_tuis_30_11_lower():
    assert tu.week_type(date(2026, 11, 30)) == "lower"
    assert tu.week_type(date(2026, 12, 3)) == "lower"
    assert tu.week_type(date(2026, 12, 7)) == "upper"


def test_thu_2026_12_03_matches_tuis():
    """Главный экран 03.12.2026 (нижний четверг) — снимок ТУИС 03.12.2026."""
    from rudn.features.schedule import day_lines, summary

    tu.set_now(datetime(2026, 12, 3, 9, 0, tzinfo=tu.MSK))
    try:
        lessons = tu.lessons_for(date(2026, 12, 3))
        got = [(l.time, l.subject, l.place, l.weeks) for l in lessons]
        assert got == [
            ("10:30–11:50", "Основы военной подготовки / БЖД", "ВПМ-1", "both"),
            ("12:00–14:10", "Медицинская информатика", "лаб ЕГФ ауд. 452", "both"),
            ("16:30–17:50", "Экономика", "ГК ауд. 213", "both"),
            ("18:00–19:20", "Химия биогенных элементов", "лаб (ДОТ)", "both"),
        ]
        text = "\n".join(day_lines({"homework": []}, date(2026, 12, 3), datetime(2026, 12, 3, 9, 0, tzinfo=tu.MSK), detailed=True))
        assert "10:30–11:50  Основы военной подготовки / БЖД · ВПМ-1" in text
        assert "12:00–14:10  Медицинская информатика · лаб ЕГФ ауд. 452" in text
        assert "16:30–17:50  Экономика · ГК ауд. 213" in text
        assert "18:00–19:20  Химия биогенных элементов · онлайн" in text
        assert "ДОТ" not in text
        home = "\n".join(summary(type("Ctx", (), {})()))
        assert "10:30–11:50  Основы военной подготовки · ВПМ-1" in home
        assert "Экономика · ГК ауд. 213" in home
        assert "Химия биогенных элементов · онлайн" in home
    finally:
        tu.set_now(None)
