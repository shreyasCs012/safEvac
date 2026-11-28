import io
import json
import zipfile

from data_pipeline.ingest_archive import inspect_archive


def _zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


def test_inspection_deduplicates_by_content_and_dry_run_does_not_extract(tmp_path):
    archive_path = tmp_path / "incoming.zip"
    archive_path.write_bytes(
        _zip_bytes(
            [
                ("one/data.csv", "a,b\n1,2\n"),
                ("two/renamed.csv", "a,b\n1,2\n"),
                ("scripts/run.py", "print('not data')\n"),
            ]
        )
    )
    output = tmp_path / "raw"

    manifest = inspect_archive(archive_path, output, dry_run=True)

    assert not output.exists()
    records = [record for record in manifest["entries"] if not record["is_directory"]]
    assert records[0]["sha256"] == records[1]["sha256"]
    assert records[1]["duplicate_of"].endswith(records[0]["entry_path"])
    assert records[0]["extraction_status"] == "dry_run_approved"
    assert records[2]["extraction_status"] == "unsupported_type"


def test_inspection_extracts_only_first_copy_without_overwrite(tmp_path):
    archive_path = tmp_path / "incoming.zip"
    archive_path.write_bytes(
        _zip_bytes(
            [
                ("first/data.csv", "a,b\n1,2\n"),
                ("second/data.csv", "a,b\n1,2\n"),
            ]
        )
    )
    output = tmp_path / "raw"

    manifest = inspect_archive(archive_path, output, dry_run=False)

    assert len(list(output.rglob("*.csv"))) == 1
    assert manifest["summary"]["extracted"] == 1
    assert manifest["summary"]["duplicates_skipped"] == 1


def test_path_traversal_is_recorded_and_never_written(tmp_path):
    archive_path = tmp_path / "incoming.zip"
    archive_path.write_bytes(_zip_bytes([("../escape.csv", "x\n1\n")]))
    output = tmp_path / "raw"

    manifest = inspect_archive(archive_path, output, dry_run=False)

    assert manifest["entries"][0]["extraction_status"] == "unsafe_path"
    assert not (tmp_path / "escape.csv").exists()


def test_existing_raw_file_is_never_overwritten(tmp_path):
    archive_path = tmp_path / "incoming.zip"
    archive_path.write_bytes(_zip_bytes([("data.csv", "archive copy\n")]))
    output = tmp_path / "raw"
    target = output / "incoming" / "data.csv"
    target.parent.mkdir(parents=True)
    target.write_text("preserve this raw file\n", encoding="utf-8")

    manifest = inspect_archive(archive_path, output, dry_run=False)

    assert target.read_text(encoding="utf-8") == "preserve this raw file\n"
    assert manifest["entries"][0]["extraction_status"] == "already_exists"
