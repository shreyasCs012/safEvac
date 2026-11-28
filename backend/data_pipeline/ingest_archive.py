"""Safely inventory and stage unique data files from ZIP archives.

Only inert data/document formats are eligible for extraction. Archive members
are treated as untrusted input; no scripts in an archive are ever executed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, BinaryIO


APPROVED_EXTENSIONS = {
    ".csv", ".tsv", ".json", ".geojson", ".md", ".txt", ".pdf",
    ".xlsx", ".xls", ".shp", ".shx", ".dbf", ".prj", ".tif",
    ".tiff", ".gpkg", ".parquet", ".yaml", ".yml", ".xml",
}
DEFAULT_MAX_ENTRIES = 10_000
DEFAULT_MAX_UNCOMPRESSED_BYTES = 2_000_000_000
DEFAULT_MAX_NESTING = 3
CHUNK_SIZE = 1024 * 1024


def _sha256_stream(stream: BinaryIO) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    while chunk := stream.read(CHUNK_SIZE):
        digest.update(chunk)
        size += len(chunk)
    return digest.hexdigest(), size


def _safe_member_path(member: str) -> PurePosixPath | None:
    normalized = member.replace("\\", "/")
    windows = PureWindowsPath(member)
    path = PurePosixPath(normalized)
    if (
        not normalized
        or path.is_absolute()
        or windows.is_absolute()
        or windows.drive
        or any(part in {"..", ""} for part in path.parts)
        or any(":" in part for part in path.parts)
    ):
        return None
    return path


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    unix_mode = info.external_attr >> 16
    return stat.S_ISLNK(unix_mode)


def inspect_archive(
    archive_path: str | Path,
    output_dir: str | Path,
    *,
    dry_run: bool = True,
    max_entries: int = DEFAULT_MAX_ENTRIES,
    max_uncompressed_bytes: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_nesting: int = DEFAULT_MAX_NESTING,
) -> dict[str, Any]:
    """Inventory a ZIP and one or more nested ZIP levels, optionally extracting.

    Unique approved files are extracted beneath an archive-specific directory.
    SHA-256 is global to the inventory, so repeated copies never become
    independent observations. Existing targets are never overwritten.
    """
    source = Path(archive_path).resolve()
    output = Path(output_dir).resolve()
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_archive": str(source),
        "output_directory": str(output),
        "dry_run": dry_run,
        "limits": {
            "max_entries": max_entries,
            "max_uncompressed_bytes": max_uncompressed_bytes,
            "max_nesting": max_nesting,
        },
        "entries": [],
    }
    seen_content: dict[str, str] = {}
    seen_archives: dict[str, str] = {}
    processed_entries = 0
    accounted_bytes = 0

    def append_record(record: dict[str, Any]) -> None:
        nonlocal processed_entries
        processed_entries += 1
        if processed_entries > max_entries:
            raise ValueError(f"Archive entry limit exceeded ({max_entries}).")
        manifest["entries"].append(record)

    def inspect_zip(
        zf: zipfile.ZipFile,
        *,
        archive_label: str,
        archive_chain: list[str],
        depth: int,
        outer: zipfile.ZipFile | None = None,
        nested_info: zipfile.ZipInfo | None = None,
        nested_bytes: bytes | None = None,
    ) -> None:
        nonlocal accounted_bytes
        for info in zf.infolist():
            member = info.filename
            directory = info.is_dir()
            record: dict[str, Any] = {
                "archive_path": str(source),
                "nested_archive_path": "!".join(archive_chain) if len(archive_chain) > 1 else "",
                "entry_path": member,
                "file_name": PurePosixPath(member.replace("\\", "/")).name,
                "extension": Path(member).suffix.lower(),
                "compressed_size": info.compress_size,
                "uncompressed_size": info.file_size,
                "sha256": None,
                "is_directory": directory,
                "is_nested_archive": False,
                "duplicate_of": None,
                "extraction_status": "directory" if directory else "pending",
                "parsing_error": None,
            }
            if directory:
                append_record(record)
                continue
            safe_path = _safe_member_path(member)
            if safe_path is None or _is_symlink(info):
                record["extraction_status"] = "unsafe_path"
                append_record(record)
                continue
            if accounted_bytes + info.file_size > max_uncompressed_bytes:
                record["extraction_status"] = "resource_limit"
                record["parsing_error"] = "Configured cumulative uncompressed-size limit exceeded."
                append_record(record)
                continue
            accounted_bytes += info.file_size
            try:
                with zf.open(info, "r") as stream:
                    digest, read_size = _sha256_stream(stream)
                if read_size != info.file_size:
                    raise OSError(f"Read {read_size} bytes, expected {info.file_size}.")
                record["sha256"] = digest
            except Exception as exc:  # damaged member does not stop remaining entries
                record["extraction_status"] = "parsing_error"
                record["parsing_error"] = f"{type(exc).__name__}: {exc}"
                append_record(record)
                continue

            if record["extension"] == ".zip" and digest in seen_archives:
                record["is_nested_archive"] = True
                record["duplicate_of"] = seen_archives[digest]
                record["extraction_status"] = "duplicate_nested_archive"
                append_record(record)
                continue
            if digest in seen_content:
                record["duplicate_of"] = seen_content[digest]
                record["extraction_status"] = "duplicate_content"
                append_record(record)
                continue
            seen_content[digest] = f"{archive_chain[-1]}!{member}"

            if record["extension"] == ".zip":
                record["is_nested_archive"] = True
                record["extraction_status"] = "nested_archive_inspected"
                append_record(record)
                if digest in seen_archives:
                    record["duplicate_of"] = seen_archives[digest]
                    record["extraction_status"] = "duplicate_nested_archive"
                    continue
                seen_archives[digest] = f"{archive_chain[-1]}!{member}"
                if depth >= max_nesting:
                    record["extraction_status"] = "nesting_limit"
                    continue
                try:
                    nested_read_limit = min(max_uncompressed_bytes, 256_000_000)
                    if info.file_size > nested_read_limit:
                        raise ValueError("Nested archive exceeds configured per-archive read limit.")
                    with zf.open(info, "r") as stream:
                        contents = stream.read(nested_read_limit + 1)
                    if len(contents) > nested_read_limit:
                        raise ValueError("Nested archive exceeds configured read limit.")
                    with zipfile.ZipFile(__import__("io").BytesIO(contents)) as inner:
                        nested_label = f"{archive_chain[-1]}!{member}"
                        inspect_zip(
                            inner,
                            archive_label=nested_label,
                            archive_chain=archive_chain + [member],
                            depth=depth + 1,
                        )
                except Exception as exc:
                    record["parsing_error"] = f"{type(exc).__name__}: {exc}"
                    record["extraction_status"] = "nested_archive_error"
                continue

            if record["extension"] not in APPROVED_EXTENSIONS:
                record["extraction_status"] = "unsupported_type"
                append_record(record)
                continue
            record["extraction_status"] = "dry_run_approved" if dry_run else "pending_extract"
            append_record(record)
            if dry_run:
                continue

            archive_folder = Path(PurePosixPath(Path(archive_chain[0]).stem))
            relative_parts = [archive_folder]
            for nested_name in archive_chain[1:]:
                relative_parts.append(Path(PurePosixPath(nested_name).stem))
            member_parts = list(safe_path.parts)
            if len(archive_chain) == 1 and member_parts and member_parts[0] == archive_folder.name:
                member_parts = member_parts[1:]
            relative_parts.append(Path(*member_parts))
            target = output.joinpath(*relative_parts).resolve()
            try:
                target.relative_to(output)
            except ValueError:
                record["extraction_status"] = "unsafe_path"
                continue
            if target.exists():
                record["extraction_status"] = "already_exists"
                record["extraction_path"] = str(target)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with zf.open(info, "r") as stream, target.open("xb") as destination:
                    copied_hash, copied_size = _sha256_stream_to(stream, destination)
                if copied_hash != digest or copied_size != info.file_size:
                    raise OSError("Extracted content checksum/size changed during copy.")
                record["extraction_status"] = "extracted"
                record["extraction_path"] = str(target)
            except Exception as exc:
                target.unlink(missing_ok=True)
                record["extraction_status"] = "extraction_error"
                record["parsing_error"] = f"{type(exc).__name__}: {exc}"

    try:
        with zipfile.ZipFile(source) as archive:
            inspect_zip(
                archive,
                archive_label=str(source),
                archive_chain=[source.name],
                depth=0,
            )
        manifest["archive_sha256"] = _hash_file(source)
    except Exception as exc:
        manifest["archive_error"] = f"{type(exc).__name__}: {exc}"

    statuses: dict[str, int] = {}
    for entry in manifest["entries"]:
        status = entry["extraction_status"]
        statuses[status] = statuses.get(status, 0) + 1
    manifest["summary"] = {
        "entries": len(manifest["entries"]),
        "unique_content_hashes": len(seen_content),
        "extracted": statuses.get("extracted", 0),
        "dry_run_approved": statuses.get("dry_run_approved", 0),
        "duplicates_skipped": statuses.get("duplicate_content", 0) + statuses.get("duplicate_nested_archive", 0),
        "unsupported": statuses.get("unsupported_type", 0),
        "errors": sum(v for k, v in statuses.items() if k.endswith("error") or k == "resource_limit"),
        "statuses": statuses,
    }
    return manifest


def _sha256_stream_to(source: BinaryIO, destination: BinaryIO) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(CHUNK_SIZE):
        digest.update(chunk)
        destination.write(chunk)
        size += len(chunk)
    return digest.hexdigest(), size


def _hash_file(path: Path) -> str:
    with path.open("rb") as stream:
        return _sha256_stream(stream)[0]


def write_manifest(manifest: dict[str, Any], destination: str | Path) -> None:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest", type=Path, help="Optional JSON inventory output path.")
    parser.add_argument("--dry-run", action="store_true", help="Inventory and hash only; do not extract.")
    parser.add_argument("--max-entries", type=int, default=DEFAULT_MAX_ENTRIES)
    parser.add_argument("--max-uncompressed-bytes", type=int, default=DEFAULT_MAX_UNCOMPRESSED_BYTES)
    parser.add_argument("--max-nesting", type=int, default=DEFAULT_MAX_NESTING)
    args = parser.parse_args(argv)
    if not args.archive.is_file():
        parser.error(f"Archive does not exist: {args.archive}")
    action = "Inventorying only" if args.dry_run else "Inventorying and staging unique approved files from"
    print(f"{action}: {args.archive}", file=sys.stderr)
    result = inspect_archive(
        args.archive,
        args.output,
        dry_run=args.dry_run,
        max_entries=args.max_entries,
        max_uncompressed_bytes=args.max_uncompressed_bytes,
        max_nesting=args.max_nesting,
    )
    if args.manifest:
        write_manifest(result, args.manifest)
        print(f"Wrote manifest: {args.manifest}", file=sys.stderr)
    print(json.dumps(result["summary"], indent=2))
    if result.get("archive_error"):
        print(result["archive_error"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
