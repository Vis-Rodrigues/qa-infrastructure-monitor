from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile
from typing import Any


class FileStorage:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.executions_dir = base_dir / "executions"
        self.discovery_dir = base_dir / "discovery"
        self.reports_dir = base_dir / "reports"
        for directory in (self.executions_dir, self.discovery_dir, self.reports_dir):
            directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def timestamp() -> str:
        return datetime.now(timezone.utc).isoformat()

    def write_json(self, path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        # Escrita atômica para evitar arquivos parcialmente gravados.
        fd, temp_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def read_json(self, path: Path) -> dict[str, Any] | None:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def list_execution_records(self) -> list[dict[str, Any]]:
        records = []
        for file in self.executions_dir.glob("*/execution.json"):
            try:
                item = self.read_json(file)
                if item:
                    records.append(item)
            except (json.JSONDecodeError, OSError):
                continue
        return sorted(records, key=lambda x: x.get("created_at", ""), reverse=True)
