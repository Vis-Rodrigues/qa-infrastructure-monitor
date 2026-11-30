import json
from pathlib import Path
from app.core.storage import FileStorage


def test_write_and_read_json(tmp_path: Path):
    storage = FileStorage(tmp_path)
    target = storage.executions_dir / "TEST-001" / "execution.json"
    payload = {"execution_id": "TEST-001", "status": "pending"}
    storage.write_json(target, payload)
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    assert storage.read_json(target) == payload
