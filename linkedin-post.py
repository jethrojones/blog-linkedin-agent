#!/usr/bin/env python3
"""Post to LinkedIn via Playwright browser automation.

Commands:
  auth           Open a headed browser for one-time login and save session.
  post "text"    Post using the saved session.
  post --stdin   Read post text from stdin.
  check          Verify the saved session is still valid.

Session is stored at ~/.linkedin-session/ by default.
Override with the LINKEDIN_SESSION environment variable.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

SESSION_DIR = Path(os.getenv("LINKEDIN_SESSION", str(Path.home() / ".linkedin-session")))
SESSION_FILE = SESSION_DIR / "state.json"
SCREENSHOT_DIR = SESSION_DIR / "screenshots"


def _new_context(playwright, headless: bool = True):
    browser = playwright.chromium.launch(
        headless=headless,
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
    )
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 800},
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        storage_state=str(SESSION_FILE) if SESSION_FILE.exists() else None,
    )
    return browser, ctx


def cmd_auth() -> int:
    """Open a headed browser for manual login, then save session state."""
    from playwright.sync_api import sync_playwright

    print("Opening LinkedIn. Log in manually in the browser window.")
    print("Come back here and press Enter once you can see your feed.\n")

    with sync_playwright() as p:
        browser, ctx = _new_context(p, headless=False)
        page = ctx.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        input("Press Enter when you are on your LinkedIn feed... ")
        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        ctx.storage_state(path=str(SESSION_FILE))
        browser.close()

    print(f"Session saved to {SESSION_FILE}")
    return 0


def cmd_check() -> int:
    """Verify the saved session is still valid."""
    from playwright.sync_api import sync_playwright

    if not SESSION_FILE.exists():
        print(json.dumps({"status": "no_session", "action": "run 'auth' first"}))
        return 1

    with sync_playwright() as p:
        browser, ctx = _new_context(p, headless=True)
        page = ctx.new_page()
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=20000)
        url = page.url
        browser.close()

    if "feed" in url:
        print(json.dumps({"status": "valid", "session": str(SESSION_FILE)}))
        return 0
    else:
        print(json.dumps({"status": "expired", "action": "run 'auth' again"}))
        return 1


def cmd_post(text: str, screenshot: bool = False) -> int:
    """Post text to LinkedIn using the saved session."""
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    if not SESSION_FILE.exists():
        _err("No session found. Run 'linkedin-post.py auth' first.")
        return 1

    ts = int(time.time())

    with sync_playwright() as p:
        browser, ctx = _new_context(p, headless=True)
        page = ctx.new_page()

        try:
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=20000)

            if "login" in page.url or "authwall" in page.url:
                _err("Session expired. Run 'linkedin-post.py auth' again.")
                browser.close()
                return 1

            _click_start_post(page)
            editor = _find_editor(page)
            _type_content(page, editor, text)
            _submit_post(page)

            page.wait_for_timeout(3000)
            ctx.storage_state(path=str(SESSION_FILE))

            if screenshot:
                SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
                shot_path = str(SCREENSHOT_DIR / f"post-{ts}.png")
                page.screenshot(path=shot_path)

            browser.close()

        except PWTimeout as e:
            _save_error_screenshot(page, ts)
            browser.close()
            _err(f"Timeout waiting for LinkedIn element: {e}")
            return 1
        except Exception as e:
            _save_error_screenshot(page, ts)
            browser.close()
            _err(str(e))
            return 1

    result: dict = {"status": "posted", "chars": len(text)}
    if screenshot:
        result["screenshot"] = str(SCREENSHOT_DIR / f"post-{ts}.png")
    print(json.dumps(result))
    return 0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _click_start_post(page) -> None:
    selectors = [
        'button[aria-label="Start a post"]',
        'button:has-text("Start a post")',
        '[data-test-id="share-box-feed-entry__trigger"]',
        ".share-box-feed-entry__trigger",
    ]
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                loc.click(timeout=5000)
                return
        except Exception:
            continue
    # Last resort: click the placeholder
    page.get_by_placeholder("Start a post", exact=False).first.click(timeout=8000)


def _find_editor(page):
    selectors = [
        'div.ql-editor[contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"]',
        '[contenteditable="true"]',
    ]
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=8000)
            return loc
        except Exception:
            continue
    raise RuntimeError("Could not find the LinkedIn post editor. LinkedIn may have updated their UI.")


def _type_content(page, editor, text: str) -> None:
    """Type content into the editor, preserving intentional line breaks."""
    editor.click()
    page.wait_for_timeout(300)
    paragraphs = text.split("\n")
    for i, para in enumerate(paragraphs):
        if para:
            page.keyboard.type(para, delay=15)
        if i < len(paragraphs) - 1:
            page.keyboard.press("Enter")


def _submit_post(page) -> None:
    selectors = [
        "button.share-actions__primary-action",
        'button[aria-label="Post"]',
    ]
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            if btn.count() > 0:
                btn.wait_for(state="enabled", timeout=5000)
                btn.click()
                return
        except Exception:
            continue
    # Fallback: any enabled button named "Post"
    btn = page.get_by_role("button", name="Post", exact=True).last
    btn.wait_for(state="enabled", timeout=5000)
    btn.click()


def _save_error_screenshot(page, ts: int) -> None:
    try:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SCREENSHOT_DIR / f"error-{ts}.png"))
    except Exception:
        pass


def _err(msg: str) -> None:
    print(json.dumps({"error": msg}), file=sys.stderr)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Post to LinkedIn via browser automation")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("auth", help="One-time login — opens a headed browser")
    sub.add_parser("check", help="Verify the saved session is still valid")

    post_p = sub.add_parser("post", help="Post text to LinkedIn")
    post_p.add_argument("text", nargs="?", help="Post text (omit to read from stdin)")
    post_p.add_argument("--stdin", action="store_true", help="Read post text from stdin")
    post_p.add_argument("--screenshot", action="store_true", help="Save a screenshot after posting")

    args = ap.parse_args()

    if args.cmd == "auth":
        return cmd_auth()
    elif args.cmd == "check":
        return cmd_check()
    elif args.cmd == "post":
        if args.stdin or not args.text:
            text = sys.stdin.read().strip()
        else:
            text = args.text
        if not text:
            _err("No post text provided.")
            return 1
        return cmd_post(text, screenshot=getattr(args, "screenshot", False))
    else:
        ap.print_help()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
