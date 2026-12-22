"""Export/import a compact production seed for the crop-forecast database.

Why this exists
---------------
The local SQLite database is ~23 MB and free web-service filesystems are
ephemeral, so the database file itself is not committed. Instead, the tables
are exported to deterministic gzip JSON-lines files under ``backend/seed/``
and imported into PostgreSQL (Neon/Supabase) or SQLite. The committed form
is base64 text (``*.jsonl.gz.b64``, ~3.1 MB total) wrapping the exact gzip
bytes, so the whole repository stays text-safe for tooling that only accepts
UTF-8 files; import/verify transparently accept both ``.jsonl.gz.b64`` and
plain ``.jsonl.gz``. Manifest checksums are always over the decoded gzip
bytes, so integrity is verified against the real data either way.

Examples (run from the ``backend/`` directory)::

    # Export from the local SQLite database
    python scripts/seed.py export --database-url sqlite:///./crop_forecast.db

    # Import into production PostgreSQL (DATABASE_URL from the environment)
    python scripts/seed.py import --if-empty

    # Verify seed checksums/counts without touching a database
    python scripts/seed.py verify

Import is safe by default: it refuses to write into a non-empty database
unless ``--replace`` is passed. ``--if-empty`` makes it a no-op when data is
already present, which is what the Render start command uses.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import io
import hashlib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

# Allow running as `python scripts/seed.py` from backend/ (app package lives
# in backend/) and from the repository root.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import Date, DateTime, Float, Integer, create_engine, func, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import models  # noqa: E402,F401  (registers tables on Base.metadata)
from app.db.base import Base  # noqa: E402

DEFAULT_SEED_DIR = BACKEND_DIR / "seed"
MANIFEST_NAME = "manifest.json"
# Foreign-key-safe insertion order; deletion uses the reverse.
TABLE_ORDER = [
    "states",
    "districts",
    "markets",
    "crops",
    "daily_prices",
    "daily_weather",
    "forecasts",
    "model_metrics",
]
BATCH_SIZE = 5000


def normalise_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def make_engine(database_url: str):
    url = normalise_database_url(database_url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def _serialise(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _deserialise(column, value):
    if value is None:
        return None
    if isinstance(column.type, DateTime):
        return datetime.fromisoformat(value)
    if isinstance(column.type, Date):
        return date.fromisoformat(value)
    if isinstance(column.type, Integer):
        return int(value)
    if isinstance(column.type, Float):
        return float(value)
    return value


def _read_seed_bytes(path: Path) -> bytes:
    """Return the decoded gzip bytes for a .jsonl.gz or .jsonl.gz.b64 file."""
    if path.name.endswith(".b64"):
        return base64.b64decode(path.read_bytes(), validate=False)
    return path.read_bytes()


def _write_seed_file(path: Path, gzip_bytes: bytes) -> None:
    if path.name.endswith(".b64"):
        encoded = base64.encodebytes(gzip_bytes)  # 76-char wrapped lines
        path.write_bytes(encoded)
    else:
        path.write_bytes(gzip_bytes)


def export_seed(
    database_url: str,
    seed_dir: Path = DEFAULT_SEED_DIR,
    *,
    encoding: str = "base64",
) -> dict:
    """Export all application tables to ``seed_dir``.

    ``encoding="base64"`` (default) writes text-safe ``.jsonl.gz.b64``
    files; ``encoding="gzip"`` writes plain binary ``.jsonl.gz`` files.
    Either way the manifest ``sha256``/``bytes`` describe the decoded gzip
    content, and any stale file in the other encoding is removed.
    """
    if encoding not in ("base64", "gzip"):
        raise ValueError(f"Unknown seed encoding: {encoding}")
    seed_dir.mkdir(parents=True, exist_ok=True)
    engine = make_engine(database_url)
    suffix = ".jsonl.gz.b64" if encoding == "base64" else ".jsonl.gz"
    manifest: dict = {
        "format": "base64-gzip-json-lines-v2" if encoding == "base64" else "gzip-json-lines-v1",
        "exported_at_utc": datetime.now().astimezone().isoformat(),
        "tables": {},
    }
    with Session(engine) as session:
        for table_name in TABLE_ORDER:
            table = Base.metadata.tables[table_name]
            columns = [column.name for column in table.columns]
            path = seed_dir / f"{table_name}{suffix}"
            count = 0
            buffer = io.BytesIO()
            # mtime=0 keeps the archive byte-for-byte reproducible.
            with gzip.GzipFile(
                filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0
            ) as gz:
                rows = session.execute(
                    select(table).order_by(table.c.id)
                ).mappings()
                for row in rows:
                    record = {name: _serialise(row[name]) for name in columns}
                    gz.write(
                        (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
                    )
                    count += 1
            gzip_bytes = buffer.getvalue()
            _write_seed_file(path, gzip_bytes)
            # Remove a stale file in the other encoding for this table.
            stale_suffix = ".jsonl.gz" if encoding == "base64" else ".jsonl.gz.b64"
            stale = seed_dir / f"{table_name}{stale_suffix}"
            if stale.exists():
                stale.unlink()
            manifest["tables"][table_name] = {
                "file": path.name,
                "rows": count,
                "bytes": len(gzip_bytes),
                "encoded_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(gzip_bytes).hexdigest(),
            }
            print(f"exported {table_name}: {count} rows -> {path.name} ({path.stat().st_size} bytes)")
    (seed_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def load_manifest(seed_dir: Path = DEFAULT_SEED_DIR) -> dict:
    path = seed_dir / MANIFEST_NAME
    if not path.exists():
        raise FileNotFoundError(f"Seed manifest not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify_seed(seed_dir: Path = DEFAULT_SEED_DIR) -> dict:
    manifest = load_manifest(seed_dir)
    for table_name, info in manifest["tables"].items():
        path = seed_dir / info["file"]
        if not path.exists():
            raise FileNotFoundError(f"Seed file missing: {path}")
        gzip_bytes = _read_seed_bytes(path)
        actual = hashlib.sha256(gzip_bytes).hexdigest()
        if actual != info["sha256"]:
            raise ValueError(f"Checksum mismatch for {path.name}")
        if "bytes" in info and len(gzip_bytes) != info["bytes"]:
            raise ValueError(f"Size mismatch for {path.name}")
        with gzip.open(io.BytesIO(gzip_bytes), "rt", encoding="utf-8") as handle:
            rows = sum(1 for _ in handle)
        if rows != info["rows"]:
            raise ValueError(f"Row-count mismatch for {path.name}: {rows} != {info['rows']}")
        print(f"verified {table_name}: {rows} rows, sha256 ok")
    return manifest


def _table_counts(session: Session) -> dict[str, int]:
    return {
        name: session.scalar(select(func.count()).select_from(Base.metadata.tables[name])) or 0
        for name in TABLE_ORDER
    }


def _reset_postgres_sequences(session: Session) -> None:
    """After inserting explicit IDs, move each serial sequence past MAX(id)."""
    if session.bind is None or session.bind.dialect.name != "postgresql":
        return
    for table_name in TABLE_ORDER:
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence(:table, 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table_name}), 1), "
                f"EXISTS (SELECT 1 FROM {table_name}))"
            ),
            {"table": table_name},
        )


def import_seed(
    database_url: str,
    seed_dir: Path = DEFAULT_SEED_DIR,
    *,
    if_empty: bool = False,
    replace: bool = False,
) -> dict[str, int]:
    """Create tables if needed and import the seed.

    Refuses to modify a non-empty database unless ``replace`` is set.
    With ``if_empty``, a non-empty database is left untouched (exit success).
    """
    manifest = verify_seed(seed_dir)
    engine = make_engine(database_url)
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        counts = _table_counts(session)
        non_empty = {name: n for name, n in counts.items() if n}
        if non_empty and if_empty and not replace:
            print(f"database already seeded ({non_empty}); skipping import")
            return counts
        if non_empty and not replace:
            raise RuntimeError(
                f"Refusing to import into a non-empty database: {non_empty}. "
                "Pass --replace to delete existing rows first."
            )
        if replace:
            for table_name in reversed(TABLE_ORDER):
                session.execute(Base.metadata.tables[table_name].delete())
            session.commit()

        for table_name in TABLE_ORDER:
            table = Base.metadata.tables[table_name]
            path = seed_dir / manifest["tables"][table_name]["file"]
            batch: list[dict] = []
            inserted = 0
            with gzip.open(
                io.BytesIO(_read_seed_bytes(path)), "rt", encoding="utf-8"
            ) as handle:
                for line in handle:
                    record = json.loads(line)
                    batch.append(
                        {
                            column.name: _deserialise(column, record.get(column.name))
                            for column in table.columns
                        }
                    )
                    if len(batch) >= BATCH_SIZE:
                        session.execute(table.insert(), batch)
                        inserted += len(batch)
                        batch = []
            if batch:
                session.execute(table.insert(), batch)
                inserted += len(batch)
            session.commit()
            print(f"imported {table_name}: {inserted} rows")
        _reset_postgres_sequences(session)
        session.commit()
        return _table_counts(session)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser("export", help="Export DB tables to seed files")
    export_parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", "sqlite:///./crop_forecast.db"))
    export_parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)
    export_parser.add_argument(
        "--encoding",
        choices=["base64", "gzip"],
        default="base64",
        help="base64 writes text-safe .jsonl.gz.b64 (default); gzip writes plain .jsonl.gz",
    )

    import_parser = subparsers.add_parser("import", help="Import seed files into a database")
    import_parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", "sqlite:///./crop_forecast.db"))
    import_parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)
    import_parser.add_argument("--if-empty", action="store_true", help="No-op if the database already has data")
    import_parser.add_argument("--replace", action="store_true", help="Delete existing rows before importing")

    verify_parser = subparsers.add_parser("verify", help="Verify seed checksums and row counts")
    verify_parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)

    args = parser.parse_args(argv)
    if args.command == "export":
        export_seed(args.database_url, args.seed_dir, encoding=args.encoding)
    elif args.command == "import":
        counts = import_seed(
            args.database_url, args.seed_dir, if_empty=args.if_empty, replace=args.replace
        )
        print(f"database counts: {counts}")
    else:
        verify_seed(args.seed_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
