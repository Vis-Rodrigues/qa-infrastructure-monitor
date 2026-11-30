const list = document.getElementById("execution-list");
const count = document.getElementById("execution-count");
const message = document.getElementById("action-message");

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[ch]);
}
async function refreshExecutions() {
  try {
    const response = await fetch("/api/executions");
    if (!response.ok) throw new Error("Falha ao consultar histórico");
    const items = await response.json();
    count.textContent = items.length;
    if (!items.length) {
      list.innerHTML = '<div class="empty">Nenhuma execução registrada.</div>';
      return;
    }
    list.innerHTML = items.slice(0, 8).map(item => `
      <div class="execution-item">
        <span class="tag">${escapeHtml(item.status)}</span>
        <strong>${escapeHtml(item.name)}</strong>
        <small>${escapeHtml(item.execution_id)} · ${escapeHtml(item.execution_type)} · ${escapeHtml(item.environment)}</small>
      </div>`).join("");
  } catch (error) {
    list.innerHTML = '<div class="empty">Não foi possível carregar o histórico.</div>';
  }
}
document.getElementById("refresh").addEventListener("click", refreshExecutions);
document.getElementById("create-execution").addEventListener("click", async () => {
  const payload = {
    name: document.getElementById("activity-name").value,
    execution_type: document.getElementById("activity-type").value,
    environment: document.getElementById("activity-env").value
  };
  try {
    if (payload.execution_type === "discovery") {
      message.textContent = "Executando Discovery Kubernetes. A consulta pode levar alguns instantes...";
      const response = await fetch("/api/discovery/run", {method:"POST"});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Não foi possível executar Discovery");
      message.textContent = `Discovery ${result.discovery_id}: ${result.overall_status}. Inventário salvo em ${result.path}.`;
      await refreshDiscoveries();
    } else {
      const response = await fetch("/api/executions", {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Não foi possível registrar");
      message.textContent = `Execução ${result.execution_id} registrada. O coletor ainda não está conectado.`;
    }
    await refreshExecutions();
  } catch (error) {
    message.textContent = error.message;
  }
});
refreshExecutions();

async function refreshDiscoveries() {
  try {
    const response = await fetch("/api/discovery");
    if (!response.ok) return;
    const items = await response.json();
    if (items.length) {
      const last = items[0];
      const clusterCount = document.getElementById("cluster-count");
      const resourceCount = document.getElementById("resource-count");
      if (clusterCount) clusterCount.textContent = last.clusters;
      if (resourceCount) resourceCount.textContent = Object.values(last.resources || {}).reduce((sum, value) => sum + value, 0);
      message.textContent = `Último Discovery: ${last.discovery_id} · ${last.overall_status} · ${last.clusters} contexto(s) · inventário salvo em arquivos.`;
    }
  } catch (_) {}
}
refreshDiscoveries();
