"""Create a Meta campaign. WRITE OPERATION — requires explicit approval from Matan.

Every entity is created PAUSED. Activation is a separate, separately-approved step.
See rules/safety.md.

Usage:
    python tools/meta/create_campaign.py --business needbak --config campaign.json --dry-run
"""

import argparse
import json
import sys
from pathlib import Path

from _client import MAX_DAILY_BUDGET_ILS, get_api, resolve_account


def load_config(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"Config not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def check_budget(config: dict):
    """Enforce the daily budget ceiling from rules/safety.md."""
    daily = config.get("daily_budget_ils")
    if daily is None:
        sys.exit("Config must specify daily_budget_ils")
    if daily > MAX_DAILY_BUDGET_ILS:
        sys.exit(
            f"Daily budget ₪{daily} exceeds the ₪{MAX_DAILY_BUDGET_ILS} ceiling. "
            "This needs explicit approval from Matan — see rules/safety.md."
        )


def main():
    parser = argparse.ArgumentParser(description="Create a Meta campaign (PAUSED)")
    parser.add_argument("--business", required=True, choices=["needbak", "madpesa"])
    parser.add_argument("--config", required=True, type=Path, help="JSON with campaign structure")
    parser.add_argument("--dry-run", action="store_true", help="Print the plan without creating anything")
    args = parser.parse_args()

    config = load_config(args.config)
    check_budget(config)
    account_id = resolve_account(args.business)

    print(f"Business:  {args.business}")
    print(f"Account:   {account_id}")
    print(f"Campaign:  {config.get('name')}")
    print(f"Objective: {config.get('objective')}")
    print(f"Budget:    ₪{config.get('daily_budget_ils')}/day")
    print("Status:    PAUSED (activation is a separate step)")

    if args.dry_run:
        print("\n[dry-run] Nothing was created.")
        return

    get_api()

    # TODO: implement once credentials exist
    #   from facebook_business.adobjects.adaccount import AdAccount
    #   from facebook_business.adobjects.campaign import Campaign
    #   campaign = AdAccount(account_id).create_campaign(params={
    #       "name": config["name"],
    #       "objective": config["objective"],
    #       "status": Campaign.Status.paused,          # never active on creation
    #       "special_ad_categories": config.get("special_ad_categories", []),
    #       "daily_budget": int(config["daily_budget_ils"] * 100),   # agorot
    #   })
    #   print(f"Created campaign id={campaign['id']}")
    #   # Then verify by reading it back — see rules/safety.md

    print("\n[stub] Write path not implemented yet (needs Meta credentials).")


if __name__ == "__main__":
    main()
