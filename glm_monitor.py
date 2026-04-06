#!/usr/bin/env python3
"""
GLM Account Monitor - Check balance/usage across multiple GLM accounts.
"""

import argparse
import json
import os
import sys
import requests
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(SCRIPT_DIR, "accounts.json")

# Time conversion constants
MS_PER_HOUR = 3600000
FIVE_HOURS_MS = 5 * MS_PER_HOUR  # 18,000,000 ms


@dataclass
class Account:
    name: str
    email: str
    api_key: str


@dataclass
class TimeQuota:
    """5 Hours Time Quota (TIME_LIMIT, unit 5) - uses milliseconds."""
    used: float        # milliseconds used
    remaining: float   # milliseconds remaining
    percentage: float
    nextResetTime: int


@dataclass
class TokenQuota:
    """Token quota (TOKENS_LIMIT, unit 3=weekly, unit 6=monthly)."""
    limit: int        # number of tokens
    percentage: float
    nextResetTime: int = None


@dataclass
class QuotaInfo:
    """Aggregated quota information for an account."""
    time_quota: Optional[TimeQuota] = None
    weekly_tokens: Optional[TokenQuota] = None
    monthly_tokens: Optional[TokenQuota] = None

    def has_alert(self, threshold: float) -> bool:
        """Check if any quota exceeds threshold."""
        if self.time_quota and self.time_quota.percentage >= threshold:
            return True
        if self.weekly_tokens and self.weekly_tokens.percentage >= threshold:
            return True
        if self.monthly_tokens and self.monthly_tokens.percentage >= threshold:
            return True
        return False

    def get_alert_details(self, threshold: float) -> List[str]:
        """Get list of quota types exceeding threshold."""
        alerts = []
        if self.time_quota and self.time_quota.percentage >= threshold:
            alerts.append(f"Time: {self.time_quota.percentage:.0f}%")
        if self.weekly_tokens and self.weekly_tokens.percentage >= threshold:
            alerts.append(f"Weekly: {self.weekly_tokens.percentage:.0f}%")
        if self.monthly_tokens and self.monthly_tokens.percentage >= threshold:
            alerts.append(f"Monthly: {self.monthly_tokens.percentage:.0f}%")
        return alerts


def load_accounts() -> List[Account]:
    """Load accounts from JSON file."""
    try:
        with open(ACCOUNTS_FILE, "r") as f:
            data = json.load(f)
        return [Account(**acc) for acc in data.get("accounts", [])]
    except FileNotFoundError:
        print(f"Error: {ACCOUNTS_FILE} not found.")
        print("Please create the file with your account credentials.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {ACCOUNTS_FILE}: {e}")
        sys.exit(1)


def load_config() -> Dict[str, Any]:
    """Load configuration from JSON file."""
    try:
        with open(ACCOUNTS_FILE, "r") as f:
            data = json.load(f)
        return data.get("config", {})
    except FileNotFoundError:
        return {
            "api_base_url": "https://api.z.ai",
            "quota_endpoint": "/api/monitor/usage/quota/limit",
            "alert_threshold_percent": 80
        }


def check_quota(account: Account, config: Dict[str, Any]) -> Optional[QuotaInfo]:
    """Check quota for a single account via API."""
    url = f"{config['api_base_url']}{config['quota_endpoint']}"
    headers = {"Authorization": f"Bearer {account.api_key}"}

    try:
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code == 200:
            data = response.json()
            # Parse the response - adjust field names based on actual API response
            return parse_quota_response(data)
        elif response.status_code == 401:
            print(f"  [ERROR] Authentication failed for {account.email}")
            return None
        elif response.status_code == 403:
            print(f"  [ERROR] Access denied for {account.email}")
            return None
        else:
            print(f"  [ERROR] API returned status {response.status_code} for {account.email}")
            return None
    except requests.exceptions.Timeout:
        print(f"  [ERROR] Request timeout for {account.email}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"  [ERROR] Request failed for {account.email}: {e}")
        return None


def parse_quota_response(data: Dict[str, Any]) -> Optional[QuotaInfo]:
    """Parse quota data from API response.

    Expected structure:
    {
      "data": {
        "limits": [
          {"type": "TIME_LIMIT", "unit": 5, "usage": ..., "remaining": ..., ...},
          {"type": "TOKENS_LIMIT", "unit": 3, "number": ..., ...},  # Weekly
          {"type": "TOKENS_LIMIT", "unit": 6, "number": ..., ...},  # Monthly
        ]
      }
    }
    """
    quota_info = QuotaInfo()

    # Extract limits array from data.data.limits
    limits = data.get("data", {}).get("limits", [])
    if not limits:
        # Fallback for old format
        return None

    for limit_item in limits:
        limit_type = limit_item.get("type")
        unit = limit_item.get("unit")

        if limit_type == "TIME_LIMIT" and unit == 5:
            # 5 Hours Time Quota (in milliseconds)
            used_ms = float(limit_item.get("usage", 0))
            remaining_ms = float(limit_item.get("remaining", 5 * MS_PER_HOUR))
            percentage = float(limit_item.get("percentage", 0))
            next_reset = limit_item.get("nextResetTime", 0)
            quota_info.time_quota = TimeQuota(
                used=used_ms,
                remaining=remaining_ms,
                percentage=percentage,
                nextResetTime=next_reset
            )

        elif limit_type == "TOKENS_LIMIT":
            # number is in millions of tokens
            tokens_millions = int(limit_item.get("number", 0))
            tokens_count = tokens_millions * 1_000_000
            if unit == 3:
                # Weekly Tokens Quota
                quota_info.weekly_tokens = TokenQuota(
                    limit=tokens_count,
                    percentage=float(limit_item.get("percentage", 0)),
                    nextResetTime=limit_item.get("nextResetTime")
                )
            elif unit == 6:
                # Monthly Tokens Quota
                quota_info.monthly_tokens = TokenQuota(
                    limit=tokens_count,
                    percentage=float(limit_item.get("percentage", 0)),
                    nextResetTime=limit_item.get("nextResetTime")
                )

    # Return None if no quotas found
    if not any([quota_info.time_quota, quota_info.weekly_tokens, quota_info.monthly_tokens]):
        return None

    return quota_info


def format_bar(percentage: float, width: int = 10) -> str:
    """Create a visual progress bar."""
    filled = int(percentage / 100 * width)
    empty = width - filled
    return f"{'█' * filled}{'░' * empty}"


def format_time_quota(quota: TimeQuota, alert_threshold: float) -> str:
    """Format time quota as '1.2h / 5h (24%)' with alert indicator."""
    used_hours = quota.used / MS_PER_HOUR
    remaining_hours = quota.remaining / MS_PER_HOUR
    pct = quota.percentage
    alert = "⚠" if pct >= alert_threshold else ""
    return f"{used_hours:.1f}h / 5h ({pct:.0f}%){alert}"


def format_token_quota(quota: TokenQuota, alert_threshold: float, label: str) -> str:
    """Format token quota with abbreviated numbers."""
    limit = quota.limit
    pct = quota.percentage
    alert = "⚠" if pct >= alert_threshold else ""

    # Abbreviate large numbers
    if limit >= 1_000_000:
        return f"{limit/1_000_000:.1f}M ({pct:.0f}%){alert}"
    elif limit >= 1_000:
        return f"{limit/1_000:.1f}K ({pct:.0f}%){alert}"
    else:
        return f"{limit} ({pct:.0f}%){alert}"


def print_table(results: List[Dict], alert_threshold: int = 80):
    """Print results in a formatted table."""
    if not results:
        print("No results to display.")
        return

    # Table dimensions: Account, Email, 5H Time, Weekly Tokens, Monthly Tokens
    col_widths = [10, 22, 17, 17, 17]
    separator = "╠" + "╦".join(["═" * w for w in col_widths]) + "╣"
    top_border = "╔" + "╦".join(["═" * w for w in col_widths]) + "╗"
    bottom_border = "╚" + "╩".join(["═" * w for w in col_widths]) + "╝"

    header = "║" + "║".join([
        f"{'Account':^{col_widths[0]}}",
        f"{'Email':^{col_widths[1]}}",
        f"{'5H Time (Used)':^{col_widths[2]}}",
        f"{'Weekly Tokens':^{col_widths[3]}}",
        f"{'Monthly Tokens':^{col_widths[4]}}"
    ]) + "║"

    print(top_border)
    print(header)
    print(separator)

    for result in results:
        quota = result.get("quota")

        # Time quota
        if quota and quota.time_quota:
            time_str = format_time_quota(quota.time_quota, alert_threshold)
        else:
            time_str = "N/A"

        # Weekly tokens
        if quota and quota.weekly_tokens:
            weekly_str = format_token_quota(quota.weekly_tokens, alert_threshold, "W")
        else:
            weekly_str = "N/A"

        # Monthly tokens
        if quota and quota.monthly_tokens:
            monthly_str = format_token_quota(quota.monthly_tokens, alert_threshold, "M")
        else:
            monthly_str = "N/A"

        row = "║" + "║".join([
            f"{result['name']:<{col_widths[0]}}",
            f"{result['email']:<{col_widths[1]}}",
            f"{time_str:<{col_widths[2]}}",
            f"{weekly_str:<{col_widths[3]}}",
            f"{monthly_str:<{col_widths[4]}}"
        ]) + "║"
        print(row)

    print(bottom_border)


def print_json(results: List[Dict]):
    """Print results as JSON."""
    output = []
    for result in results:
        item = {
            "name": result["name"],
            "email": result["email"],
            "status": result["status"],
        }
        quota = result.get("quota")
        if quota:
            quota_data = {}
            if quota.time_quota:
                quota_data["time_quota"] = {
                    "used_ms": quota.time_quota.used,
                    "remaining_ms": quota.time_quota.remaining,
                    "percentage": quota.time_quota.percentage,
                    "nextResetTime": quota.time_quota.nextResetTime
                }
            if quota.weekly_tokens:
                quota_data["weekly_tokens"] = {
                    "limit": quota.weekly_tokens.limit,
                    "percentage": quota.weekly_tokens.percentage,
                    "nextResetTime": quota.weekly_tokens.nextResetTime
                }
            if quota.monthly_tokens:
                quota_data["monthly_tokens"] = {
                    "limit": quota.monthly_tokens.limit,
                    "percentage": quota.monthly_tokens.percentage,
                    "nextResetTime": quota.monthly_tokens.nextResetTime
                }
            item["quota"] = quota_data
        output.append(item)
    print(json.dumps(output, indent=2))


def print_alerts(results: List[Dict], threshold: int):
    """Print per-quota alerts for accounts exceeding the threshold."""
    has_alerts = False
    for result in results:
        quota = result.get("quota")
        if quota and quota.has_alert(threshold):
            has_alerts = True
            print(f"\n⚠ {result['name']} ({result['email']}):")
            alert_details = quota.get_alert_details(threshold)
            for detail in alert_details:
                print(f"    {detail}")

    if has_alerts:
        print(f"\n[Accounts with quota >= {threshold}%]\n")
    else:
        print(f"\n✓ All quotas below {threshold}% threshold.\n")


def main():
    parser = argparse.ArgumentParser(description="Monitor GLM account usage and balance.")
    parser.add_argument("--all", action="store_true", help="Show all accounts (default)")
    parser.add_argument("--account", type=int, metavar="N", help="Check specific account by number")
    parser.add_argument("--alert", action="store_true", help="Show only accounts exceeding threshold")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--threshold", type=int, default=80, help="Alert threshold percentage (default: 80)")
    args = parser.parse_args()

    accounts = load_accounts()
    config = load_config()

    if args.account:
        if args.account < 1 or args.account > len(accounts):
            print(f"Error: Account number must be between 1 and {len(accounts)}")
            sys.exit(1)
        accounts = [accounts[args.account - 1]]

    results = []
    for i, account in enumerate(accounts):
        quota = check_quota(account, config)
        status = "ok" if quota else "error"
        results.append({
            "name": account.name,
            "email": account.email,
            "quota": quota,
            "status": status
        })

    if args.json:
        print_json(results)
    else:
        if args.alert:
            print_alerts(results, args.threshold)
        else:
            print_table(results, args.threshold)


if __name__ == "__main__":
    main()
