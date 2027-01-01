import os
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from account_rotation import get_all_accounts
from browser_sender import BrowserSender

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(ROOT, "state")
os.makedirs(STATE_DIR, exist_ok=True)
LINKS_PATH = os.path.join(STATE_DIR, "telegram_links.txt")
PROCESSED_PATH = os.path.join(STATE_DIR, "processed_links.txt")
TARGET_CHANNEL = "aljnoubvoice"
# 0 = process every currently visible post of the new channel on first run.
START_AFTER_POST_ID = 0
# Each scheduled run processes at most this many newest links (x3 accounts).
# Any remainder stays unprocessed and is picked up by the next run.
MAX_LINKS_PER_RUN = 5
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
}


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        return [line.strip() for line in file if line.strip()]


def write_lines(path, lines):
    directory = os.path.dirname(os.path.abspath(path))
    fd, temp_path = tempfile.mkstemp(prefix=".state-", dir=directory, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            for line in lines:
                file.write(line + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def post_id(link):
    match = re.fullmatch(rf"https://t\.me/{re.escape(TARGET_CHANNEL)}/(\d+)", link)
    return int(match.group(1)) if match else None


def fetch_links():
    response = requests.get(
        f"https://t.me/s/{TARGET_CHANNEL}", headers=HEADERS, timeout=30
    )
    if response.status_code != 200:
        raise RuntimeError(f"Telegram returned HTTP {response.status_code}")
    ids = sorted({
        int(value) for value in re.findall(
            rf"/{re.escape(TARGET_CHANNEL)}/(\d+)", response.text
        ) if int(value) > START_AFTER_POST_ID
    }, reverse=True)
    return [f"https://t.me/{TARGET_CHANNEL}/{number}" for number in ids]


def pull_once():
    discovered = fetch_links()
    processed = set(read_lines(PROCESSED_PATH))
    pending = sorted(
        {
            link for link in discovered
            if post_id(link) is not None
            and post_id(link) > START_AFTER_POST_ID
            and link not in processed
        },
        key=post_id,
        reverse=True,
    )

    if not pending:
        # No replay: clear a leftover queue from an interrupted prior run.
        write_lines(LINKS_PATH, [])
        log(f"🔎 لا توجد روابط جديدة بعد المنشور {START_AFTER_POST_ID}.")
        return []

    # Limit this run to the newest MAX_LINKS_PER_RUN links. Only the batch
    # being processed now is marked processed; the remainder stays pending
    # for the next run and is never lost.
    current_batch = pending[:MAX_LINKS_PER_RUN]
    remainder_count = len(pending) - len(current_batch)
    write_lines(LINKS_PATH, current_batch)
    write_lines(
        PROCESSED_PATH,
        list(dict.fromkeys(read_lines(PROCESSED_PATH) + current_batch)),
    )
    log(
        f"🆕 عُثر على {len(pending)} روابط جديدة بعد {START_AFTER_POST_ID}؛ "
        f"سيعالج هذا التشغيل أحدث {len(current_batch)} فقط"
        + (f" ويبقى {remainder_count} للتشغيل التالي." if remainder_count else ".")
    )
    return current_batch


def remove_from_queue(links):
    selected = set(links)
    remaining = [link for link in read_lines(LINKS_PATH) if link not in selected]
    write_lines(LINKS_PATH, remaining)


def _send_one_account(args):
    """Send one link with one account in its own browser session."""
    account_number, username, password, link = args
    try:
        with BrowserSender(username, password) as sender:
            status = sender(link)
    except Exception as error:
        log(f"⚠️ الحساب {account_number}: تعذر تنفيذ الرابط {link} ({type(error).__name__}: {error})")
        return account_number, "fail"
    if status == "ok":
        log(f"✅ الحساب {account_number}: نجح الرابط {link}")
    elif status == "fatal":
        log(f"⏹️ الحساب {account_number}: توقف عند الرابط {link} — تحقق من بيانات الدخول أو الرصيد.")
    else:
        log(f"⚠️ الحساب {account_number}: لم ينجح الرابط {link} عبر الموقع.")
    return account_number, status


def run_browser_send_parallel(accounts, links):
    """Process links newest-first; for each link all accounts run in parallel.

    Order per user requirement: link1 (accounts 1+2+3 together), then link2,
    then link3, ... Each account opens its own browser session (Playwright
    sync API is thread-affine, so every session lives entirely in one worker
    thread via ThreadPoolExecutor).
    """
    if not links:
        log("💤 لا توجد روابط جديدة للتنفيذ.")
        return 0
    failures = 0
    processed_count = 0
    for link in links:
        log(f"معالجة رابط جديد بالتوازي (3 حسابات): {link}")
        processed_count += 1
        tasks = [
            (account_number, username, password, link)
            for account_number, username, password in accounts
        ]
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            results = list(executor.map(_send_one_account, tasks))
        link_failures = sum(1 for _, status in results if status != "ok")
        failures += link_failures
        ok_count = len(results) - link_failures
        log(f"اكتمل الرابط {link}: نجح {ok_count}/{len(results)} حسابات.")
    remove_from_queue(links[:processed_count])
    log(f"انتهى التشغيل بعد معالجة {processed_count} روابط جديدة.")
    return 1 if failures else 0


def main():
    try:
        links = pull_once()
    except Exception as error:
        log(f"❌ تعذر سحب الروابط الجديدة ({type(error).__name__}: {error})")
        return 1

    if not links:
        return 0

    try:
        accounts = get_all_accounts(os.environ)
    except (OSError, ValueError) as error:
        log(f"❌ تعذر قراءة الحسابات؛ تحقق من الأسرار الستة: {error}")
        return 1

    log(
        f"🚀 تشغيل shmsa | القناة: @{TARGET_CHANNEL} | "
        f"الحسابات 1+2+3 بالتوازي لكل رابط | {len(links)} روابط جديدة"
    )
    return run_browser_send_parallel(accounts, links)


if __name__ == "__main__":
    sys.exit(main())
