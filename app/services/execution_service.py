from uuid import uuid4
from pathlib import Path
from app.core.storage import FileStorage
from app.models.execution import ExecutionCreate


class ExecutionService:
    def __init__(self, storage: FileStorage):
        self.storage = storage

    def create_execution(self, payload: ExecutionCreate) -> dict:
        execution_id = f"{payload.execution_type[:4].upper()}-{uuid4().hex[:12].upper()}"
        record = {
            "schema_version": "1.0",
            "execution_id": execution_id,
            "name": payload.name,
            "execution_type": payload.execution_type,
            "environment": payload.environment,
            "description": payload.description,
            "status": "pending",
            "created_at": self.storage.timestamp(),
            "updated_at": self.storage.timestamp(),
            "message": "Execução registrada. O coletor correspondente ainda não foi conectado."
        }
        directory = self.storage.executions_dir / execution_id
        self.storage.write_json(directory / "execution.json", record)
        # Arquivos reservados para evidências e resultados desta execução.
        for folder in ("metrics", "logs", "events", "analysis", "evidence"):
            (directory / folder).mkdir(parents=True, exist_ok=True)
        return record

    def list_executions(self) -> list[dict]:
        return self.storage.list_execution_records()

    def get_execution(self, execution_id: str) -> dict | None:
        # Impede traversal de diretório: somente IDs simples são aceitos.
        if not execution_id.replace("-", "").isalnum():
            return None
        return self.storage.read_json(
            self.storage.executions_dir / execution_id / "execution.json"
        )
