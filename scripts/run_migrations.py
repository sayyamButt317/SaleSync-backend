"""Minimal SQL migration runner for the shared Supabase Postgres DB.

Applies every *.sql file in scripts/migrations/ in filename order, exactly once,
tracking what has run in a `schema_migrations` table. Safe for multiple devs on
one shared database: already-applied files are skipped.

Usage (from repo root, with DATABASE_URL in .env):
    python scripts/run_migrations.py            # apply pending migrations
    python scripts/run_migrations.py --status   # just show what's applied/pending

DATABASE_URL must be the Postgres connection string, e.g.
    postgresql://postgres:<pwd>@db.<ref>.supabase.co:5432/postgres
"""

import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.credentials_config import config  # noqa: E402

try:
    import psycopg2
except ImportError:
    sys.exit(
        "psycopg2 is required. Install it with:\n"
        "    pip install psycopg2-binary"
    )

MIGRATIONS_DIR = os.path.join(os.path.dirname(__file__), "migrations")


def _connect():
    dsn = config.DATABASE_URL
    if not dsn:
        sys.exit("DATABASE_URL is not set in the environment/.env")
    # Supabase requires SSL.
    return psycopg2.connect(dsn, sslmode="require")


def _ensure_tracking(cur):
    cur.execute(
        """
        create table if not exists schema_migrations (
            filename   text primary key,
            applied_at timestamptz default now()
        );
        """
    )


def _applied(cur) -> set[str]:
    cur.execute("select filename from schema_migrations;")
    return {row[0] for row in cur.fetchall()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true", help="Show status only")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(MIGRATIONS_DIR, "*.sql")))
    if not files:
        print("No migration files found.")
        return

    conn = _connect()
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            _ensure_tracking(cur)
            conn.commit()
            applied = _applied(cur)

            if args.status:
                for f in files:
                    name = os.path.basename(f)
                    mark = "applied" if name in applied else "PENDING"
                    print(f"  [{mark}] {name}")
                return

            pending = [f for f in files if os.path.basename(f) not in applied]
            if not pending:
                print("Nothing to do — all migrations already applied.")
                return

            for f in pending:
                name = os.path.basename(f)
                print(f"Applying {name} ...")
                with open(f, "r", encoding="utf-8") as fh:
                    cur.execute(fh.read())
                cur.execute(
                    "insert into schema_migrations (filename) values (%s);", (name,)
                )
                conn.commit()
                print(f"  [OK] {name} applied")
            print("Done.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
