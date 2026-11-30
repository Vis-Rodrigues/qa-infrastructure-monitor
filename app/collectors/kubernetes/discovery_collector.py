from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

class KubernetesDiscoveryCollector:
    """Inventário Kubernetes somente leitura, com falhas isoladas por fonte."""

    def __init__(self, contexts: list[str] | None = None, namespaces: list[str] | None = None):
        self.requested_contexts = contexts or []
        self.requested_namespaces = namespaces or []

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _quantity(value: Any) -> str | None:
        return str(value) if value is not None else None

    @staticmethod
    def _condition_summary(conditions: list[Any] | None) -> list[dict[str, Any]]:
        return [{
            "type": c.type,
            "status": c.status,
            "reason": c.reason,
            "message": c.message,
            "last_transition_time": c.last_transition_time.isoformat() if c.last_transition_time else None,
        } for c in (conditions or [])]

    def _call(self, results: dict, source: str, fn):
        started = self._now()
        try:
            value = fn()
            results["sources"].append({
                "name": source, "status": "success", "collected_at": started,
                "items_collected": len(value) if isinstance(value, list) else 1,
            })
            return value
        except Exception as exc:  # uma fonte com falha não interrompe as demais
            http_status = getattr(exc, "status", None)
            status = "permission_denied" if http_status == 403 else "unavailable"
            results["sources"].append({
                "name": source, "status": status, "http_status": http_status,
                "reason": str(getattr(exc, "reason", None) or exc or "Kubernetes API error")[:500],
                "collected_at": started,
            })
            return []

    def _contexts(self) -> list[str]:
        from kubernetes import config
        if self.requested_contexts:
            return self.requested_contexts
        contexts, active = config.list_kube_config_contexts()
        if not contexts:
            raise RuntimeError("Nenhum contexto encontrado no kubeconfig")
        # Com configuração vazia, usa somente o contexto ativo para evitar consultar
        # acidentalmente todos os ambientes/contas disponíveis na máquina.
        if active and active.get("name"):
            return [active["name"]]
        return [contexts[0]["name"]]

    def discover(self) -> dict[str, Any]:
        started = self._now()
        try:
            contexts = self._contexts()
        except Exception as exc:
            return {
                "schema_version": "1.0", "discovery_type": "kubernetes",
                "started_at": started, "completed_at": self._now(),
                "overall_status": "failed", "clusters": [],
                "errors": [{"source": "kubeconfig", "status": "unavailable", "reason": str(exc)}],
            }

        clusters = []
        for context_name in contexts:
            clusters.append(self._discover_context(context_name))

        statuses = [c.get("overall_status") for c in clusters]
        if statuses and all(s == "success" for s in statuses):
            overall = "success"
        elif any(s in ("success", "partial") for s in statuses):
            overall = "partial"
        else:
            overall = "failed"
        return {
            "schema_version": "1.0", "discovery_type": "kubernetes",
            "started_at": started, "completed_at": self._now(),
            "overall_status": overall, "clusters": clusters,
        }

    def _discover_context(self, context_name: str) -> dict[str, Any]:
        collected_at = self._now()
        result: dict[str, Any] = {
            "context": context_name, "collected_at": collected_at,
            "overall_status": "failed", "cluster_info": {}, "sources": [],
            "namespaces": [], "nodes": [], "workloads": [], "pods": [],
            "services": [], "endpoints": [], "ingresses": [], "hpas": [],
            "pvcs": [], "jobs": [], "cronjobs": [], "events": [],
            "metrics": {"api_status": "not_checked", "nodes": [], "pods": []},
        }
        try:
            from kubernetes import client, config
            cfg = client.Configuration()
            config.load_kube_config(context=context_name, client_configuration=cfg)
            api_client = client.ApiClient(configuration=cfg)
            core = client.CoreV1Api(api_client)
            apps = client.AppsV1Api(api_client)
            autoscaling = client.AutoscalingV2Api(api_client)
            networking = client.NetworkingV1Api(api_client)
            batch = client.BatchV1Api(api_client)
            version_api = client.VersionApi(api_client)
            custom = client.CustomObjectsApi(api_client)
        except Exception as exc:
            result["sources"].append({"name": "connectivity", "status": "unavailable", "reason": str(exc)[:500]})
            result["overall_status"] = "failed"
            return result

        version = self._call(result, "cluster_version", lambda: version_api.get_code())
        if version:
            result["cluster_info"] = {
                "git_version": version.git_version, "major": version.major,
                "minor": version.minor, "platform": version.platform,
            }

        ns_items = self._call(result, "namespaces", lambda: core.list_namespace().items)
        namespaces = self.requested_namespaces or [n.metadata.name for n in ns_items]
        if self.requested_namespaces:
            # Namespace explicitamente informado é considerado alvo, mesmo se list_namespace
            # não estiver autorizado; as chamadas seguintes revelarão o acesso real.
            result["namespaces"] = [{"name": n, "source": "configuration"} for n in namespaces]
        else:
            result["namespaces"] = [{
                "name": n.metadata.name,
                "phase": n.status.phase if n.status else None,
                "labels": n.metadata.labels or {},
            } for n in ns_items]

        nodes = self._call(result, "nodes", lambda: core.list_node().items)
        result["nodes"] = [{
            "name": n.metadata.name,
            "labels": n.metadata.labels or {},
            "kubelet_version": n.status.node_info.kubelet_version if n.status and n.status.node_info else None,
            "os_image": n.status.node_info.os_image if n.status and n.status.node_info else None,
            "capacity": n.status.capacity or {} if n.status else {},
            "allocatable": n.status.allocatable or {} if n.status else {},
            "conditions": self._condition_summary(n.status.conditions if n.status else []),
        } for n in nodes]

        for ns in namespaces:
            deployments = self._call(result, f"deployments:{ns}", lambda ns=ns: apps.list_namespaced_deployment(ns).items)
            statefulsets = self._call(result, f"statefulsets:{ns}", lambda ns=ns: apps.list_namespaced_stateful_set(ns).items)
            daemonsets = self._call(result, f"daemonsets:{ns}", lambda ns=ns: apps.list_namespaced_daemon_set(ns).items)
            for kind, items in (("Deployment", deployments), ("StatefulSet", statefulsets), ("DaemonSet", daemonsets)):
                for obj in items:
                    spec = obj.spec
                    status = obj.status
                    result["workloads"].append({
                        "kind": kind, "name": obj.metadata.name, "namespace": ns,
                        "labels": obj.metadata.labels or {},
                        "desired_replicas": getattr(spec, "replicas", None),
                        "ready_replicas": getattr(status, "ready_replicas", 0) or 0,
                        "available_replicas": getattr(status, "available_replicas", 0) or 0,
                        "updated_replicas": getattr(status, "updated_replicas", 0) or 0,
                        "containers": self._containers(spec.template.spec.containers),
                    })

            pods = self._call(result, f"pods:{ns}", lambda ns=ns: core.list_namespaced_pod(ns).items)
            for pod in pods:
                result["pods"].append({
                    "name": pod.metadata.name, "namespace": ns,
                    "node_name": pod.spec.node_name,
                    "phase": pod.status.phase if pod.status else None,
                    "pod_ip": pod.status.pod_ip if pod.status else None,
                    "owner_references": [{"kind": o.kind, "name": o.name} for o in (pod.metadata.owner_references or [])],
                    "containers": self._pod_container_statuses(pod),
                    "conditions": self._condition_summary(pod.status.conditions if pod.status else []),
                })

            services = self._call(result, f"services:{ns}", lambda ns=ns: core.list_namespaced_service(ns).items)
            result["services"].extend([{
                "name": x.metadata.name, "namespace": ns, "type": x.spec.type,
                "cluster_ip": x.spec.cluster_ip,
                "ports": [{"port": q.port, "target_port": str(q.target_port), "protocol": q.protocol} for q in (x.spec.ports or [])],
                "selector": x.spec.selector or {},
            } for x in services])

            endpoints = self._call(result, f"endpoints:{ns}", lambda ns=ns: core.list_namespaced_endpoints(ns).items)
            result["endpoints"].extend([{
                "name": x.metadata.name, "namespace": ns,
                "ready_addresses": sum(len(s.addresses or []) for s in (x.subsets or [])),
                "not_ready_addresses": sum(len(s.not_ready_addresses or []) for s in (x.subsets or [])),
            } for x in endpoints])

            ingresses = self._call(result, f"ingresses:{ns}", lambda ns=ns: networking.list_namespaced_ingress(ns).items)
            result["ingresses"].extend([{
                "name": x.metadata.name, "namespace": ns,
                "class_name": x.spec.ingress_class_name,
                "hosts": sorted({r.host for r in (x.spec.rules or []) if r.host}),
                "load_balancer": [i.ip or i.hostname for i in ((x.status.load_balancer.ingress or []) if x.status and x.status.load_balancer else [])],
            } for x in ingresses])

            hpas = self._call(result, f"hpas:{ns}", lambda ns=ns: autoscaling.list_namespaced_horizontal_pod_autoscaler(ns).items)
            result["hpas"].extend([{
                "name": x.metadata.name, "namespace": ns,
                "target_kind": x.spec.scale_target_ref.kind,
                "target_name": x.spec.scale_target_ref.name,
                "min_replicas": x.spec.min_replicas,
                "max_replicas": x.spec.max_replicas,
                "current_replicas": x.status.current_replicas if x.status else None,
                "desired_replicas": x.status.desired_replicas if x.status else None,
                "metrics": [{"type": m.type, "resource": m.resource.name if m.resource else None} for m in (x.spec.metrics or [])],
                "conditions": self._condition_summary(x.status.conditions if x.status else []),
            } for x in hpas])

            pvcs = self._call(result, f"pvcs:{ns}", lambda ns=ns: core.list_namespaced_persistent_volume_claim(ns).items)
            result["pvcs"].extend([{
                "name": x.metadata.name, "namespace": ns,
                "phase": x.status.phase if x.status else None,
                "storage_class": x.spec.storage_class_name,
                "access_modes": x.spec.access_modes or [],
                "requested_storage": (x.spec.resources.requests or {}).get("storage") if x.spec.resources else None,
                "capacity": (x.status.capacity or {}).get("storage") if x.status else None,
            } for x in pvcs])

            jobs = self._call(result, f"jobs:{ns}", lambda ns=ns: batch.list_namespaced_job(ns).items)
            result["jobs"].extend([{
                "name": x.metadata.name, "namespace": ns,
                "completions": x.spec.completions, "succeeded": x.status.succeeded or 0,
                "failed": x.status.failed or 0, "active": x.status.active or 0,
            } for x in jobs])

            cronjobs = self._call(result, f"cronjobs:{ns}", lambda ns=ns: batch.list_namespaced_cron_job(ns).items)
            result["cronjobs"].extend([{
                "name": x.metadata.name, "namespace": ns, "schedule": x.spec.schedule,
                "suspend": x.spec.suspend,
                "last_schedule_time": x.status.last_schedule_time.isoformat() if x.status and x.status.last_schedule_time else None,
            } for x in cronjobs])

            events = self._call(result, f"events:{ns}", lambda ns=ns: core.list_namespaced_event(ns).items)
            result["events"].extend([{
                "name": e.metadata.name, "namespace": ns, "type": e.type,
                "reason": e.reason, "message": e.message,
                "count": e.count, "event_time": (e.event_time or e.last_timestamp or e.first_timestamp).isoformat() if (e.event_time or e.last_timestamp or e.first_timestamp) else None,
                "involved_object": {"kind": e.involved_object.kind, "name": e.involved_object.name},
            } for e in events])

        # Métricas atuais são uma fonte opcional e independente do inventário de recursos.
        metric_nodes = self._call(result, "metrics_api:nodes", lambda: custom.list_cluster_custom_object("metrics.k8s.io", "v1beta1", "nodes").get("items", []))
        node_metric_source = next((s for s in reversed(result["sources"]) if s["name"] == "metrics_api:nodes"), None)
        if node_metric_source and node_metric_source["status"] == "success":
            result["metrics"]["api_status"] = "available"
            result["metrics"]["nodes"] = [{
                "name": m["metadata"]["name"], "timestamp": m.get("timestamp"),
                "window": m.get("window"), "usage": m.get("usage", {}),
            } for m in metric_nodes]
            metric_pods = self._call(result, "metrics_api:pods", lambda: custom.list_cluster_custom_object("metrics.k8s.io", "v1beta1", "pods").get("items", []))
            result["metrics"]["pods"] = [{
                "name": m["metadata"]["name"], "namespace": m["metadata"]["namespace"],
                "timestamp": m.get("timestamp"), "window": m.get("window"),
                "containers": m.get("containers", []),
            } for m in metric_pods]
        else:
            metrics_status = [s for s in result["sources"] if s["name"] == "metrics_api:nodes"]
            result["metrics"]["api_status"] = metrics_status[-1]["status"] if metrics_status else "unavailable"

        source_statuses = [s["status"] for s in result["sources"]]
        if source_statuses and all(s == "success" for s in source_statuses):
            result["overall_status"] = "success"
        elif any(s == "success" for s in source_statuses):
            result["overall_status"] = "partial"
        else:
            result["overall_status"] = "failed"
        return result

    def _containers(self, containers: list[Any]) -> list[dict[str, Any]]:
        return [{
            "name": c.name, "image": c.image,
            "resources": {
                "requests": c.resources.requests or {} if c.resources else {},
                "limits": c.resources.limits or {} if c.resources else {},
            },
            "ports": [{"container_port": p.container_port, "protocol": p.protocol} for p in (c.ports or [])],
        } for c in (containers or [])]

    def _pod_container_statuses(self, pod: Any) -> list[dict[str, Any]]:
        statuses = {s.name: s for s in (pod.status.container_statuses or [])} if pod.status else {}
        output = []
        for c in (pod.spec.containers or []):
            status = statuses.get(c.name)
            state = None
            if status and status.state:
                if status.state.waiting:
                    state = {"type": "waiting", "reason": status.state.waiting.reason, "message": status.state.waiting.message}
                elif status.state.terminated:
                    state = {"type": "terminated", "reason": status.state.terminated.reason, "exit_code": status.state.terminated.exit_code}
                elif status.state.running:
                    state = {"type": "running", "started_at": status.state.running.started_at.isoformat() if status.state.running.started_at else None}
            output.append({
                "name": c.name, "image": c.image,
                "ready": status.ready if status else None,
                "restart_count": status.restart_count if status else None,
                "state": state,
                "last_termination_reason": status.last_state.terminated.reason if status and status.last_state and status.last_state.terminated else None,
            })
        return output
