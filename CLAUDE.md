# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the project
uv run main.py

# Add a dependency
uv add <package>

# Run a script directly in the venv
uv run python <script.py>
```

## Project Purpose

This is a **case study and diagnostic workbench** for studying multi-agent AI system failures. The artifacts here represent the "Meridian Support" system — a B2B SaaS support ticket handler — used to identify, reproduce, and fix common agentic AI problems.

## Multi-Agent Architecture

The system uses a **coordinator + specialist subagent** pattern, all driven via the Anthropic API (claude-sonnet-4-6, temperature=0):

```
Coordinator agent
├── Reads ticket, identifies customer, classifies ticket
├── Spawns one specialist via spawn_specialist(category, ticket_id)
│   ├── account specialist   → SSO/SAML, seats, permissions, 2FA
│   ├── billing specialist   → Invoices, refunds, plan changes, overages
│   └── technical specialist → API errors, webhooks, rate limits, SDK issues
└── Synthesizes specialist findings into customer-facing response via write_response
```

Each agent has its own system prompt and tool set:

| File | Role |
|---|---|
| `system-prompt-coordinator.txt` | Coordinator instructions + classification guide + few-shot examples |
| `coordinator-tools.json` | Coordinator's tool definitions (includes customer lookup, spawn_specialist, write_response) |
| `system-prompt-subagent-*.txt` | Specialist instructions (account / billing / technical) |
| `subagent-*-tools.json` | Specialist tool definitions (narrow, domain-specific) |

## Trace Files

`trace-T-4471-coordinator.json` and `trace-T-4471-subagent-account.json` are complete Anthropic API request/response traces for ticket T-4471 (Northwind Traders: SSO outage + billing overcharge). These are the primary diagnostic artifacts — they reveal actual model behavior, tool call sequences, and token usage.

The trace format matches the Anthropic Messages API structure: `model`, `system`, `messages[]` with interleaved `assistant` (tool_use) and `user` (tool_result) turns, plus `usage` stats.

## Known Problems in the Traced System (Diagnostic Focus)

These are the issues this repo is designed to study:

1. **Tool proliferation / ambiguity** — `coordinator-tools.json` has 5 overlapping customer-lookup tools (`get_customer`, `fetch_customer_details`, `fetch_customer_v2_databricks`, `lookup_customer_info`, `customer_data_retrieval`) plus opaque generic tools (`helper`, `process`, `validate`, `get_data`). The trace shows the coordinator calling two lookup tools sequentially for the same customer.

2. **Single-specialist delegation for multi-issue tickets** — T-4471 has both an SSO issue (account scope) and a billing overcharge (billing scope). The coordinator spawned only the account specialist; the billing issue was not properly resolved.

3. **Scope bleed in subagents** — The account specialist checked the audit log for a plan-change event (billing concern) and then declared the billing issue "outside what I can action directly" rather than signaling the coordinator to spawn a billing specialist.

4. **Prompt cache not utilized** — The coordinator system prompt has `cache_control: ephemeral` set, but the trace shows `cache_creation_input_tokens: 0` and `cache_read_input_tokens: 0`. The large system prompt (with examples) is being re-encoded on every call.

## Environment

API keys are in `.env` (gitignored). Load with:

```python
from dotenv import load_dotenv
load_dotenv()
```
