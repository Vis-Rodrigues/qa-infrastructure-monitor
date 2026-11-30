from pathlib import Path
from pydantic import BaseModel, Field
import yaml


class ApplicationConfig(BaseModel):
    name: str = "QA Infrastructure Monitor"
    environment: str = "local"
    timezone: str = "America/Sao_Paulo"


class StorageConfig(BaseModel):
    mode: str = "files"
    data_directory: str = "data"
    executions_directory: str = "executions"
    discovery_directory: str = "discovery"
    reports_directory: str = "reports"
    config_directory: str = "config"


class ExecutionConfig(BaseModel):
    mode: str = "local"
    allow_scheduling: bool = False
    max_parallel_collectors: int = Field(default=4, ge=1, le=32)


class KubernetesDiscoveryConfig(BaseModel):
    enabled: bool = True
    contexts: list[str] = []
    namespaces: list[str] = []


class AwsDiscoveryConfig(BaseModel):
    enabled: bool = True
    profiles: list[str] = []
    regions: list[str] = ["sa-east-1"]
    services: list[str] = ["sqs", "redis", "rds", "aurora", "dynamodb", "s3"]


class DiscoveryConfig(BaseModel):
    enabled: bool = True
    kubernetes: KubernetesDiscoveryConfig = KubernetesDiscoveryConfig()
    aws: AwsDiscoveryConfig = AwsDiscoveryConfig()


class MonitoringConfig(BaseModel):
    enabled: bool = True
    default_interval_seconds: int = Field(default=30, ge=5)


class GithubConfig(BaseModel):
    owner: str = ""
    repository: str = ""
    branch: str = "main"
    base_path: str = ""
    authentication: str = "environment"


class PublicationConfig(BaseModel):
    enabled: bool = False
    github: GithubConfig = GithubConfig()


class SecurityConfig(BaseModel):
    read_only_infrastructure: bool = True
    mask_secrets_in_logs: bool = True
    max_log_payload_kb: int = Field(default=256, ge=16)


class AppConfig(BaseModel):
    application: ApplicationConfig = ApplicationConfig()
    storage: StorageConfig = StorageConfig()
    execution: ExecutionConfig = ExecutionConfig()
    discovery: DiscoveryConfig = DiscoveryConfig()
    monitoring: MonitoringConfig = MonitoringConfig()
    publication: PublicationConfig = PublicationConfig()
    security: SecurityConfig = SecurityConfig()


def load_config(path: Path) -> AppConfig:
    if not path.exists():
        raise FileNotFoundError(f"Arquivo de configuração não encontrado: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    config = AppConfig.model_validate(raw)
    if config.storage.mode != "files":
        raise ValueError("Esta versão da fundação suporta somente storage.mode: files")
    if config.execution.mode != "local":
        raise ValueError("Esta versão da fundação suporta somente execution.mode: local")
    if not config.security.read_only_infrastructure:
        raise ValueError("Acesso de infraestrutura deve permanecer somente leitura")
    return config
