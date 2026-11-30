from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.core.config import load_config
from app.core.storage import FileStorage
from app.models.execution import ExecutionCreate
from app.services.execution_service import ExecutionService
from app.services.discovery_service import DiscoveryService

BASE_DIR = Path(__file__).resolve().parent.parent
config = load_config(BASE_DIR / "config" / "config.yaml")
storage = FileStorage(BASE_DIR / config.storage.data_directory)
execution_service = ExecutionService(storage)
discovery_service = DiscoveryService(storage, config.discovery.kubernetes)

app = FastAPI(
    title="QA Infrastructure Monitor",
    version="0.1.0",
    description="Monitoramento e inventário de infraestrutura com execução local."
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "ui" / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def home():
    index_file = BASE_DIR / "app" / "ui" / "templates" / "index.html"
    return index_file.read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    return {"status": "ok", "application": config.application.name, "version": "0.1.0"}


@app.get("/api/config")
def get_public_config():
    # Expõe somente configurações não sensíveis necessárias à interface.
    return {
        "application": config.application.model_dump(),
        "execution": config.execution.model_dump(),
        "discovery": {
            "enabled": config.discovery.enabled,
            "kubernetes_enabled": config.discovery.kubernetes.enabled,
            "aws_enabled": config.discovery.aws.enabled,
            "aws_services": config.discovery.aws.services,
        },
        "publication_enabled": config.publication.enabled,
    }


@app.get("/api/executions")
def list_executions():
    return execution_service.list_executions()


@app.post("/api/executions", status_code=201)
def create_execution(payload: ExecutionCreate):
    return execution_service.create_execution(payload)


@app.get("/api/executions/{execution_id}")
def get_execution(execution_id: str):
    result = execution_service.get_execution(execution_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Execução não encontrada")
    return result


@app.post("/api/discovery/run", status_code=200)
def start_discovery():
    if not config.discovery.enabled or not config.discovery.kubernetes.enabled:
        raise HTTPException(status_code=409, detail="Discovery Kubernetes está desabilitado na configuração")
    try:
        return discovery_service.run_kubernetes()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Falha ao executar Discovery: {str(exc)[:400]}")


@app.get("/api/discovery")
def list_discoveries():
    records = []
    for summary_file in storage.discovery_dir.glob("*/summary.json"):
        item = storage.read_json(summary_file)
        if item:
            records.append(item)
    return sorted(records, key=lambda x: x.get("discovery_id", ""), reverse=True)


@app.get("/api/discovery/{discovery_id}")
def get_discovery(discovery_id: str):
    if not discovery_id.replace("-", "").isalnum():
        raise HTTPException(status_code=400, detail="Identificador inválido")
    result = storage.read_json(storage.discovery_dir / discovery_id / "inventory.json")
    if result is None:
        raise HTTPException(status_code=404, detail="Discovery não encontrado")
    return result
