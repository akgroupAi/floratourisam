"""WhatsApp sender + required-phone registration tests."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest
from app.utils.whatsapp_sender import normalize_phone

BASE = dict(email="a@b.com", password="Aa1!aaaa", confirm_password="Aa1!aaaa", full_name="Test User")


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("9876543210", "+919876543210"),
        ("+91 98765-43210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("0044 7911 123456", "+447911123456"),
        ("+1 (415) 555-2671", "+14155552671"),
        ("12345", None),
        ("abc", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw, default_country_code="91") == expected


def test_register_requires_phone():
    with pytest.raises(ValidationError):
        RegisterRequest(**BASE)


def test_register_rejects_invalid_phone():
    with pytest.raises(ValidationError):
        RegisterRequest(**BASE, phone="12ab")


def test_register_normalizes_phone():
    assert RegisterRequest(**BASE, phone="98765 43210").phone == "+919876543210"


def test_template_definitions_follow_meta_rules():
    """Every template must pass the same checks the create command runs."""
    import importlib.util
    from pathlib import Path

    from app.utils.whatsapp_templates import TEMPLATES

    spec = importlib.util.spec_from_file_location(
        "wa_tpl_cli", Path(__file__).resolve().parents[1] / "scripts" / "whatsapp_templates.py"
    )
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)

    problems = {t.name: cli._validate(t) for t in TEMPLATES if cli._validate(t)}
    assert problems == {}


def test_welcome_template_matches_sender_config():
    from app.core.config import settings
    from app.utils.whatsapp_templates import TEMPLATES_BY_NAME

    t = TEMPLATES_BY_NAME[settings.WHATSAPP_WELCOME_TEMPLATE]
    assert t.in_use and len(t.params) == 1  # auth_service passes [full_name]
