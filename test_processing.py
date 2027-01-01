import os
import tempfile
import unittest
from unittest.mock import patch

import main

ACCOUNTS = [
    (1, "user-1", "password-1"),
    (2, "user-2", "password-2"),
    (3, "user-3", "password-3"),
]
CH = "aljnoubvoice"


def link(number):
    return f"https://t.me/{CH}/{number}"


class FakeSender:
    """Mimics BrowserSender context-manager usage in _send_one_account."""

    def __init__(self, username, password, status="ok", calls=None):
        self.username = username
        self.password = password
        self.status = status
        self.calls = calls if calls is not None else []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __call__(self, sent_link):
        self.calls.append((self.username, sent_link))
        return self.status


class BatchProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state = self.temp.name
        self.old_paths = (main.LINKS_PATH, main.PROCESSED_PATH)
        main.LINKS_PATH = os.path.join(self.state, "telegram_links.txt")
        main.PROCESSED_PATH = os.path.join(self.state, "processed_links.txt")
        for path in (main.LINKS_PATH, main.PROCESSED_PATH):
            open(path, "w", encoding="utf-8").close()

    def tearDown(self):
        main.LINKS_PATH, main.PROCESSED_PATH = self.old_paths
        self.temp.cleanup()

    def test_fetch_links_sorts_newest_first(self):
        class Response:
            status_code = 200
            text = " ".join(
                f"/{CH}/{number}" for number in (10041, 10043, 10042, 10047)
            )

        with patch.object(main.requests, "get", return_value=Response()):
            self.assertEqual(
                main.fetch_links(),
                [link(10047), link(10043), link(10042), link(10041)],
            )

    def test_first_run_processes_all_links_newest_first(self):
        batch = [link(10042), link(10044), link(10041)]
        with patch.object(main, "fetch_links", return_value=batch):
            selected = main.pull_once()
        self.assertEqual(selected, [link(10044), link(10042), link(10041)])

    def test_next_run_processes_only_new_links(self):
        first = [link(10042), link(10041)]
        second = [link(10044), link(10043)]
        with patch.object(main, "fetch_links", return_value=first):
            self.assertEqual(main.pull_once(), [link(10042), link(10041)])
        with patch.object(main, "fetch_links", return_value=first + second):
            selected_second = main.pull_once()
        self.assertEqual(selected_second, [link(10044), link(10043)])

    def test_run_processes_at_most_five_newest_and_keeps_remainder(self):
        # 8 pending posts: newest-first order is 10048..10041.
        discovered = [link(n) for n in range(10041, 10049)]
        with patch.object(main, "fetch_links", return_value=discovered):
            first_batch = main.pull_once()
        self.assertEqual(
            first_batch,
            [link(n) for n in (10048, 10047, 10046, 10045, 10044)],
        )
        self.assertEqual(len(first_batch), main.MAX_LINKS_PER_RUN)
        # Remainder must stay pending (not marked processed) for next run.
        processed = main.read_lines(main.PROCESSED_PATH)
        for n in (10043, 10042, 10041):
            self.assertNotIn(link(n), processed)
        with patch.object(main, "fetch_links", return_value=discovered):
            second_batch = main.pull_once()
        self.assertEqual(
            second_batch,
            [link(n) for n in (10043, 10042, 10041)],
        )

    def test_no_new_posts_does_not_replay(self):
        stale = link(10050)
        with open(main.LINKS_PATH, "w", encoding="utf-8") as file:
            file.write(stale + "\n")
        with open(main.PROCESSED_PATH, "w", encoding="utf-8") as file:
            file.write(stale + "\n")
        with patch.object(main, "fetch_links", return_value=[stale]):
            self.assertEqual(main.pull_once(), [])
        self.assertEqual(main.read_lines(main.LINKS_PATH), [])

    def test_parallel_send_calls_every_account_once_per_link(self):
        calls = []

        def factory(username, password):
            return FakeSender(username, password, calls=calls)

        links = [link(10045), link(10044)]
        with patch.object(main, "BrowserSender", factory):
            result = main.run_browser_send_parallel(ACCOUNTS, links)
        self.assertEqual(result, 0)
        # Every link must be sent by every account exactly once.
        for sent_link in links:
            users = sorted(u for u, l in calls if l == sent_link)
            self.assertEqual(users, ["user-1", "user-2", "user-3"])
        self.assertEqual(len(calls), 6)

    def test_parallel_send_reports_failure_when_any_account_fails(self):
        def factory(username, password):
            status = "fail" if username == "user-2" else "ok"
            return FakeSender(username, password, status=status)

        with patch.object(main, "BrowserSender", factory):
            result = main.run_browser_send_parallel(ACCOUNTS, [link(10045)])
        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
