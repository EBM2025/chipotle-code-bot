import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

USERNAME = "usahockey"
TO_NUMBER = "888222" # chipotle number for SMS
TARGET_URL = "https://x.com/usahockey"
SESSION_FILE = Path(__file__).parent / "session.json"
SEEN = set(["F1R3D7788", "ST4RT7791"])

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

BLOCKED_RESOURCES = "**/*.{png,jpg,jpeg,gif,webp,svg,ico,woff,woff2,ttf,otf,css,mp4,mp3}"


def send_imessage(keyword):
    script = f'''
    tell application "Messages"
        set svc to 1st service whose service type = SMS
        set theTarget to buddy "{TO_NUMBER}" of svc
        send "{keyword}" to theTarget
    end tell
    '''
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        raise Exception(result.stderr.strip())


def extract_keyword_from_tweet(text):
    if "Text" in text and TO_NUMBER in text:
        parts = text.split("Text ", 1)
        if len(parts) > 1:
            return parts[1].split()[0]
    return None


def find_promo_keyword(page, attempt):
    try:
        if attempt == 1:
            page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=30000)
        else:
            page.reload(wait_until="domcontentloaded", timeout=15000)
        page.wait_for_selector('[data-testid="tweetText"]', timeout=15000)
        for el in page.query_selector_all('[data-testid="tweetText"]'):
            kw = extract_keyword_from_tweet(el.inner_text())
            if kw and kw not in SEEN:
                return kw
    except Exception as e:
        print(f"  Scraper error: {e}")
    return None


def save_session():
    """Open a visible browser, let you log in manually, then save the session."""
    print("Opening browser — log in to X/Twitter, then press Enter here to save your session.")
    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=False, args=["--disable-blink-features=AutomationControlled"])
    context = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1280, "height": 800})
    page = context.new_page()
    page.goto("https://x.com/login", wait_until="domcontentloaded", timeout=30000)

    input("  -> Finish logging in, then press Enter to save session... ")

    context.storage_state(path=str(SESSION_FILE))
    print(f"Session saved to {SESSION_FILE}")
    context.close()
    browser.close()
    pw.stop()


def main():
    if not SESSION_FILE.exists():
        print(f"No session file found at {SESSION_FILE}.")
        print("Run with --login first:  python scraper.py --login")
        sys.exit(1)

    pw = sync_playwright().start()
    browser = pw.chromium.launch(
        headless=True,
        args=["--disable-blink-features=AutomationControlled"],
    )
    context = browser.new_context(
        user_agent=USER_AGENT,
        viewport={"width": 1280, "height": 800},
        storage_state=str(SESSION_FILE),
    )

    # Block images, fonts, CSS, media — nothing needed for reading tweet text
    context.route(BLOCKED_RESOURCES, lambda r: r.abort())

    page = context.new_page()

    print("Hunting for promo code on @usahockey... (Ctrl+C to stop)")
    attempt = 0
    while True:
        attempt += 1
        t0 = time.time()
        keyword = find_promo_keyword(page, attempt)
        elapsed = time.time() - t0

        if keyword:
            print(f"\nCode found: '{keyword}' — sending via Messages...")
            try:
                send_imessage(keyword)
                print("Sent.")
            except Exception as e:
                print(f"Failed to send: {e}")
            break

        print(f"  No code yet (attempt {attempt}) [{elapsed:.2f}s]")

    context.close()
    browser.close()
    pw.stop()


if __name__ == "__main__":
    if "--login" in sys.argv:
        save_session()
    else:
        main()
