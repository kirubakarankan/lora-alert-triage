"""Triage in front of the SRE agent: the tuned model labels an alert, code decides, and only a page starts the agent.

    python on_call.py auth KubePodCrashLooping "A pod restarts again and again."
"""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from triage import ask, parse

CODEBASE = Path(__file__).resolve().parent.parent
# shortcut: finds the sibling repos on disk; call the agent over an API once it runs as a service
OPS_DB = Path(os.environ.get("SAFE_TEXT_TO_SQL_DIR", CODEBASE / "safe-text-to-sql")) / "ops.db"
AGENT_DIR = Path(os.environ.get("SRE_COPILOT_AGENTS_DIR", CODEBASE / "sre-copilot-agents"))


def tier_of(service):
    """The service's tier (1 = most important), or None for a service we do not know."""
    conn = sqlite3.connect(f"{OPS_DB.resolve().as_uri()}?mode=ro", uri=True)
    try:
        row = conn.execute("SELECT tier FROM services WHERE name = ?", (service,)).fetchone()
    finally:
        conn.close()
    return row and row[0]


def decide(answer, tier):
    """Page or ticket. When something is unknown, a human looks: an extra page is cheaper than a missed one."""
    if answer is None:
        return "page"
    return "page" if answer["severity"] == "critical" and tier in (1, 2, None) else "ticket"


def handle(alert, tier, model, agent):
    """Returns the action, the triage answer (None if it was not valid) and the agent's reply (None for a ticket)."""
    answer = parse(model(alert))
    action = decide(answer, tier)
    reply = agent(f"{alert['name']} is firing. What does it mean and how do I fix it?") if action == "page" else None
    return action, answer, reply


def run_agent(question):
    """Project 4 in its own environment. It prints straight to the terminal, because it may ask for an approval."""
    subprocess.run([AGENT_DIR / ".venv/bin/python", "agent.py", question], cwd=AGENT_DIR, check=True)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    service, name, description = sys.argv[1:]
    tier = tier_of(service)

    print(f"service: {service}, tier {tier or 'unknown'}")

    def model(alert):
        text = ask(alert, "triage")
        print(f"triage:  {text}")
        return text

    def agent(question):
        print("action:  PAGE, starting the agent\n", flush=True)
        run_agent(question)

    if handle({"name": name, "description": description}, tier, model, agent)[0] == "ticket":
        print("action:  TICKET, nobody is woken up")


if __name__ == "__main__":
    main()
