import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import seed  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.models import Crop, State  # noqa: E402


def test_seed_round_trip_and_safety(tmp_path):
    source_url = f"sqlite:///{tmp_path / 'source.db'}"
    target_url = f"sqlite:///{tmp_path / 'target.db'}"
    seed_dir = tmp_path / "seed"

    engine = seed.make_engine(source_url)
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        session.add_all(
            [
                State(id=1, name="Uttar Pradesh", code="UP", name_hi="उत्तर प्रदेश"),
                Crop(id=1, name="Potato", name_hi="आलू", perishability="high"),
            ]
        )
        session.commit()

    manifest = seed.export_seed(source_url, seed_dir)
    assert manifest["tables"]["states"]["rows"] == 1
    seed.verify_seed(seed_dir)

    counts = seed.import_seed(target_url, seed_dir, if_empty=True)
    assert counts["states"] == 1
    assert counts["crops"] == 1

    # --if-empty is a no-op on a seeded database (Render start command).
    counts_again = seed.import_seed(target_url, seed_dir, if_empty=True)
    assert counts_again == counts

    # Without --replace, importing over existing data is refused.
    with pytest.raises(RuntimeError):
        seed.import_seed(target_url, seed_dir)


def test_seed_text_safe_and_legacy_gzip(tmp_path):
    import base64
    import json

    source_url = f"sqlite:///{tmp_path / 'source.db'}"
    seed_dir = tmp_path / "seed"

    engine = seed.make_engine(source_url)
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        session.add(State(id=1, name="Bihar", code="BR", name_hi="बिहार"))
        session.commit()

    # Default export is text-safe base64; checksums cover decoded gzip bytes.
    manifest = seed.export_seed(source_url, seed_dir)
    assert manifest["format"] == "base64-gzip-json-lines-v2"
    for info in manifest["tables"].values():
        assert info["file"].endswith(".jsonl.gz.b64")
        (seed_dir / info["file"]).read_text(encoding="ascii")  # must not raise
    seed.verify_seed(seed_dir)

    # Tampering with the encoded text is caught by the decoded checksum.
    states_file = seed_dir / manifest["tables"]["states"]["file"]
    original = states_file.read_bytes()
    states_file.write_bytes(base64.encodebytes(b"not the real gzip payload"))
    with pytest.raises(ValueError):
        seed.verify_seed(seed_dir)
    states_file.write_bytes(original)
    seed.verify_seed(seed_dir)

    # Legacy plain .jsonl.gz seeds still verify and import.
    legacy_manifest = {"format": "gzip-json-lines-v1", "tables": {}}
    for table, info in manifest["tables"].items():
        decoded = base64.b64decode((seed_dir / info["file"]).read_bytes())
        legacy_name = info["file"][: -len(".b64")]
        (seed_dir / legacy_name).write_bytes(decoded)
        (seed_dir / info["file"]).unlink()
        legacy_manifest["tables"][table] = {**info, "file": legacy_name}
    (seed_dir / "manifest.json").write_text(json.dumps(legacy_manifest))
    seed.verify_seed(seed_dir)
    counts = seed.import_seed(f"sqlite:///{tmp_path / 'legacy.db'}", seed_dir)
    assert counts["states"] == 1

    # Re-exporting as base64 removes stale plain-gzip files.
    seed.export_seed(source_url, seed_dir)
    assert not list(seed_dir.glob("*.jsonl.gz"))
    assert list(seed_dir.glob("*.jsonl.gz.b64"))
