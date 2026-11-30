from app.services.discovery_service import DiscoveryService


def test_resource_counts_across_clusters():
    data = {"clusters": [{"pods": [{}, {}], "nodes": [{}]}, {"pods": [{}], "nodes": []}]}
    counts = DiscoveryService._resource_counts(data)
    assert counts["pods"] == 3
    assert counts["nodes"] == 1


def test_metric_catalog_marks_unavailable_without_claiming_metrics():
    data = {"clusters": [{"context": "qa", "metrics": {"api_status": "unavailable"}}]}
    catalog = DiscoveryService._metric_catalog(data)
    assert catalog["metrics_sources"][0]["available_metrics"] == []
    assert catalog["metrics_sources"][0]["metrics_api_status"] == "unavailable"
