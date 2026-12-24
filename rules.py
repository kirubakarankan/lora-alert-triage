"""Baseline: triage by keywords. Written from the training alerts only, not from the test set."""

import re

# A high percentage means "getting full", so it is checked before the bad words.
WARNING = r"\b[789]\d ?%|\b(approaching|filling up|slow|pending|usage|utilization)\b"
CRITICAL = (r"\b(down|flapping|unavailable|unreachable|disappeared|missing|lost|loss|corrupt\w*|5xx|blocked"
            r"|cannot|not running|has no|no leader|is failing|is not|encountered)\b")

# The first match wins, so product names come before general words.
AREA = [
    ("database", (r"cassandra|postgres\w*|mongodb|couchdb|mysql|redis|clickhouse|opensearch|oracle|memcached"
                 r"|cloudnativepg|pgbouncer|patroni|database|shards?|replication")),
    ("observability", r"mimir|prometheus|thanos|cortex|alertmanager|tempo|promtail|alloy|tsdb|ingester|scrape\w*"),
    ("data-pipeline", r"rabbitmq|hadoop|flink|pulsar|kafka|yarn|consumer|topic|queue"),
    ("network", (r"cilium|envoy|istio|traefik|coredns|snmp|sip|cloudflare|nginx|caddy|wireguard|juniper|linkerd"
                r"|freeswitch|upstream|4xx|5xx|dns")),
    ("storage", r"longhorn|minio|zfs|pvc|volume|backups?|snapshot"),
    ("platform", (r"kubernetes|openstack|etcd|spinnaker|argocd|jenkins|vault|karpenter|keycloak|keda|kyverno|flux"
                 r"|nomad|certificate|secrets?|cluster|pods?")),
    ("application", r"jvm|go|golang|ruby|sidekiq|graph|gc|leak"),
    ("infrastructure", r"host|aws|pve|digitalocean|proxmox|systemd|windows|netdata|ipmi|docker|vmware|azure|disk|cpu"),
]


def predict(alert):
    text = f"{alert['name']} {alert['description']}".lower()
    critical = not re.search(WARNING, text) and re.search(CRITICAL, text)
    area = next((area for area, words in AREA if re.search(rf"\b({words})\b", text)), "infrastructure")
    return {"severity": "critical" if critical else "warning", "area": area}
