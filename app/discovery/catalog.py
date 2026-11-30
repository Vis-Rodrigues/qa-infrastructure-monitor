from typing import Any


def build_inventory_document(
    discovery_id: str,
    started_at: str,
    sources: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    metrics: list[dict[str, Any]],
) -> dict[str, Any]:
    """Monta o envelope padronizado do Discovery; não inventa recursos."""
    return {
        "schema_version": "1.0",
        "discovery_id": discovery_id,
        "started_at": started_at,
        "sources": sources,
        "resources": resources,
        "metrics_catalog": metrics,
        "collection_status": "not_started" if not sources else "completed_with_results",
    }
