"""Backups for Research Room: database + uploaded documents + manifest.

    python -m ops.backup create [--dest backups] [--keep 14]
    python -m ops.backup verify backups/research-room-20261201T020000Z

A backup is a directory containing:
- ``database.sqlite3`` (SQLite online backup API; safe while the app runs) or
  ``database.pgdump`` (pg_dump custom format; restore with pg_restore);
- ``documents.tar.gz`` (STORAGE_DIR/documents);
- ``manifest.json`` (time, schema revision, per-table row counts, SHA-256 of each file).

The PostgreSQL password is passed to pg_dump through the PGPASSWORD environment
variable, never on the command line. Restore steps are in docs/DEPLOYMENT.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess  # nosec B404 - used only for pg_dump with a fixed argv
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url

from config import PROJECT_ROOT, get_settings
from core.database import get_schema_status
from core.models import Base

PREFIX = "research-room-"


class BackupError(Exception):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _row_counts(url: str) -> dict[str, int]:
    engine = create_engine(url)
    try:
        with engine.connect() as c:
            return {t.name: c.scalar(select(func.count()).select_from(t)) or 0 for t in Base.metadata.sorted_tables}
    finally:
        engine.dispose()


def _backup_sqlite(db_path: Path, out: Path) -> None:
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)
        result = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise BackupError(f"SQLite integrity check failed on the copy: {result}")
    finally:
        dst.close()
        src.close()


def pg_dump_command(url: str, out: Path) -> tuple[list[str], dict[str, str]]:
    """argv and environment for pg_dump. The password goes in PGPASSWORD, not argv."""
    u = make_url(url)
    # Absolute path, list argv, no shell: nothing from users reaches this command.
    argv = [shutil.which("pg_dump") or "pg_dump", "--format=custom", "--no-owner", f"--file={out}",
            f"--host={u.host or 'localhost'}", f"--port={u.port or 5432}",
            f"--username={u.username or ''}", u.database or ""]
    env = dict(os.environ)
    if u.password:
        env["PGPASSWORD"] = u.password
    return argv, env


def create(dest: Path | None = None, keep: int | None = None) -> Path:
    settings = get_settings()
    status = get_schema_status()
    if not status.is_up_to_date:
        raise BackupError(f"Schema is not at the latest revision ({status.current_revision}); migrate first.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = (dest or settings.storage_dir.parent / "backups")
    if not dest.is_absolute():
        dest = PROJECT_ROOT / dest
    target = dest / f"{PREFIX}{stamp}"
    target.mkdir(parents=True, exist_ok=False)
    os.chmod(target, 0o700)

    url = settings.database_url
    files: dict[str, str] = {}
    if settings.is_sqlite:
        db_file = target / "database.sqlite3"
        _backup_sqlite(Path(make_url(url).database), db_file)
    else:
        if shutil.which("pg_dump") is None:
            shutil.rmtree(target)
            raise BackupError("pg_dump is not installed on this machine; install the PostgreSQL client tools.")
        db_file = target / "database.pgdump"
        argv, env = pg_dump_command(url, db_file)
        proc = subprocess.run(argv, env=env, capture_output=True, text=True)  # nosec B603 - fixed argv, no shell
        if proc.returncode != 0:
            shutil.rmtree(target)
            raise BackupError(f"pg_dump failed: {proc.stderr.strip()[:500]}")
    files[db_file.name] = _sha256(db_file)

    docs_archive = target / "documents.tar.gz"
    with tarfile.open(docs_archive, "w:gz") as tar:
        if settings.documents_dir.exists():
            tar.add(settings.documents_dir, arcname="documents")
    files[docs_archive.name] = _sha256(docs_archive)

    manifest = {"created_at": stamp, "schema_revision": status.current_revision,
                "database": "sqlite" if settings.is_sqlite else "postgresql",
                "row_counts": _row_counts(url), "files": files}
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2))
    for p in target.iterdir():
        os.chmod(p, 0o600)
    if keep:
        prune(dest, keep)
    return target


def prune(dest: Path, keep: int) -> list[Path]:
    backups = sorted(p for p in dest.glob(f"{PREFIX}*") if p.is_dir())
    removed = backups[:-keep] if keep > 0 else []
    for p in removed:
        shutil.rmtree(p)
    return removed


def verify(backup_dir: Path) -> dict:
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.exists():
        raise BackupError("manifest.json is missing")
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest["files"].items():
        path = backup_dir / name
        if not path.exists():
            raise BackupError(f"{name} is missing")
        if _sha256(path) != expected:
            raise BackupError(f"{name} does not match its checksum")
    db = backup_dir / "database.sqlite3"
    if db.exists():
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("SQLite integrity check failed")
        finally:
            con.close()
        counts = _row_counts(f"sqlite:///{db}")
        if counts != manifest["row_counts"]:
            raise BackupError("Row counts differ from the manifest")
    with tarfile.open(backup_dir / "documents.tar.gz") as tar:
        for member in tar.getmembers():
            if member.name.startswith("/") or ".." in Path(member.name).parts:
                raise BackupError(f"Unsafe path in documents archive: {member.name}")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Research Room backups")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--dest", type=Path)
    c.add_argument("--keep", type=int, help="Keep only the newest N backups in --dest")
    v = sub.add_parser("verify")
    v.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "create":
            path = create(args.dest, args.keep)
            print(f"Backup created: {path}")
        else:
            manifest = verify(args.path)
            print(f"Backup OK: revision {manifest['schema_revision']}, "
                  f"{sum(manifest['row_counts'].values())} rows, files verified")
    except BackupError as exc:
        print(f"BACKUP FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
