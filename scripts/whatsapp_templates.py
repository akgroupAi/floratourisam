"""Create, check and delete WhatsApp templates on Meta from the command line.

Templates are defined in ``app/utils/whatsapp_templates.py``. Meta still
reviews every template itself (usually minutes, up to 24h) — this script
submits them and reports their approval status; it cannot approve them.

Needs in .env:
    WHATSAPP_ACCESS_TOKEN          (System User token with whatsapp_business_management)
    WHATSAPP_BUSINESS_ACCOUNT_ID   (WABA ID, from Meta Business Manager > WhatsApp Accounts)
    WHATSAPP_TEMPLATE_LANGUAGE     (default "en")

Usage (from project root):

    python scripts/whatsapp_templates.py preview                 # show what would be sent, no API calls
    python scripts/whatsapp_templates.py create                  # submit only templates the code uses now
    python scripts/whatsapp_templates.py create --all            # submit every defined template
    python scripts/whatsapp_templates.py create --only booking_confirmed refund_processed
    python scripts/whatsapp_templates.py status                  # approval status of our templates on Meta
    python scripts/whatsapp_templates.py delete --only booking_confirmed

``create`` is safe to re-run: templates that already exist on Meta are skipped.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# Allow `from app...` when run as a script
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

from app.core.config import settings
from app.utils.whatsapp_templates import TEMPLATES, TEMPLATES_BY_NAME, WhatsAppTemplate


def _base_url() -> str:
    return (
        f"{settings.WHATSAPP_API_BASE_URL.rstrip('/')}/{settings.WHATSAPP_API_VERSION}/"
        f"{settings.WHATSAPP_BUSINESS_ACCOUNT_ID}/message_templates"
    )


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}


def _require_credentials() -> None:
    missing = [
        k for k in ("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_BUSINESS_ACCOUNT_ID")
        if not getattr(settings, k)
    ]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")


def _payload(t: WhatsAppTemplate) -> dict:
    body: dict = {"type": "BODY", "text": t.body}
    if t.example:
        body["example"] = {"body_text": [t.example]}
    components = [body]
    if t.footer:
        components.append({"type": "FOOTER", "text": t.footer})
    return {
        "name": t.name,
        "language": settings.WHATSAPP_TEMPLATE_LANGUAGE,
        "category": t.category,
        "components": components,
    }


def _validate(t: WhatsAppTemplate) -> list[str]:
    """Catch the mistakes Meta rejects for, before spending an API call."""
    import re

    errors = []
    slots = re.findall(r"\{\{(\d+)\}\}", t.body)
    expected = [str(i) for i in range(1, len(t.params) + 1)]
    if sorted(set(slots), key=int) != expected:
        errors.append(f"variables {slots} do not match {len(t.params)} params")
    if len(t.example) != len(t.params):
        errors.append("example length differs from params length")
    stripped = t.body.strip()
    if stripped.startswith("{{") or stripped.endswith("}}"):
        errors.append("body may not start or end with a variable")
    if re.search(r"\}\}\s*\{\{", t.body):
        errors.append("two variables are adjacent")
    if not re.fullmatch(r"[a-z0-9_]{1,512}", t.name):
        errors.append("name must be lowercase letters, digits and underscores")
    return errors


def _select(args) -> list[WhatsAppTemplate]:
    if args.only:
        unknown = [n for n in args.only if n not in TEMPLATES_BY_NAME]
        if unknown:
            sys.exit(f"Unknown template(s): {', '.join(unknown)}. Known: {', '.join(TEMPLATES_BY_NAME)}")
        return [TEMPLATES_BY_NAME[n] for n in args.only]
    if getattr(args, "all", False):
        return list(TEMPLATES)
    return [t for t in TEMPLATES if t.in_use]


def _remote_templates(client: httpx.Client) -> dict[tuple[str, str], dict]:
    """All templates on the WABA, keyed by (name, language)."""
    found: dict[tuple[str, str], dict] = {}
    url = _base_url()
    params = {"fields": "name,status,category,language,rejected_reason", "limit": 100}
    while url:
        resp = client.get(url, params=params, headers=_headers())
        if resp.status_code >= 400:
            sys.exit(f"Meta API error {resp.status_code}: {resp.text[:500]}")
        data = resp.json()
        for item in data.get("data", []):
            found[(item["name"], item.get("language", ""))] = item
        url = data.get("paging", {}).get("next")
        params = None  # the 'next' URL already carries the query
    return found


def cmd_preview(args) -> None:
    for t in _select(args):
        problems = _validate(t)
        print(f"\n=== {t.name}  [{t.category}]{'  (in use)' if t.in_use else ''}")
        print(f"    {t.description}")
        print(f"    params: {', '.join(t.params)}")
        if problems:
            print(f"    !! {'; '.join(problems)}")
        print(json.dumps(_payload(t), indent=2, ensure_ascii=False))


def cmd_create(args) -> None:
    _require_credentials()
    selected = _select(args)
    bad = {t.name: _validate(t) for t in selected if _validate(t)}
    if bad:
        for name, problems in bad.items():
            print(f"[invalid] {name}: {'; '.join(problems)}")
        sys.exit("Fix the template definitions above first.")

    lang = settings.WHATSAPP_TEMPLATE_LANGUAGE
    with httpx.Client(timeout=30) as client:
        existing = _remote_templates(client)
        for t in selected:
            if (t.name, lang) in existing:
                print(f"[skip]    {t.name} ({lang}) already exists - status {existing[(t.name, lang)]['status']}")
                continue
            resp = client.post(_base_url(), json=_payload(t), headers=_headers())
            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err = data.get("error", {})
                msg = err.get("error_user_msg") or err.get("message") or resp.text[:300]
                print(f"[failed]  {t.name}: {msg}")
            else:
                print(f"[created] {t.name} - status {data.get('status', '?')}, category {data.get('category', t.category)}")
    print("\nRun `python scripts/whatsapp_templates.py status` to watch approval.")


def cmd_status(args) -> None:
    _require_credentials()
    lang = settings.WHATSAPP_TEMPLATE_LANGUAGE
    with httpx.Client(timeout=30) as client:
        existing = _remote_templates(client)
    print(f"{'TEMPLATE':28} {'STATUS':12} {'CATEGORY':15} NOTE")
    for t in TEMPLATES:
        item = existing.get((t.name, lang))
        if not item:
            print(f"{t.name:28} {'NOT CREATED':12} {'-':15} {'needed now' if t.in_use else ''}")
            continue
        note = item.get("rejected_reason") or ""
        if note == "NONE":
            note = ""
        if item.get("category") and item["category"] != t.category:
            note = (note + f" Meta re-categorised from {t.category}").strip()
        print(f"{t.name:28} {item['status']:12} {item.get('category', '-'):15} {note}")


def cmd_delete(args) -> None:
    _require_credentials()
    if not args.only:
        sys.exit("delete requires --only <name> [...] so nothing is removed by accident.")
    with httpx.Client(timeout=30) as client:
        for name in args.only:
            resp = client.delete(_base_url(), params={"name": name}, headers=_headers())
            ok = resp.status_code < 400
            print(f"[{'deleted' if ok else 'failed'}] {name}{'' if ok else ': ' + resp.text[:300]}")
    print("Note: Meta blocks re-using a deleted template name for 30 days.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage WhatsApp templates on Meta.")
    sub = parser.add_subparsers(dest="command", required=True)

    for name, fn, help_text in (
        ("preview", cmd_preview, "print template payloads without calling Meta"),
        ("create", cmd_create, "submit templates to Meta for approval"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--all", action="store_true", help="include templates not yet used by the code")
        p.add_argument("--only", nargs="+", metavar="NAME", help="just these templates")
        p.set_defaults(func=fn)

    p = sub.add_parser("status", help="show approval status on Meta")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("delete", help="delete templates on Meta")
    p.add_argument("--only", nargs="+", metavar="NAME", required=True)
    p.set_defaults(func=cmd_delete)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
