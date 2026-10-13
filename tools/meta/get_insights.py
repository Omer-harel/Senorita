"""Read campaign performance from Meta. READ-ONLY — safe to run without approval.

Usage:
    python tools/meta/get_insights.py --business needbak --days 7
"""

import argparse
import json

from _client import get_api, resolve_account

FIELDS = [
    "campaign_name",
    "spend",
    "impressions",
    "clicks",
    "ctr",
    "cpm",
    "frequency",
    "actions",
    "cost_per_action_type",
]


def main():
    parser = argparse.ArgumentParser(description="Fetch Meta ad insights (read-only)")
    parser.add_argument("--business", required=True, choices=["needbak", "madpesa"])
    parser.add_argument("--days", type=int, default=7, help="Lookback window in days")
    parser.add_argument("--level", default="campaign", choices=["campaign", "adset", "ad"])
    args = parser.parse_args()

    get_api()
    account_id = resolve_account(args.business)

    # TODO: implement once credentials exist
    #   from facebook_business.adobjects.adaccount import AdAccount
    #   insights = AdAccount(account_id).get_insights(
    #       fields=FIELDS,
    #       params={
    #           "level": args.level,
    #           "date_preset": f"last_{args.days}d",
    #       },
    #   )
    #   print(json.dumps([dict(i) for i in insights], ensure_ascii=False, indent=2))

    print(f"[stub] Would fetch {args.level}-level insights for {args.business} ({account_id}), last {args.days} days")


if __name__ == "__main__":
    main()
