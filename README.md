# PharmaAgent — Agentic Clinical Trial Operations Copilot

🔗 **Live Demo**: https://pharma-agent-copilot.streamlit.app

A multi-agent AI system built on LangGraph and Snowflake Cortex for 
clinical trial intelligence and pharmacovigilance signal detection.
Part of a 3-project pharma AI portfolio.

---

## Problem Statement

Clinical operations and pharmacovigilance teams spend significant time 
manually querying trial databases and adverse event systems. PharmaAgent 
orchestrates three specialized AI agents to answer complex questions 
across structured trial data, safety signals, and regulatory documents 
— with human-in-the-loop review for safety-critical outputs.

---

## Architecture

### Agent Orchestration Flow
User Question
↓
Orchestrator (LangGraph)
↓ classifies question type
├── TRIAL → Trial Data Agent → ClinicalTrials.gov data
├── FAERS → Adverse Event Agent → FDA FAERS signals
└── BOTH  → Both agents → Synthesized answer
↓
Human Review Check
↓
Final Answer

### Pipeline Overview

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Orchestration | LangGraph 1.2 | Stateful multi-agent workflow |
| Trial Agent | LangChain Tools + Snowflake SQL | ClinicalTrials.gov queries |
| FAERS Agent | LangChain Tools + ROR scoring | Safety signal detection |
| LLM | Snowflake Cortex COMPLETE (Mistral Large 2) | Answer generation |
| Data Pipeline | dbt Core 1.11 | 6 models across 4 schemas |
| Application | Streamlit | Multi-agent chat UI |

---

## Tech Stack

- **LangGraph 1.2** — stateful multi-agent orchestration
- **LangChain** — tool definitions and agent executors
- **Snowflake Cortex** — COMPLETE (Mistral Large 2)
- **dbt Core 1.11** — transformation pipeline with tests
- **Python 3.11** — orchestration and ingestion
- **Streamlit 1.58** — chat UI with agent transparency
- **ClinicalTrials.gov API** — 914 oncology trial records
- **FDA FAERS openFDA API** — 3,206 adverse event reports

---

## Key AI Features

- **LangGraph stateful orchestration** — directed graph with conditional edges
- **Tool use** — 9 specialized tools across 2 agents
- **Conditional routing** — question classified then routed to right agent(s)
- **Agent-to-agent handoff** — orchestrator passes context between agents
- **ReAct pattern** — reason → tool selection → observe → answer
- **Human-in-the-loop** — safety signals auto-flagged for review
- **Pharmacovigilance signal detection** — Reporting Odds Ratio (ROR) scoring
- **Agent transparency** — UI shows which agents ran and which tools were used

---

## Data Sources

- **ClinicalTrials.gov API v2** — oncology, breast cancer, lung cancer, leukemia trials
- **FDA FAERS via openFDA API** — cancer-related adverse event reports
- All public data — no PHI, no patient data

---

## Evaluation Results

Sample questions tested across all agent types:

| Question | Agent Routed | Correct |
|----------|-------------|---------|
| Phase 3 recruiting trials? | Trial Agent | ✅ |
| Top safety signals? | FAERS Agent | ✅ |
| Signals needing review? | FAERS Agent + Review Flag | ✅ |
| Trial phases vs adverse events? | Both Agents + Synthesis | ✅ |

---

## Project Structure
```
pharma-agent-copilot/
├── app.py                          # Streamlit multi-agent UI
├── src/
│   ├── orchestrator.py             # LangGraph orchestrator
│   ├── snowflake_utils.py          # Snowflake connection utilities
│   ├── agents/
│   │   ├── trial_agent.py          # ClinicalTrials.gov query agent
│   │   └── faers_agent.py          # Adverse event signal agent
│   ├── ingest_trials.py            # ClinicalTrials.gov ingestion
│   └── ingest_faers.py             # FAERS ingestion
├── pharma_agent_dbt/               # dbt project
│   └── models/
│       ├── staging/                # stg_clinical_trials, stg_adverse_events
│       ├── intermediate/           # int_trial_metrics, int_signal_detection
│       └── marts/                  # trial_analytics, safety_signals
├── requirements.txt
└── README.md
```
---

## Local Setup

```bash
git clone https://github.com/nivethaj14/pharma-agent-copilot.git
cd pharma-agent-copilot
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your Snowflake credentials
streamlit run app.py
```

---

## Author

Built by a pharma AI practitioner with 12 years of life sciences experience.
Part of a 3-project GenAI/Agentic AI portfolio for senior pharma AI roles.

---

## License

MIT License
