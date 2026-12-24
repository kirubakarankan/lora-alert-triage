"""The triage task: what the model is asked, and which answers count as valid."""

import json
import urllib.request
from pathlib import Path

AREAS = list(json.loads((Path(__file__).parent / "areas.json").read_text()))
SEVERITIES = ["critical", "warning"]
SYSTEM = """You triage monitoring alerts for a production system.

severity:
- critical: something is down, failing or losing data now, so somebody must act at once
- warning: a limit is getting close, or something is slow or degraded, and it can wait

area, the kind of product that raised the alert, whatever the symptom is:
- infrastructure: servers, hardware, virtual machines, containers, cloud accounts (AWS, Docker, Windows)
- database: databases, caches, search engines (PostgreSQL, Redis, OpenSearch)
- data-pipeline: message queues, stream and batch processing (RabbitMQ, Flink)
- network: proxies, load balancers, service meshes, DNS, probes, telephony (Nginx, Istio, CoreDNS)
- platform: Kubernetes, cluster tools, CI/CD, secrets, certificates (etcd, Jenkins, Vault)
- application: language runtimes, application servers, AI model servers (JVM, Ruby)
- storage: disk pools, volumes, object storage, backups (Longhorn, Minio)
- observability: metrics, logs and traces systems (Prometheus, Thanos, Mimir)

Answer with JSON only, for example {"severity": "warning", "area": "database"}"""


def messages(alert):
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{alert['name']}\n{alert['description']}"},
    ]


def parse(text):
    """Return the answer, or None unless it is exactly the JSON object we asked for."""
    try:
        answer = json.loads(text)
    except ValueError:
        return None
    if not isinstance(answer, dict) or set(answer) != {"severity", "area"}:
        return None
    return answer if answer["severity"] in SEVERITIES and answer["area"] in AREAS else None


def ask(alert, model):
    """Ask a local Ollama model."""
    body = {
        "model": model, "messages": messages(alert), "stream": False, "think": False,
        "options": {"temperature": 0, "num_predict": 60},
    }
    request = urllib.request.Request(
        "http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["message"]["content"]
