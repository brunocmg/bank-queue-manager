import re
from pathlib import Path

from app.i18n import REASONS_EN, TEXT
from bank_queue.demo.customer_factory import CONVENTIONAL_REASON, PRIORITY_REASONS, SUPER_REASON
from bank_queue.infra.repository import ERROR_CODES

ROOT = Path(__file__).resolve().parents[1]


def placeholders(text: str) -> set[str]:
    return set(re.findall(r"{(\w+)}", text))


def test_both_languages_have_the_same_keys():
    assert TEXT["pt"].keys() == TEXT["en"].keys()


def test_translations_use_the_same_placeholders():
    for key, pt in TEXT["pt"].items():
        assert placeholders(pt) == placeholders(TEXT["en"][key]), key


def test_every_database_error_has_a_message():
    for code in ERROR_CODES.values():
        assert f"error.{code}" in TEXT["pt"]


def test_every_legal_reason_has_an_english_version():
    factory_reasons = {SUPER_REASON[0], CONVENTIONAL_REASON[0], *(r[0] for r in PRIORITY_REASONS)}
    seed = (ROOT / "db" / "seed.sql").read_text(encoding="utf-8")
    seed_reasons = set(re.findall(r"\(\d, '([^']+)'\)", seed.split("INSERT INTO priority_reasons")[1]))
    assert factory_reasons <= REASONS_EN.keys()
    assert seed_reasons <= REASONS_EN.keys()


def test_panel_html_only_uses_existing_keys():
    html = (ROOT / "app" / "static" / "panel.html").read_text(encoding="utf-8")
    used = {key for key in re.findall(r"tr\('([\w.]+)'", html) if not key.endswith(".")}  # skip 'level.' + key
    available = {key[5:] for key in TEXT["pt"] if key.startswith("html.")}
    available |= {f"level.{k}" for k in ("super", "priority", "conventional")}
    assert used <= available
