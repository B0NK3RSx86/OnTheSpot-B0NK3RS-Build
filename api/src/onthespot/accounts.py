# Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
"""
accounts.py
~~~~~~~~~~~

Account pool management and token retrieval.

:class:`AccountPoolLoader` is a QThread that iterates the saved account list,
logs each one in via the appropriate service function, and emits progress
signals for the GUI.

:func:`get_account_token` returns a valid auth token for a given service,
optionally rotating to the next available account.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .api.registry import SERVICE_LOGIN_FUNCTIONS, SERVICE_TOKEN_FUNCTIONS
from .otsconfig import config
from .runtimedata import get_logger, account_pool

logger = get_logger("accounts")

# Services that use no authentication token (return None from get_account_token)
_TOKENLESS_SERVICES = frozenset({"bandcamp", "youtube_music", "generic"})


def _keep_saved_order(accounts: list) -> None:
    """Parallel logins add to the pool in finishing order; restore the order
    of the saved accounts, which the rest of the app relies on."""
    order = {account.get("uuid"): index for index, account in enumerate(accounts)}
    account_pool[:] = sorted(account_pool, key=lambda entry: order.get(entry.get("uuid"), len(order)))


class AccountPoolLoader:
    """Thread that authenticates every active account from the config.

    Emits :attr:`progress` for each account attempt and :attr:`finished` when
    all accounts have been processed.
    """

    def __init__(self) -> None:
        super().__init__()
        self.is_running = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        # Set once every saved account had its first login attempt; the UI
        # keeps refreshing the account list until then.
        self.first_pass_done = threading.Event()
        self.retrying = False

    def start(self) -> None:
        logger.info("Starting AccountPool Worker")
        self.thread.start()

    def stop(self) -> None:
        logger.info("Stopping AccountPool Worker")
        self.is_running = False
        self.thread.join(timeout=5)

    def run(self) -> None:
        """Iterate saved accounts, log each one in, and emit progress."""
        login_succeeded = False
        failed: list = []

        def try_login(account) -> bool:
            login_fn = SERVICE_LOGIN_FUNCTIONS.get(account["service"])
            if login_fn is None:
                logger.warning("No login function registered for service %s", account["service"])
                return True  # nothing to retry
            try:
                return bool(login_fn(account))
            except Exception:
                logger.exception("Login for %s account failed", account["service"])
                return False

        def timed_login(account) -> bool:
            started = time.monotonic()
            ok = try_login(account)
            logger.info(
                "Login %s for %s account took %.1f s",
                "succeeded" if ok else "failed",
                account.get("service"),
                time.monotonic() - started,
            )
            return ok

        try:
            # All saved accounts log in at the same time instead of one after
            # the other, so the start takes about as long as the slowest login
            # instead of the sum of all of them.
            accounts = [a for a in config.get("accounts") if a.get("active", True)]
            started = time.monotonic()
            if self.is_running is not True:
                logger.warning("Login Worker Not Running")
            elif accounts:
                with ThreadPoolExecutor(max_workers=min(6, len(accounts)), thread_name_prefix="ots-login") as pool:
                    results = list(pool.map(timed_login, accounts))
                for account, ok in zip(accounts, results):
                    if ok:
                        login_succeeded = True
                    else:
                        failed.append(account)
                _keep_saved_order(accounts)
                logger.info("Logged in %s of %s account(s) in %.1f s", len(accounts) - len(failed), len(accounts), time.monotonic() - started)
        finally:
            self.first_pass_done.set()
        self.retrying = bool(failed)

        # Saved accounts are reconnected automatically on every start. If the
        # network is not ready yet (Wi-Fi still connecting, VPN starting) the
        # first attempt fails, so retry a few times before giving up.
        for delay in (15, 45, 120):
            if not failed or self.is_running is not True:
                break
            logger.info("Retrying login for %s account(s) in %s s", len(failed), delay)
            waited = 0
            while waited < delay and self.is_running:
                time.sleep(1)
                waited += 1
            still_failed = []
            for account in failed:
                uuid = account.get("uuid")
                pooled = any(
                    entry.get("uuid") == uuid and entry.get("status") != "error" for entry in account_pool
                )
                if not pooled:
                    # Login functions leave an "error" placeholder on failure;
                    # drop it so a successful retry does not list it twice.
                    account_pool[:] = [
                        entry
                        for entry in account_pool
                        if not (entry.get("uuid") == uuid and entry.get("status") == "error")
                    ]
                if pooled or try_login(account):
                    login_succeeded = True
                else:
                    still_failed.append(account)
            failed = still_failed
        self.retrying = False
        if failed:
            logger.warning(
                "Could not reconnect %s saved account(s): %s",
                len(failed),
                ", ".join(a["service"] for a in failed),
            )
        if login_succeeded:
            logger.info("Logins Completed")


# Backwards-compatible alias used by the GUI code.
FillAccountPool = AccountPoolLoader


def get_account_token(service: str, rotate: bool = False):
    """Return an auth token for *service*.

    For services that require no token (bandcamp, youtube_music, generic)
    ``None`` is returned immediately.

    When *rotate* is ``False`` and the currently active account matches
    *service*, the token for that account is returned directly.  Otherwise
    the pool is scanned (round-robin from the current index) for the next
    matching account.

    Parameters
    ----------
    service:
        Service name string as stored in ``account_pool`` entries.
    rotate:
        If ``True``, always rotate to the next matching account even if the
        current one already matches.
    """
    if service in _TOKENLESS_SERVICES:
        return None

    token_fn = SERVICE_TOKEN_FUNCTIONS.get(service)
    if token_fn is None:
        logger.error("No token function registered for service %s", service)
        return False

    if not account_pool:
        logger.warning("No authenticated account is available for service %s", service)
        return False

    current_index = int(config.get("active_account_number", 0) or 0) % len(account_pool)

    # Usable accounts for this service. Failed logins ("error" placeholders)
    # are skipped, and a signed-in account wins over the built-in public worker:
    # the public SoundCloud worker comes first in the config, so downloads used
    # it (128k MP3) even after the user had signed in.
    candidates = {
        index
        for index, entry in enumerate(account_pool)
        if entry.get("service") == service and entry.get("status") != "error"
    }
    signed_in = {i for i in candidates if not str(account_pool[i].get("uuid", "")).startswith("public_")}
    if signed_in:
        candidates = signed_in
    if not candidates:
        logger.warning("No working account is available for service %s", service)
        return False

    # Fast path: current account matches and we don't want to rotate.
    if current_index in candidates and not rotate:
        return token_fn(current_index)

    # Scan the pool round-robin for the next matching account.
    pool_size = len(account_pool)
    for offset in range(1, pool_size + 1):
        index = (current_index + offset) % pool_size
        if index in candidates:
            if config.get("rotate_active_account_number"):
                logger.debug(
                    "Rotating to %s account \n#%s : %s",
                    account_pool[index]['service'],
                    index,
                    account_pool[index]['uuid']
                )
                config.set("active_account_number", index)
                config.save()
            return token_fn(index)

    return False
