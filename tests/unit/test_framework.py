from ingestion.framework import RawManifest, new_batch_id, raw_prefix


def test_manifest_roundtrip():
    m = RawManifest(
        source="s",
        dataset="d",
        version="v1",
        url="http://x",
        file_name="f.csv",
        bucket="raw-files",
        key="s/d/v1/f.csv",
        sha256="0" * 64,
        size=1,
        rows=1,
        retrieved_at="2026-12-03T00:00:00+00:00",
    )
    assert RawManifest.from_dict(m.to_dict()) == m
    assert m.uri == "s3://raw-files/s/d/v1/f.csv"


def test_ids_and_prefix():
    assert raw_prefix("unicef", "nutrition", "2026-12-03") == "unicef/nutrition/2026-12-03"
    bid = new_batch_id("unicef", "2026-12-03")
    assert bid.startswith("unicef-2026-12-03-") and len(bid) == len("unicef-2026-12-03-") + 8
