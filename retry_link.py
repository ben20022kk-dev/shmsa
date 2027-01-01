import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from account_rotation import get_all_accounts
from browser_sender import BrowserSender

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
TARGET_CHANNEL = "aljnoubvoice"
LINK_PATTERN = re.compile(rf"^https://t\.me/{TARGET_CHANNEL}/\d+$")


def log(message):
    print(message, flush=True)


def _retry_one_account(args):
    account_number, username, password, link = args
    try:
        with BrowserSender(username, password) as sender:
            status = sender(link)
    except Exception as error:
        log(f"⚠️ الحساب {account_number}: تعذر تنفيذ الرابط ({type(error).__name__}: {error})")
        return account_number, "fail"
    if status == "ok":
        log(f"✅ الحساب {account_number}: نجح الرابط.")
    elif status == "fatal":
        log(f"⏹️ الحساب {account_number}: توقف — تحقق من بيانات الدخول أو الرصيد.")
    else:
        log(f"⚠️ الحساب {account_number}: لم ينجح الطلب عبر الموقع.")
    return account_number, status


def process_manual_retry_parallel(link, accounts):
    log(f"معالجة الرابط بالتوازي (3 حسابات): {link}")
    tasks = [
        (account_number, username, password, link)
        for account_number, username, password in accounts
    ]
    with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
        results = list(executor.map(_retry_one_account, tasks))
    failures = sum(1 for _, status in results if status != "ok")
    ok_count = len(results) - failures
    log(f"اكتملت إعادة التشغيل: نجح {ok_count}/{len(results)} حسابات.")
    return 1 if failures else 0


def main():
    link = os.environ.get("TARGET_LINK", "").strip()
    if not LINK_PATTERN.fullmatch(link):
        log(f"❌ الرابط غير صالح؛ يلزم رابط منشور من قناة {TARGET_CHANNEL}.")
        return 2
    try:
        accounts = get_all_accounts(os.environ)
    except (OSError, ValueError) as error:
        log(f"❌ تعذر قراءة الحسابات؛ تحقق من الأسرار الستة: {error}")
        return 1
    log(f"🚀 إعادة تشغيل يدوية للرابط المحدد: {link} | الحسابات 1+2+3 بالتوازي")
    return process_manual_retry_parallel(link, accounts)


if __name__ == "__main__":
    sys.exit(main())
