"""View data from all app tables through code (uses the backend Supabase client).

Because RLS is enabled on every table, this only returns rows when SUPABASE_KEY
is the service_role secret key (which bypasses RLS). With the publishable/anon
key it will show 0 rows for everything — that's RLS working as intended.

Usage:
    python scripts/dump_tables.py
    python scripts/dump_tables.py --limit 20
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.config.credentials_config import config  # noqa: E402
from app.db.connection import get_supabase  # noqa: E402

TABLES = [
    config.SUPABASE_TABLE_BUSINESS_DETAILS,   # businessDetails
    config.SUPABASE_TABLE_LEADS,              # leads
    config.SUPABASE_TABLE_APPOINTMENT,        # appointment
    config.SUPABASE_TABLE_PROPERTIES,         # properties
    config.SUPABASE_TABLE_QUALIFIED_LEADS,    # qualified_leads
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    key = config.SUPABASE_KEY or ""
    if key.startswith("sb_secret_"):
        key_kind = "secret key (bypasses RLS)"
    elif key.startswith("eyJ"):
        key_kind = "legacy service_role JWT (bypasses RLS)"
    elif key.startswith("sb_publishable"):
        key_kind = "publishable/anon (RLS-limited!)"
    else:
        key_kind = "unknown/empty"
    print(f"Using SUPABASE_KEY: {key_kind}\n")

    sb = get_supabase()
    for table in TABLES:
        try:
            res = sb.table(table).select("*").limit(args.limit).execute()
            rows = res.data or []
            print(f"=== {table} === ({len(rows)} row(s), showing up to {args.limit})")
            for r in rows:
                print("  ", r)
            if not rows:
                print("   (no rows visible)")
        except Exception as exc:
            print(f"=== {table} === ERROR: {repr(exc)[:200]}")
        print()


if __name__ == "__main__":
    main()
