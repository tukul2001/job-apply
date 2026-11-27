"""Playwright form-filling automation for application pages.

Hard safety rules (enforced in code, not prompt):
- The run NEVER clicks a submit/apply button. It fills the form from the
  candidate's own profile facts, leaves the page for the human, and stops
  with status FILLED_READY_FOR_HUMAN (with a screenshot).
- CAPTCHAs, MFA, and access restrictions (login walls / "log in to apply")
  are detected and cause a hard stop: status BLOCKED_EXTERNAL. The engine
  never retries, never solves, and never works around them.
- Only facts present in the user's profile/email are filled. Unknown fields
  are left blank and logged — no fabricated data.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Error as PWError, sync_playwright

# page markers => stop hard, never bypass
CAPTCHA_MARKERS = ("g-recaptcha", "hcaptcha", "cf-turnstile", "recaptcha", "funcaptcha", "arkoselabs")
MFA_MARKERS = ("verification code", "two-factor", "two factor", "one-time passcode", "authenticator app", "verify your identity")
LOGIN_MARKERS = ("log in to apply", "sign in to apply", "login to apply", "create an account to apply")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _detect_blocker(page) -> str | None:
    html = page.content().lower()
    if any(m in html for m in CAPTCHA_MARKERS):
        return "captcha"
    if any(m in html for m in MFA_MARKERS):
        return "mfa"
    if page.locator("input[type='password']").count() > 0:
        return "login wall"
    if any(m in html for m in LOGIN_MARKERS):
        return "login wall"
    return None


def _build_rules(facts: dict) -> list[dict]:
    """Matcher rules: (label substrings, value, kind)."""
    rules: list[dict] = []
    if facts.get("name"):
        rules.append({"matchers": ("name",), "value": facts["name"], "kind": "text"})
    if facts.get("email"):
        rules.append({"matchers": ("email", "e-mail"), "value": facts["email"], "kind": "text"})
    if facts.get("phone"):
        rules.append({"matchers": ("phone", "telephone", "mobile"), "value": facts["phone"], "kind": "text"})
    if facts.get("location"):
        rules.append({"matchers": ("location", "where do you live", "city"), "value": facts["location"], "kind": "text"})
    if facts.get("education_level"):
        rules.append({"matchers": ("education", "degree"), "value": facts["education_level"], "kind": "select"})
    if facts.get("skills"):
        rules.append({"matchers": ("skill", "technolog"), "value": ", ".join(facts["skills"][:10]), "kind": "text"})
    about = facts.get("summary")
    if not about and facts.get("skills"):
        about = "Skills: " + ", ".join(facts["skills"][:6])
    if about:
        rules.append({"matchers": ("about", "why", "interest", "cover letter", "tell us"), "value": about, "kind": "text"})
    if facts.get("remote_preference") is not None:
        rules.append({"matchers": ("remote",), "value": facts["remote_preference"], "kind": "checkbox"})
    return rules


def _label_of(el) -> str:
    parts: list[str] = []
    try:
        parts.append(el.get_attribute("aria-label") or "")
    except PWError:
        pass
    try:
        parts.append(el.get_attribute("name") or "")
    except PWError:
        pass
    try:
        parts.append(el.get_attribute("placeholder") or "")
    except PWError:
        pass
    try:
        elid = el.get_attribute("id")
        if elid:
            lb = el.page.locator(f"label[for='{elid}']")
            if lb.count():
                parts.append(lb.first.inner_text())
    except PWError:
        pass
    try:
        wrap = el.locator("xpath=ancestor::label[1]")
        if wrap.count():
            parts.append(wrap.first.inner_text())
    except PWError:
        pass
    return " ".join(parts).lower()


def _fill(page, facts: dict, steps: list[dict]) -> None:
    rules = _build_rules(facts)
    locator = "input:not([type='hidden']):not([type='submit']):not([type='file']), textarea, select"
    elements = page.locator(locator).all()
    for el in elements[:40]:
        try:
            if not el.is_visible():
                continue
            label = _label_of(el)
            if not label:
                continue
            tag = el.evaluate("e => e.tagName").lower()
            etype = (el.evaluate("e => e.getAttribute('type') || ''").lower())
            for rule in rules:
                if not any(m in label for m in rule["matchers"]):
                    continue
                value = rule["value"]
                if rule["kind"] == "select":
                    try:
                        el.select_option(label=str(value))
                    except PWError:
                        try:
                            el.select_option(value=str(value).lower())
                            steps.append({"ts": _utcnow(), "event": "filled", "detail": f"select '{label}' (by value)"})
                            break
                        except PWError:
                            steps.append({"ts": _utcnow(), "event": "skipped", "detail": f"select '{label}' — no matching option"})
                            break
                    steps.append({"ts": _utcnow(), "event": "filled", "detail": f"select '{label}' = {value}"})
                elif etype == "checkbox" and rule["kind"] == "checkbox":
                    if value:
                        el.check()
                        steps.append({"ts": _utcnow(), "event": "filled", "detail": f"checked '{label}'"})
                    else:
                        steps.append({"ts": _utcnow(), "event": "skipped", "detail": f"left '{label}' unchecked"})
                else:
                    if tag == "select" or etype in ("radio", "button"):
                        steps.append({"ts": _utcnow(), "event": "skipped", "detail": f"'{label}' not auto-filled (control type)"})
                    else:
                        el.fill(str(value))
                        steps.append({"ts": _utcnow(), "event": "filled", "detail": f"'{label}' = {value}"})
                break
        except PWError:
            continue  # one flaky element must not abort the whole fill pass
    # log facts that could not be placed anywhere
    known_labels = " ".join(_label_of(el) for el in page.locator(locator).all())
    for rule in rules:
        if not any(m in known_labels for m in rule["matchers"]) and isinstance(rule["value"], (str,)) and rule["value"]:
            steps.append({"ts": _utcnow(), "event": "left_blank", "detail": f"no field matched: {rule['matchers'][0]}"})


def _submit_button_note(page, steps: list[dict]) -> None:
    try:
        n = page.locator("button[type='submit'], input[type='submit']").count()
    except PWError:
        n = 0
    if n:
        steps.append({
            "ts": _utcnow(),
            "event": "submit-button-found",
            "detail": f"{n} submit button(s) present — NOT clicked; page left for human submission",
        })
    else:
        steps.append({"ts": _utcnow(), "event": "no-submit-found", "detail": "no submit button visible"})


def run(url: str, facts: dict, timeout_ms: int = 15000) -> dict:
    """Run a single fill-only session. Returns status/steps/screenshot bytes.

    Status: FILLED_READY_FOR_HUMAN | BLOCKED_EXTERNAL | FAILED
    """
    steps: list[dict] = []

    def log(event: str, detail: str = "") -> None:
        steps.append({"ts": _utcnow(), "event": event, "detail": detail})

    status, blocked_reason, error = "FILLED_READY_FOR_HUMAN", None, None
    screenshot_bytes = b""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        try:
            page = browser.new_page()
            try:
                page.goto(url, timeout=timeout_ms)
                page.wait_for_load_state("domcontentloaded")
                time.sleep(0.4)  # let client-side widgets render
            except PWError as e:
                status, error = "FAILED", f"navigation failed: {str(e)[:200]}"
                log("navigation-failed", str(e)[:200])
                return {"status": status, "blocked_reason": None, "steps": steps, "error": error, "screenshot_bytes": screenshot_bytes}

            log("navigated", url)
            blocked_reason = _detect_blocker(page)
            if blocked_reason:
                status = "BLOCKED_EXTERNAL"
                log("blocker", blocked_reason)
            else:
                _fill(page, facts, steps)
                _submit_button_note(page, steps)
            try:
                screenshot_bytes = page.screenshot(full_page=True)
                log("screenshot", "captured")
            except PWError:
                log("screenshot", "failed")
        finally:
            browser.close()

    return {
        "status": status,
        "blocked_reason": blocked_reason,
        "steps": steps,
        "error": error,
        "screenshot_bytes": screenshot_bytes,
    }
