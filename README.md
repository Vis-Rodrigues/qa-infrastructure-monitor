# QA Infrastructure Monitor

Fundação inicial de uma aplicação local para inventário, validação de receitas e monitoramento de infraestrutura.

## Decisões desta versão

- Histórico em arquivos JSON/YAML; sem banco de dados.
- Execução local iniciada pela interface.
- Infraestrutura externa em modo somente leitura.
- Publicação GitHub desabilitada por padrão.
- Sem agendamento automático.
- Discovery Kubernetes funcional usando o kubeconfig local e somente leitura.
- Inventário em JSON/YAML, catálogo inicial de métricas e resumo por execução.
- Nenhum coletor AWS ou monitoramento contínuo está implementado nesta entrega.

## Requisitos

- Windows 10/11
- Python 3.12 ou superior
- Acesso à internet para instalar as dependências Python

## Instalação

1. Extraia o ZIP em uma pasta local.
2. Execute `instalar.bat`.
3. Aguarde a instalação das dependências.

## Inicialização

1. Execute `iniciar.bat`.
2. A aplicação abrirá em `http://127.0.0.1:8000`.
3. Para encerrar, feche a janela do terminal.

## O que já funciona

- Interface web responsiva.
- API de saúde e consulta de configurações públicas.
- Registro, listagem e consulta de execuções.
- Persistência atômica dos arquivos JSON.
- Discovery Kubernetes por contexto configurado ou contexto ativo.
- Inventário de namespaces, nodes, Deployments, StatefulSets, DaemonSets, Pods, Services, Endpoints, Ingresses, HPA, PVCs, Jobs, CronJobs e Events.
- Consulta opcional de métricas atuais via `metrics.k8s.io`.
- Geração de `inventory.json`, `inventory.yaml`, `metrics-catalog.yaml` e `summary.json`.
- Falhas isoladas por contexto e tipo de recurso.
- Contratos-base para coletores e analisadores.

## O que ainda não está implementado

- Coleta AWS/CloudWatch.
- Monitoramento contínuo e integração k6.
- Descoberta automática de métricas.
- Validação de receitas contra ambientes reais.
- Skills de IA e servidor MCP.
- Geração de relatórios finais e publicação GitHub.

A interface informa explicitamente quando uma atividade ainda não possui coletor implementado. O Discovery Kubernetes desta entrega realiza consultas reais quando há kubeconfig e permissões disponíveis.

## Estrutura

```text
app/
  analyzers/       contratos de análise
  collectors/      contratos e adaptadores de coleta
  core/            configuração e armazenamento
  discovery/       contratos de inventário
  mcp/             futura integração MCP
  models/          modelos de entrada e saída
  recipe/          futura validação de receitas
  reporting/       futura geração de relatórios
  services/        regras de aplicação
  ui/              interface web
config/
  config.yaml
data/
  executions/
  discovery/
  reports/
skills/             reservado para Skills de IA
tests/
```

## Dados e segurança

- Não adicione credenciais ao `config.yaml`.
- Use perfis AWS locais e contexto Kubernetes já configurados.
- Não publique logs brutos ou evidências sem aplicar mascaramento.
- A aplicação deve manter as integrações de infraestrutura somente leitura.

## Discovery Kubernetes

1. Garanta que `kubectl` está configurado e que o contexto desejado funciona (`kubectl config current-context`).
2. Em `config/config.yaml`, informe `discovery.kubernetes.contexts` para consultar contextos específicos.
3. Se `contexts` ficar vazio, somente o contexto ativo será consultado.
4. Se `namespaces` ficar vazio, o módulo tentará listar todos os namespaces. Se essa permissão não existir, a falha ficará explícita no inventário.
5. Execute Discovery pela interface, selecionando `Discovery & Inventory`.

Os arquivos são gravados em `data/discovery/<discovery_id>/`. O inventário não inclui Secrets, valores de variáveis de ambiente ou conteúdo de ConfigMaps. A API de métricas `metrics.k8s.io` é opcional e fornece valores atuais, não histórico nem CPU throttling.

### Permissões Kubernetes esperadas

O usuário/role precisa de `get` e `list` para os recursos abaixo. As permissões de métricas são opcionais. Não é necessário conceder `create`, `update`, `patch`, `delete` ou `watch`.

- Core: `namespaces`, `nodes`, `pods`, `services`, `endpoints`, `persistentvolumeclaims`, `events`.
- Apps: `deployments`, `statefulsets`, `daemonsets`.
- Autoscaling: `horizontalpodautoscalers`.
- Networking: `ingresses`.
- Batch: `jobs`, `cronjobs`.
- Métricas opcionais: `metrics.k8s.io/nodes` e `metrics.k8s.io/pods`.

Se a permissão para listar namespaces não existir, configure explicitamente `namespaces` no `config.yaml`. Cada fonte sem acesso será marcada como `permission_denied` ou `unavailable` no inventário.

### Exemplo de configuração de contextos

```yaml
discovery:
  kubernetes:
    enabled: true
    contexts:
      - meu-contexto-qa
      - meu-contexto-hml
    namespaces: []
```
