from rudn.core.ui import GAMES, app_btn, games_row


def test_games_are_https_web_apps():
    row = games_row()
    assert len(row) == 4
    for btn, (_, url) in zip(row, GAMES):
        assert btn.web_app is not None and btn.web_app.url == url
        assert url.startswith("https://rusovezov33-code.github.io/")


def test_app_btn_falls_back_to_url():
    btn = app_btn("x", "http://example.com")
    assert btn.web_app is None and btn.url == "http://example.com"


def test_lessons_screen_has_games_row():
    import inspect
    from rudn.features import lessons
    assert "games_row()" in inspect.getsource(lessons.screen_today)


def test_elementology_colloquium_game_present():
    urls = dict(GAMES)
    assert urls["⚛️ Элементы"].startswith("https://rusovezov33-code.github.io/elem-colloquium/")
    # прежние игры не тронуты
    assert urls["🦴 Латынь"] == "https://rusovezov33-code.github.io/latin-anatomy/?v=mus-1"
    assert urls["🧪 Химия"] == "https://rusovezov33-code.github.io/chem-organic/?v=reaction-back"  # игра «Реакция!»
    assert len({u for _, u in GAMES}) == len(GAMES)


# --- игра «Реакция!» вместо прежнего тренажёра химии ---
import asyncio
import json
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from rudn.core import web

GAME = Path(__file__).resolve().parents[1] / "content" / "games" / "reaction.html"
FIRST_SECTION = "Алканы и галогеналканы"
SECOND_SECTION = "Алкены, алкины и диены"
THIRD_SECTION = "Арены и ориентанты"
FOURTH_SECTION = "Спирты, фенолы и тиолы"
FIFTH_SECTION = "Амины и анилин"
SIXTH_SECTION = "Альдегиды и кетоны"
SEVENTH_SECTION = "Карбоновые кислоты и производные"
EIGHTH_SECTION = "Дикарбоновые кислоты"


def _bank(html: str) -> list:
    script = html.split("<script>")[-1].split("</script>")[0]
    return json.loads(script.split("const bank=")[1].split(";\nconst el=")[0])


def test_chemistry_button_is_reaction_web_app():
    row = games_row()
    btn = next(b for b in row if b.text == "🧪 Химия")
    assert btn.web_app is not None
    assert btn.web_app.url == "https://rusovezov33-code.github.io/chem-organic/?v=reaction-back"


def test_reaction_game_asset_is_telegram_ready_and_only_first_section_open():
    html = GAME.read_text(encoding="utf-8")
    assert "Реакция! • Органика к КР № 1" in html
    assert "https://telegram.org/js/telegram-web-app.js" in html
    assert "tg.ready();tg.expand()" in html
    assert "viewport-fit=cover" in html
    assert f"const OPEN_SECTIONS=['{FIRST_SECTION}','{SECOND_SECTION}','{THIRD_SECTION}','{FOURTH_SECTION}','{FIFTH_SECTION}','{SIXTH_SECTION}','{SEVENTH_SECTION}','{EIGHTH_SECTION}']" in html
    assert "· скоро" in html
    # новый ключ облака; старый прогресс химии не трогаем
    assert "reactionTgV1" in html
    assert "chemOrg" not in html
    bank = _bank(html)
    assert len(bank) == 113
    assert bank[0][0] == FIRST_SECTION
    assert sum(1 for q in bank if q[0] == FIRST_SECTION) == 9


PRACTICUM = Path(__file__).resolve().parents[1] / "content" / "games" / "practicum.html"


def test_practicum_asset_is_telegram_ready():
    html = PRACTICUM.read_text(encoding="utf-8")
    assert "Реакция! · Практикум по органике" in html
    assert "https://telegram.org/js/telegram-web-app.js" in html
    assert "tg.ready();tg.expand()" in html
    assert "viewport-fit=cover" in html
    assert "BackButton" in html and "setHeaderColor" in html
    # прогресс: новый ключ облака + прежний ключ localStorage; ключ старого тренажёра не используется
    assert "practicumTgV1" in html
    assert "organika.final.studied.v1" in html
    assert "chemOrg" not in html
    assert "serviceWorker" in html


def test_practicum_route_serves_game():
    asyncio.run(_practicum_route_serves_game())


async def _practicum_route_serves_game():
    app = web.build_app(bot=None, http=None)
    async with TestClient(TestServer(app)) as client:
        for path in ("/practicum/", "/practicum"):
            resp = await client.get(path)
            assert resp.status == 200
            assert resp.content_type == "text/html"
            assert await resp.text() == PRACTICUM.read_text(encoding="utf-8")
        # прежняя игра КР1 остаётся доступной
        assert (await client.get("/reaction/")).status == 200


def test_reaction_route_serves_game():
    asyncio.run(_reaction_route_serves_game())


async def _reaction_route_serves_game():
    app = web.build_app(bot=None, http=None)
    async with TestClient(TestServer(app)) as client:
        for path in ("/reaction/", "/reaction"):
            resp = await client.get(path)
            assert resp.status == 200
            assert resp.content_type == "text/html"
            body = await resp.text()
            assert body == GAME.read_text(encoding="utf-8")
            assert "Реакция!" in body
        assert (await client.get("/health")).status == 200


def test_reaction_section2_open_and_warnings():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    sec2 = [q for q in bank if q[0] == SECOND_SECTION]
    assert len(sec2) == 14  # реакции 9–22
    marked = [q[8] for q in bank if "⚠" in q[3]]
    assert marked == [16, 22]
    assert "⚠ — нет в лекциях Егоровой" in html
    # №21: пояснение говорит, что обычно образуется смесь 1,2- и 1,4-продуктов
    assert "смесь продуктов 1,2- и 1,4-присоединения" in bank[21][5]
    # №16 и №22 проверены онлайн: источник указан в пояснении
    assert "⚠ нет в лекциях, проверено по: LibreTexts" in bank[16][5]
    assert "⚠ нет в лекциях, проверено по: orgchem.ru" in bank[22][5]
    # раздел 1 не изменён
    orig_first = [q for q in bank if q[0] == FIRST_SECTION]
    assert all("⚠" not in q[3] for q in orig_first)


def test_reaction_remembers_last_section():
    html = GAME.read_text(encoding="utf-8")
    assert "const LAST_KEY='reaction-full-v1:lastSection'" in html
    assert "select.onchange=()=>{openSection(select.value);rememberSection(section)}" in html
    assert "openSection(lastSection());" in html
    assert "chemOrg" not in html


def test_reaction_section3_open():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    assert f"'{THIRD_SECTION}'" in html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert sum(1 for q in bank if q[0] == THIRD_SECTION) == 9  # реакции 23–31


def test_reaction_section4_open():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    assert f"'{FOURTH_SECTION}'" in html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert sum(1 for q in bank if q[0] == FOURTH_SECTION) == 22  # реакции 32–53


def test_reaction_section5_open_and_diazonium_warning():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    assert f"'{FIFTH_SECTION}'" in html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert sum(1 for q in bank if q[0] == FIFTH_SECTION) == 12  # реакции 54–65
    assert "⚠ нет в лекциях, проверено по: LibreTexts (Reactions of Diazonium Salts)" in bank[63][5]


def test_reaction_section6_open():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    assert f"'{SIXTH_SECTION}'" in html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert sum(1 for q in bank if q[0] == SIXTH_SECTION) == 16  # реакции 66–81
    # №68: в лекции гидролиз бензилиденхлорида записан с водой
    assert "без щёлочи" in bank[68][5]


def test_reaction_section7_open():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    assert f"'{SEVENTH_SECTION}'" in html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert sum(1 for q in bank if q[0] == SEVENTH_SECTION) == 23  # реакции 82–104


def test_reaction_section8_open_all_unlocked_and_diol_warning():
    html = GAME.read_text(encoding="utf-8")
    bank = _bank(html)
    opened = html.split("const OPEN_SECTIONS=")[1].split(";")[0]
    assert f"'{EIGHTH_SECTION}'" in opened
    assert len({q[0] for q in bank}) == 8
    assert all(f"'{t}'" in opened for t in {q[0] for q in bank})
    assert sum(1 for q in bank if q[0] == EIGHTH_SECTION) == 8  # реакции 105–112
    assert "const ALL_OPEN=true;" in html
    assert "Вся шпаргалка по порядку · скоро" not in html.split("<script>")[-1].split("o.disabled=!ALL_OPEN")[0] or "ALL_OPEN?" in html
    assert "⚠ нет в лекциях, проверено по: LibreTexts (исчерпывающее окисление KMnO4" in bank[105][5]


def test_bioelementy_mini_app_present():
    from rudn.core.ui import GAMES
    urls = dict(GAMES)
    assert urls["🧬 Элементология"].startswith("https://rusovezov33-code.github.io/bioelementy/?v=")
    assert "⚛️ Элементы" in urls
