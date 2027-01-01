import unittest

from account_rotation import ACCOUNT_COUNT, get_all_accounts


class GetAllAccountsTests(unittest.TestCase):
    def setUp(self):
        self.env = {}
        for number in range(1, ACCOUNT_COUNT + 1):
            self.env[f"SITE_USERNAME_{number}"] = f"user-{number}"
            self.env[f"SITE_PASSWORD_{number}"] = f"password-{number}"

    def test_returns_all_three_accounts_in_order(self):
        accounts = get_all_accounts(self.env)
        self.assertEqual(
            accounts,
            [
                (1, "user-1", "password-1"),
                (2, "user-2", "password-2"),
                (3, "user-3", "password-3"),
            ],
        )

    def test_missing_secret_fails(self):
        del self.env["SITE_PASSWORD_2"]
        with self.assertRaisesRegex(ValueError, "SITE_PASSWORD_2"):
            get_all_accounts(self.env)

    def test_missing_username_fails(self):
        self.env["SITE_USERNAME_3"] = ""
        with self.assertRaisesRegex(ValueError, "SITE_USERNAME_3"):
            get_all_accounts(self.env)


if __name__ == "__main__":
    unittest.main()
