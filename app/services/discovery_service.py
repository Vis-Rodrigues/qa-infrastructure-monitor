from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
import yaml

from app.collectors.kubernetes.discovery_collector import KubernetesDiscoveryCollector
from app.core.storage import FileStorage


class DiscoveryService:
    def __init__(self, storage: FileStorage, kubernetes_config):
        self.storage = storage
        self.kubernetes_config = kubernetes_config

    def run_kubernetes(self) -> dict:
        discovery_id = f"DISC-K8S-{uuid4().hex[:10].upper()}"
        collector = KubernetesDiscoveryCollector(
            contexts=self.kubernetes_config.contexts,
            namespaces=self.kubernetes_config.namespaces,
        )
        result = collector.discover()
        result["discovery_id"] = discovery_id
        result["discovery_type"] = "kubernetes"
        directory = self.storage.discovery_dir / discovery_id
        directory.mkdir(parents=True, exist_ok=True)
        self.storage.write_json(directory / "inventory.json", result)
        (directory / "inventory.yaml").write_text(
            yaml.safe_dump(result, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        metric_catalog = self._metric_catalog(result)
        (directory / "metrics-catalog.yaml").write_text(
            yaml.safe_dump(metric_catalog, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        summary = {
            "discovery_id": discovery_id,
            "discovery_type": "kubernetes",
            "overall_status": result.get("overall_status"),
            "clusters": len(result.get("clusters", [])),
            "resources": self._resource_counts(result),
            "path": str(directory),
        }
        self.storage.write_json(directory / "summary.json", summary)
        return summary

    @staticmethod
    def _resource_counts(result: dict) -> dict:
        counts = {"namespaces": 0, "nodes": 0, "workloads": 0, "pods": 0,
                  "services": 0, "ingresses": 0, "hpas": 0, "pvcs": 0,
                  "jobs": 0, "cronjobs": 0, "events": 0}
        for cluster in result.get("clusters", []):
            for key in counts:
                counts[key] += len(cluster.get(key, []))
        return counts

    @staticmethod
    def _metric_catalog(result: dict) -> dict:
        catalog = {"schema_version": "1.0", "provider": "kubernetes", "metrics_sources": []}
        for cluster in result.get("clusters", []):
            catalog["metrics_sources"].append({
                "context": cluster.get("context"),
                "metrics_api_status": cluster.get("metrics", {}).get("api_status", "not_checked"),
                "available_metrics": [
                    {"resource_type": "node", "fields": ["usage.cpu", "usage.memory"]},
                    {"resource_type": "pod", "fields": ["containers[].usage.cpu", "containers[].usage.memory"]},
                ] if cluster.get("metrics", {}).get("api_status") == "available" else [],
                "note": "Metrics Server/metrics.k8s.io fornece valores atuais; não substitui Prometheus para histórico ou CPU throttling."
            })
        return catalog
