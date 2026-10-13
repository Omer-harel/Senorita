"""Shared Meta Marketing API client setup.

All meta/* scripts import from here so credentials are loaded in exactly one place.
Never print tokens — see rules/safety.md.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# Per-business ad accounts. Keys match the folder names under clients/.
AD_ACCOUNTS = {
    "needbak": os.getenv("META_AD_ACCOUNT_NEEDBAK"),
    "madpesa": os.getenv("META_AD_ACCOUNT_MADPESA"),
}

# Safety ceiling from rules/safety.md — daily budget above this needs explicit approval.
MAX_DAILY_BUDGET_ILS = 100


def get_api():
    """Initialize and return the Meta Ads API session."""
    token = os.getenv("META_ACCESS_TOKEN")
    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")

    missing = [
        name
        for name, value in (
            ("META_ACCESS_TOKEN", token),
            ("META_APP_ID", app_id),
            ("META_APP_SECRET", app_secret),
        )
        if not value
    ]
    if missing:
        sys.exit(f"Missing env vars in .env: {', '.join(missing)}")

    from facebook_business.api import FacebookAdsApi

    return FacebookAdsApi.init(app_id, app_secret, token)


def resolve_account(business: str) -> str:
    """Map a business name (needbak/madpesa) to its ad account id.

    Guards against the worst failure mode: spending one business's budget on
    the other's audience.
    """
    key = business.strip().lower()
    if key not in AD_ACCOUNTS:
        sys.exit(f"Unknown business '{business}'. Expected one of: {', '.join(AD_ACCOUNTS)}")

    account_id = AD_ACCOUNTS[key]
    if not account_id:
        sys.exit(f"No ad account configured for '{key}'. Set it in .env.")

    return account_id if account_id.startswith("act_") else f"act_{account_id}"
