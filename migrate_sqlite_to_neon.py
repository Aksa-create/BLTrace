"""
Migrate CampusLost data from SQLite to Neon PostgreSQL.

Run from the campuslost_work project root:
  Windows PowerShell:
    $env:SQLITE_PATH="instance/campuslost.db"
    $env:NEON_DATABASE_URL="postgresql://USER:PASSWORD@HOST/DB?sslmode=require"
    python migrate_sqlite_to_neon.py

The script refuses to migrate if the destination already contains rows.
It preserves primary keys and validates row counts after migration.
"""
import os
import sys
from pathlib import Path

from flask import Flask
from sqlalchemy import create_engine, inspect, MetaData, Table, select, text
from sqlalchemy.engine import make_url

PROJECT_DIR = Path(__file__).resolve().parent
SQLITE_PATH = Path(os.environ.get("SQLITE_PATH", PROJECT_DIR / "instance" / "campuslost.db"))
DATABASE_URL = os.environ.get("NEON_DATABASE_URL") or os.environ.get("DATABASE_URL")

TABLE_ORDER = ["user", "report", "claim", "conversation", "message"]


def normalize_postgres_url(url: str) -> str:
    parsed = make_url(url)
    if parsed.drivername == "postgres":
        parsed = parsed.set(drivername="postgresql")
    # Prefer psycopg 3 if a plain PostgreSQL URL was provided.
    if parsed.drivername == "postgresql":
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def main():
    if not SQLITE_PATH.is_file():
        sys.exit(f"ERROR: SQLite database not found: {SQLITE_PATH}")
    if not DATABASE_URL:
        sys.exit(
            "ERROR: Set NEON_DATABASE_URL to your Neon connection string. "
            "Do not put the URL in source code or commit it to Git."
        )

    source_url = f"sqlite:///{SQLITE_PATH.as_posix()}"
    source_engine = create_engine(source_url)
    target_url = normalize_postgres_url(DATABASE_URL)
    target_engine = create_engine(target_url, pool_pre_ping=True)

    # Import the application's models without calling create_app(), because
    # create_app() seeds demo users/reports automatically.
    sys.path.insert(0, str(PROJECT_DIR))
    from app import db
    import app.models  # registers all model tables in db.metadata

    flask_app = Flask("campuslost_migration")
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = target_url
    flask_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(flask_app)

    try:
        with source_engine.connect() as source_conn, target_engine.connect() as target_conn:
            source_tables = set(inspect(source_engine).get_table_names())
            required = set(TABLE_ORDER)
            missing = required - source_tables
            if missing:
                sys.exit(f"ERROR: SQLite database is missing tables: {', '.join(sorted(missing))}")

            # Create the schema from the application's current SQLAlchemy models.
            with flask_app.app_context():
                db.create_all()

            target_inspector = inspect(target_engine)
            target_tables = set(target_inspector.get_table_names())
            for name in TABLE_ORDER:
                if name not in target_tables:
                    sys.exit(f"ERROR: Target schema is missing table '{name}'.")

            # Refuse to merge with existing data or demo-seeded data.
            existing_counts = {}
            for name in TABLE_ORDER:
                table = Table(name, MetaData(), autoload_with=target_engine)
                existing_counts[name] = target_conn.execute(
                    select(text("count(*)")).select_from(table)
                ).scalar_one()
            nonempty = {name: count for name, count in existing_counts.items() if count}
            if nonempty:
                sys.exit(
                    "ERROR: Neon target is not empty. No data was copied. "
                    f"Existing row counts: {nonempty}. Use a new/empty Neon database "
                    "or intentionally clear it after making a backup."
                )

            source_meta = MetaData()
            source_meta.reflect(bind=source_engine, only=TABLE_ORDER)
            source_counts = {}
            copied_counts = {}

            # One transaction: either all tables copy or none do.
            with target_engine.begin() as target_conn:
                for name in TABLE_ORDER:
                    source_table = source_meta.tables[name]
                    target_table = db.metadata.tables[name]
                    rows = source_conn.execute(select(source_table)).mappings().all()
                    source_counts[name] = len(rows)
                    if rows:
                        target_columns = {column.name for column in target_table.columns}
                        cleaned_rows = [
                            {key: value for key, value in dict(row).items() if key in target_columns}
                            for row in rows
                        ]
                        target_conn.execute(target_table.insert(), cleaned_rows)
                    copied_counts[name] = len(rows)

                # Explicit IDs were copied; advance PostgreSQL serial sequences.
                for name in TABLE_ORDER:
                    table = db.metadata.tables[name]
                    pk = list(table.primary_key.columns)
                    if len(pk) != 1 or not isinstance(pk[0].type.python_type, type):
                        continue
                    column = pk[0]
                    if column.name != "id":
                        continue
                    sequence = target_conn.execute(
                        text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                        {"table_name": name, "column_name": "id"},
                    ).scalar_one_or_none()
                    if sequence:
                        max_id = target_conn.execute(
                            text(f'SELECT MAX("id") FROM "{name}"')
                        ).scalar_one_or_none()
                        if max_id is not None:
                            target_conn.execute(
                                text("SELECT setval(:sequence_name, :last_value, true)"),
                                {"sequence_name": sequence, "last_value": max_id},
                            )

            # Verify target counts against SQLite counts.
            mismatches = {}
            with target_engine.connect() as target_conn:
                for name in TABLE_ORDER:
                    table = Table(name, MetaData(), autoload_with=target_engine)
                    actual = target_conn.execute(
                        select(text("count(*)")).select_from(table)
                    ).scalar_one()
                    if actual != source_counts[name]:
                        mismatches[name] = {"sqlite": source_counts[name], "neon": actual}

            if mismatches:
                sys.exit(f"ERROR: Migration finished but count validation failed: {mismatches}")

            print("Migration completed and row counts match.")
            for name in TABLE_ORDER:
                print(f"  {name}: {source_counts[name]} rows copied")
            print("\nNext: set DATABASE_URL in Vercel to the Neon connection string.")
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    main()
