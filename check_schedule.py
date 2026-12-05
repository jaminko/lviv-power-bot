#!/usr/bin/env python3
"""Monitor Lvivoblenergo hourly outage schedule for a specific group and notify via Telegram."""

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_URL = "https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic"
PUBLIC_URL = "https://poweron.loe.lviv.ua/"
DEFAULT_GROUP = "2.1"
STATE_FILE = Path(__file__).parent / "state.json"
REQUEST_TIMEOUT_SECONDS = 25


def fetch_json(url: str) -> Any:
    """Fetch JSON from a URL with a standard User-Agent."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; LvivPowerBot/1.0)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read().decode("utf-8"))


def html_to_lines(raw_html: str) -> list[str]:
    """Convert rawHtml from the LOE API into clean non-empty text lines."""
    if not raw_html:
        return []
    text = re.sub(r"</?(?:p|div|br|li|tr|h[1-6])[^>]*>", "\n", raw_html, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return [line for line in lines if line]


def parse_schedule_section(raw_html: str | None, group_id: str) -> dict[str, str] | None:
    """Extract schedule date, update timestamp, and group status from rawHtml."""
    if not raw_html or not raw_html.strip():
        return None

    lines = html_to_lines(raw_html)
    if not lines:
        return None

    schedule_date = ""
    updated_at = ""
    group_text = ""

    date_pattern = re.compile(r"Графік\s+погодинних\s+відключень\s+на\s+(\d{2}\.\d{2}\.\d{4})", re.IGNORECASE)
    updated_pattern = re.compile(r"Інформація\s+станом\s+на\s+(.+)", re.IGNORECASE)
    group_pattern = re.compile(rf"^Група\s+{re.escape(group_id)}\b\.?\s*(.*)$", re.IGNORECASE)

    for line in lines:
        if not schedule_date:
            m_date = date_pattern.search(line)
            if m_date:
                schedule_date = m_date.group(1).strip()
                continue
        if not updated_at:
            m_upd = updated_pattern.search(line)
            if m_upd:
                updated_at = m_upd.group(1).strip()
                continue
        if not group_text:
            m_grp = group_pattern.match(line)
            if m_grp:
                group_text = line

    if not group_text:
        return None

    return {
        "date": schedule_date,
        "updated_at": updated_at,
        "text": group_text,
    }


def extract_schedules(api_data: Any, group_id: str) -> dict[str, dict[str, str] | None]:
    """Extract Today and Tomorrow schedules for the target group."""
    if isinstance(api_data, dict) and isinstance(api_data.get("hydra:member"), list):
        items = api_data["hydra:member"]
    elif isinstance(api_data, list):
        items = api_data
    else:
        raise ValueError("Unexpected API response format: expected list or hydra:member collection")

    if not items:
        raise ValueError("Unexpected API response format: collection is empty")

    menu_items = items[0].get("menuItems", [])
    items_by_name = {item.get("name"): item for item in menu_items if isinstance(item, dict)}

    today_raw = (items_by_name.get("Today") or {}).get("rawHtml")
    tomorrow_raw = (items_by_name.get("Tomorrow") or {}).get("rawHtml")

    return {
        "today": parse_schedule_section(today_raw, group_id),
        "tomorrow": parse_schedule_section(tomorrow_raw, group_id),
    }


def load_state(path: Path) -> dict[str, Any]:
    """Load previous schedule state from disk."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Persist schedule state to disk."""
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def section_changed(current: dict[str, str] | None, previous: dict[str, str] | None) -> bool:
    """Return True if a non-empty schedule appeared or changed compared to previous state."""
    if current is None:
        return False
    if previous is None:
        return True
    return (current.get("date"), current.get("text")) != (previous.get("date"), previous.get("text"))


def format_section_block(
    label: str,
    current: dict[str, str] | None,
    previous: dict[str, str] | None,
    changed: bool,
) -> str:
    """Format one schedule section (Today or Tomorrow) as Telegram HTML."""
    if current is None:
        return f"📅 <b>{label}</b>\nЩе не опубліковано"

    date_suffix = f" ({html.escape(current['date'])})" if current.get("date") else ""
    badge = " 🆕 <i>(оновлено)</i>" if changed else ""
    lines = [
        f"📅 <b>{label}{date_suffix}</b>{badge}",
        html.escape(current["text"]),
    ]

    if changed and previous and previous.get("date") == current.get("date") and previous.get("text"):
        lines.append(f"<i>Було: {html.escape(previous['text'])}</i>")

    if current.get("updated_at"):
        lines.append(f"🕒 Станом на: {html.escape(current['updated_at'])}")

    return "\n".join(lines)


def build_message(
    group_id: str,
    current: dict[str, dict[str, str] | None],
    previous: dict[str, Any],
    today_changed: bool,
    tomorrow_changed: bool,
) -> str:
    """Build the full Telegram notification message."""
    header = f"⚡ <b>Графік відключень — Група {html.escape(group_id)} (Львів)</b>"
    today_block = format_section_block("Сьогодні", current["today"], previous.get("today"), today_changed)
    tomorrow_block = format_section_block("Завтра", current["tomorrow"], previous.get("tomorrow"), tomorrow_changed)
    footer = f'🔗 <a href="{PUBLIC_URL}">poweron.loe.lviv.ua</a>'
    return f"{header}\n\n{today_block}\n\n{tomorrow_block}\n\n{footer}"


def send_telegram_message(bot_token: str, chat_id: str, text: str) -> None:
    """Send an HTML-formatted message via Telegram Bot API."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        if not result.get("ok"):
            raise RuntimeError(f"Telegram API error: {result}")


def main() -> int:
    group_id = os.environ.get("POWER_GROUP", DEFAULT_GROUP).strip() or DEFAULT_GROUP
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    dry_run = os.environ.get("DRY_RUN", "").strip().lower() in {"1", "true", "yes"}

    if not dry_run and (not bot_token or not chat_id):
        print("Error: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set.", file=sys.stderr)
        return 1

    try:
        api_data = fetch_json(API_URL)
        current = extract_schedules(api_data, group_id)
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        print(f"Failed to fetch or parse LOE schedule: {exc}", file=sys.stderr)
        return 1

    previous = load_state(STATE_FILE)
    today_changed = section_changed(current["today"], previous.get("today"))
    tomorrow_changed = section_changed(current["tomorrow"], previous.get("tomorrow"))

    # Persist cleared tomorrow state quietly at midnight without sending an alert.
    tomorrow_cleared = current["tomorrow"] is None and previous.get("tomorrow") is not None

    if not today_changed and not tomorrow_changed:
        print("No schedule changes for group", group_id)
        if tomorrow_cleared:
            save_state(STATE_FILE, current)
        return 0

    message = build_message(group_id, current, previous, today_changed, tomorrow_changed)

    if dry_run:
        print("DRY_RUN enabled. Would send message:\n")
        print(message)
    else:
        try:
            send_telegram_message(bot_token, chat_id, message)
            print("Telegram notification sent.")
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            print(f"Failed to send Telegram message: {exc}", file=sys.stderr)
            return 1

    save_state(STATE_FILE, current)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
