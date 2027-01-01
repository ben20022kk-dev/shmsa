import unittest
from unittest.mock import patch

import main

ALL_ACCOUNTS = [
    (1, "user-1", "password-1"),
    (2, "user-2", "password-2"),
    (3, "user-3", "password-3"),
]


class MainAccountSelectionTests(unittest.TestCase):
    @patch("main.run_browser_send_parallel", return_value=0)
    @patch("main.get_all_accounts", return_value=ALL_ACCOUNTS)
    @patch("main.pull_once", return_value=["https://t.me/aljnoubvoice/101"])
    def test_main_uses_all_three_accounts_in_parallel(
        self, pull_once, get_accounts, run_parallel
    ):
        result = main.main()

        self.assertEqual(result, 0)
        pull_once.assert_called_once_with()
        get_accounts.assert_called_once()
        run_parallel.assert_called_once_with(
            ALL_ACCOUNTS, ["https://t.me/aljnoubvoice/101"]
        )

    @patch("main.run_browser_send_parallel", return_value=0)
    @patch("main.get_all_accounts", side_effect=ValueError("Missing required secrets: SITE_PASSWORD_2"))
    @patch("main.pull_once", return_value=["https://t.me/aljnoubvoice/101"])
    def test_main_fails_when_a_secret_is_missing(
        self, pull_once, get_accounts, run_parallel
    ):
        result = main.main()

        self.assertEqual(result, 1)
        run_parallel.assert_not_called()


if __name__ == "__main__":
    unittest.main()
