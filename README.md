# lora-alert-triage

[![tests](https://github.com/kirubakarankan/lora-alert-triage/actions/workflows/tests.yml/badge.svg)](https://github.com/kirubakarankan/lora-alert-triage/actions/workflows/tests.yml)

A small open model (Qwen3-1.7B), fine-tuned with LoRA on a free GPU to triage alerts. On 152 alerts from services it never trained on, it gets severity and area both right for **85**, against **65** before fine-tuning. On severity alone it only **ties with a page of keyword rules** (108 against 111).

## Demo

The tuned model sits in front of [sre-copilot-agents](https://github.com/kirubakarankan/sre-copilot-agents). It labels the alert, code decides, and only a page starts the agent. Output shortened:

```text
$ python on_call.py auth etcdNoLeader "The etcd cluster has no leader."
service: auth, tier 1
triage:  {"severity": "critical", "area": "platform"}
action:  PAGE, starting the agent
...
Runbooks read: etcd/etcdNoLeader.md

$ python on_call.py auth KubePodCrashLooping "Pod is restarting again and again and never becomes ready."
service: auth, tier 1
triage:  {"severity": "warning", "area": "platform"}
action:  TICKET, nobody is woken up
```

Many on-call engineers would want a page for the second one. The public rules this model learned from call it a warning, so the model does too. Fine-tuning copies the opinion in your labels.

## Why it matters

Triage is the first minute of every incident: how bad is it, and whose is it? A missed critical is an outage that nobody looks at. A false alarm wakes somebody up for nothing, and after enough of them people stop reading the pages.

Keyword rules are the usual answer, and they are hard to beat on severity. Before paying for a model, measure it against them.

## How it works

```mermaid
flowchart LR
    A[(public alert rules)] --> P[prepare.py]
    P --> T[test_set.json<br>152 alerts, 27 services]
    P --> D[training.py<br>other services only]
    D --> K[train.ipynb<br>LoRA on Kaggle]
    K --> G[triage.gguf<br>in Ollama]
    T --> E[evaluate.py]
    G --> E
    E --> S[answers/<br>re-scored in CI]
    G --> O[on_call.py]
    O -->|page| C[sre-copilot-agents]
    O -->|ticket| Q[queue]
```

The model returns only `{"severity": "critical" or "warning", "area": one of 8}`. Code decides the rest: a critical on a tier 1 or tier 2 service is a page, everything else is a ticket. An invalid answer is always a page, and an unknown service counts as important.

## Results

152 alerts, 19 per area: 54 critical and 98 warning. The tuned model ran on them once, after everything was frozen.

| | Severity | Area | Both right | Missed criticals | False alarms | Invalid | Seconds per alert |
|---|---|---|---|---|---|---|---|
| Always "warning" | 98 | 19 | 11 | 54 | 0 | 0 | 0 |
| Keyword rules | **111** | 42 | 27 | 23 | 18 | 0 | 0.00 |
| Untuned model | 92 | 106 | 65 | 18 | 42 | 0 | 0.33 |
| **Tuned model** | 108 | **113** | **85** | **11** | 30 | 4 | 0.31 |

Both models are Q8_0 files of the same size (1.83 GB) with the same prompt and settings, on an M1 Pro. Training took 12 minutes on a free Kaggle T4. Cost: 0 USD.

Which differences are real (sign test):

- **Tuned against untuned:** better on severity (p = 0.02) and on both together (p = 0.004). The gain on area alone, 113 against 106, could be chance (p = 0.31).
- **Tuned against the rules, on severity:** a tie (p = 0.78). They fail differently: the tuned model misses 11 criticals instead of 23, and raises 30 false alarms instead of 18.
- **Tuned against a free mix:** severity from the rules and area from the untuned model gets 80 right. The tuned model's 85 is not clearly better (p = 0.58).

So fine-tuning improved the model, but it did not clearly beat rules plus the untuned model. The reason to choose it is fewer missed criticals, if the team accepts more false alarms.

Where the tuned model got worse:

| Area right, of 19 | Untuned | Tuned |
|---|---|---|
| storage | 18 | 12 |
| data-pipeline | 7 | 4 |

- Velero backups became "platform", and Spark became "application". Storage had only 17 training alerts.
- Four NATS alerts got an area that does not exist, "message-queues".
- All five "flapping" alerts are critical in the source. The rules got 5 and the tuned model 0. Similar alerts were removed from training as near-copies of the test.

## Quickstart

The tests and the scores need no model and no GPU (Python 3.13):

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python evaluate.py
```

To train the model, import `train.ipynb` into Kaggle, choose GPU T4 and turn Internet on, then "Save & Run All". Put the `triage.gguf` it writes into `kaggle/`, then:

```bash
ollama create triage -f Modelfile
.venv/bin/python evaluate.py triage
```

`on_call.py` also needs [safe-text-to-sql](https://github.com/kirubakarankan/safe-text-to-sql) and sre-copilot-agents, set up in folders next to this one.

## Design decisions

- **Whole services are held out.** A service is in training, validation or test, never in two. Otherwise the model could pass by remembering product names.
- **Near-copies of test alerts are removed from training,** even where that costs points.
- **The model does not decide who is woken up.** Service tiers are facts in a database, so code applies them.
- **The base model was measured first.** Without that number, 85 of 152 would look like the work of fine-tuning alone.
- **The same compression and prompt for both models.** A first comparison with Ollama's own, smaller `qwen3:1.7b` file made the gain on area look real. It was not.
- **The best epoch was chosen on validation loss.** It was the first of four; after that the model was memorising.

## Tests and evals

Pytest covers the data split, the strict answer parser, the scoring, the notebook's structure and the paging decision. One test recomputes the numbers above from the raw answers in `answers/`, so the README cannot drift from the data without CI failing.

CI cannot run the model. After a new training run somebody has to run `evaluate.py triage` and commit the answers.

## Limitations and next steps

- **The labels are one project's opinion.** Severity comes from the public rules. An AI assistant labelled the test alerts without seeing it and agreed on 127 of 152 (84%), so part of every error here is a matter of opinion. No on-call engineer reviewed the whole test set.
- **Area comes from a table** that assigns each service to one area, written by an AI assistant for this project.
- **Equal areas are not a real alert mix.** Expect other numbers on your own alerts.
- **The rules' area score is low by design:** they know product names from the training alerts, and the test has other products. Their severity has a small advantage, because they were written from the whole training pool, including the near-copies the model never saw.
- **The base model may have seen these public alerts** before.
- **Next:** more storage and data-pipeline alerts, and limiting the output to the 8 real areas, checked on a new test set because this one has now been used.
- The agent behind the page can still be wrong. In the demo run it found the right runbook, then suggested `etcdctl` commands that are not in it.

## Where it fits in SRE Copilot

The last of six projects, and the first step when an alert fires.

1. [sre-hybrid-rag](https://github.com/kirubakarankan/sre-hybrid-rag): finds the right runbook
2. [llm-semantic-cache](https://github.com/kirubakarankan/llm-semantic-cache): answers repeated questions from a cache
3. [safe-text-to-sql](https://github.com/kirubakarankan/safe-text-to-sql): questions about services, deploys and incidents
4. [sre-copilot-agents](https://github.com/kirubakarankan/sre-copilot-agents): the agent that uses them, with human approval
5. [evals-from-traces](https://github.com/kirubakarankan/evals-from-traces): the agent's regression tests
6. **lora-alert-triage**: decides which alerts reach the agent

## Credits

- Alerts: [awesome-prometheus-alerts](https://github.com/samber/awesome-prometheus-alerts) by samber and contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: template values replaced, info alerts and alerts that name their own severity removed, areas added.
- Base model: [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B), Apache-2.0.
- Training: [PEFT](https://github.com/huggingface/peft) and [TRL](https://github.com/huggingface/trl). Conversion: [llama.cpp](https://github.com/ggml-org/llama.cpp).
