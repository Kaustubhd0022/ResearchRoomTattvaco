"""Copy a Research Room database (SQLite) into a freshly migrated PostgreSQL database.

Spec §03.6: provision PostgreSQL → run Alembic → export → import → validate row
counts, relationships, constraints and indexes → test repository operations.

Usage:
    python -m ops.data_migration --source sqlite:///storage/research_room.db \\
        --target postgresql+psycopg://user:pw@host:5432/research_room [--dry-run] [--report out.json]

Safety:
- Source and target must both be at the same Alembic revision (the latest).
- The target must be empty apart from the seed rows migrations insert
  (source registry); those are replaced by the source's own rows.
- Everything is copied in ONE transaction; any error rolls back the target.
- Primary keys are preserved so every relationship survives; sequences are reset.
- Naive datetimes (SQLite stores no zone) are marked UTC, which is how the app writes them.
Validation: per-table row counts and content checksums must match. PostgreSQL
enforces foreign keys and CHECK constraints during the insert itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone

from alembic.runtime.migration import MigrationContext
from sqlalchemy import DateTime, Engine, create_engine, func, inspect, select, text

from core.models import Base

BATCH = 1000
SEEDED_TABLES = {"source_registry_entries"}  # tables migrations seed with data


class MigrationAbort(Exception):
    pass


@dataclass
class TableReport:
    table: str
    source_rows: int
    target_rows: int = 0
    source_checksum: str = ""
    target_checksum: str = ""

    @property
    def ok(self) -> bool:
        return self.source_rows == self.target_rows and self.source_checksum == self.target_checksum


@dataclass
class MigrationReport:
    source: str
    target: str
    revision: str | None
    dry_run: bool
    tables: list[TableReport] = field(default_factory=list)
    target_indexes: int = 0
    expected_indexes: int = 0
    sequences_reset: int = 0

    @property
    def ok(self) -> bool:
        return all(t.ok for t in self.tables) and self.target_indexes >= self.expected_indexes

    def to_dict(self) -> dict:
        d = asdict(self)
        d["ok"] = self.ok
        for t, td in zip(self.tables, d["tables"]):
            td["ok"] = t.ok
        return d


def _revision(engine: Engine) -> str | None:
    with engine.connect() as c:
        return MigrationContext.configure(c).get_current_revision()


def _utc(value):
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _normalise(value):
    """Canonical form for checksums, identical across dialects."""
    if isinstance(value, datetime):
        return _utc(value).astimezone(timezone.utc).isoformat(timespec="microseconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    if isinstance(value, float):
        return repr(round(value, 8))
    return value


def _rows(conn, table):
    order = [c for c in table.primary_key.columns] or list(table.columns)
    return conn.execute(select(table).order_by(*order))


def _checksum(conn, table) -> tuple[int, str]:
    digest, count = hashlib.sha256(), 0
    names = [c.name for c in table.columns]
    for row in _rows(conn, table):
        mapping = row._mapping
        digest.update(json.dumps([_normalise(mapping[n]) for n in names], default=str).encode())
        count += 1
    return count, digest.hexdigest()


def _datetime_columns(table) -> list[str]:
    return [c.name for c in table.columns if isinstance(c.type, DateTime)]


def migrate(source_url: str, target_url: str, *, dry_run: bool = False) -> MigrationReport:
    source, target = create_engine(source_url), create_engine(target_url)
    src_rev, tgt_rev = _revision(source), _revision(target)
    if src_rev is None or tgt_rev is None:
        raise MigrationAbort("Both databases must be migrated first: run `alembic upgrade head` on each.")
    if src_rev != tgt_rev:
        raise MigrationAbort(f"Revision mismatch: source {src_rev}, target {tgt_rev}. Upgrade both to head.")

    tables = list(Base.metadata.sorted_tables)  # dependency order
    report = MigrationReport(source=source.url.render_as_string(hide_password=True),
                             target=target.url.render_as_string(hide_password=True),
                             revision=src_rev, dry_run=dry_run)

    with target.connect() as tc:
        for table in tables:
            n = tc.scalar(select(func.count()).select_from(table)) or 0
            if n and table.name not in SEEDED_TABLES:
                raise MigrationAbort(f"Target table {table.name!r} already has {n} rows; use an empty, "
                                     "freshly migrated database.")

    with source.connect() as sc:
        for table in tables:
            count, checksum = _checksum(sc, table)
            report.tables.append(TableReport(table.name, count, source_checksum=checksum))
    if dry_run:
        return report

    with source.connect() as sc, target.begin() as tc:
        for table in reversed(tables):
            if table.name in SEEDED_TABLES:
                tc.execute(table.delete())
        for table in tables:
            dt_cols = _datetime_columns(table)
            batch = []
            for row in _rows(sc, table):
                values = dict(row._mapping)
                for col in dt_cols:
                    values[col] = _utc(values[col])
                batch.append(values)
                if len(batch) >= BATCH:
                    tc.execute(table.insert(), batch)
                    batch = []
            if batch:
                tc.execute(table.insert(), batch)
        if target.dialect.name == "postgresql":
            quote = target.dialect.identifier_preparer.quote
            for table in tables:
                if "id" in table.columns and table.c.id.primary_key:
                    qt = quote(table.name)  # names come from our own metadata; quoted regardless
                    tc.execute(text(
                        "SELECT setval(pg_get_serial_sequence(:tbl, 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {qt}), 1), "  # nosec B608 - quoted metadata identifier
                        f"(SELECT MAX(id) FROM {qt}) IS NOT NULL)"), {"tbl": table.name})
                    report.sequences_reset += 1

    with target.connect() as tc:
        by_name = {t.table: t for t in report.tables}
        for table in tables:
            count, checksum = _checksum(tc, table)
            by_name[table.name].target_rows, by_name[table.name].target_checksum = count, checksum
        insp = inspect(tc)
        report.target_indexes = sum(len(insp.get_indexes(t.name)) for t in tables)
    report.expected_indexes = sum(len(t.indexes) for t in tables)
    source.dispose()
    target.dispose()
    return report


def _print(report: MigrationReport) -> None:
    print(f"Source:   {report.source}\nTarget:   {report.target}\nRevision: {report.revision}"
          + ("  (dry run — nothing written)" if report.dry_run else ""))
    print(f"{'table':32} {'source':>8} {'target':>8}  checksum")
    for t in report.tables:
        status = "—" if report.dry_run else ("match" if t.ok else "MISMATCH")
        print(f"{t.table:32} {t.source_rows:>8} {t.target_rows if not report.dry_run else '':>8}  {status}")
    if not report.dry_run:
        print(f"Indexes on target: {report.target_indexes} (expected ≥ {report.expected_indexes}) · "
              f"sequences reset: {report.sequences_reset}")
        print("RESULT: OK — row counts and checksums match" if report.ok else "RESULT: FAILED")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", help="Write a JSON report to this path")
    args = parser.parse_args(argv)
    try:
        report = migrate(args.source, args.target, dry_run=args.dry_run)
    except MigrationAbort as exc:
        print(f"ABORTED: {exc}", file=sys.stderr)
        return 2
    _print(report)
    if args.report:
        with open(args.report, "w") as fh:
            json.dump(report.to_dict(), fh, indent=2)
    return 0 if (report.dry_run or report.ok) else 1


if __name__ == "__main__":
    sys.exit(main())
