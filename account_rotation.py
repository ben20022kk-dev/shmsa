ACCOUNT_COUNT = 3


def get_all_accounts(environ):
    """Return all configured accounts as (number, username, password) tuples.

    All three accounts are used together on every run: each link is sent
    once per account, in parallel. Credentials are returned to the caller
    and are never stored on disk.
    """
    accounts = []
    missing = []
    for number in range(1, ACCOUNT_COUNT + 1):
        username = environ.get(f"SITE_USERNAME_{number}", "").strip()
        password = environ.get(f"SITE_PASSWORD_{number}", "")
        if not username:
            missing.append(f"SITE_USERNAME_{number}")
        if not password:
            missing.append(f"SITE_PASSWORD_{number}")
        accounts.append((number, username, password))
    if missing:
        raise ValueError("Missing required secrets: " + ", ".join(missing))
    return accounts
