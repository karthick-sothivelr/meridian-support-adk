# Meridian Support — Google ADK Multi-Agent System

A case study rebuilding a B2B SaaS customer support agent system using [Google ADK](https://google.github.io/adk-docs/). Based on a real-world incident report from Priya (Meridian) describing three bugs in a production multi-agent ticket-handling system.

## The Problem

Meridian's support system handles ~3K tickets/day using a coordinator + specialist architecture. Three bugs were reported:

1. **Multi-category tickets only got one specialist** — a ticket with both an SSO failure and a billing overcharge only fixed the SSO; the $1,200 refund was never processed.
2. **Technical specialist ignored the metrics tool** — rate-limit complaints were answered with plan config ("your limit is 10K req/min") instead of actually pulling Databricks metrics that showed a retry storm.
3. **Prompt cache not working** — `cache_control: ephemeral` in the Anthropic API payload has no effect on Gemini; zero cache hits in every trace.

## Architecture

```
Coordinator (meridian_coordinator)
├── Own tools: get_ticket, lookup_customer_by_email, search_prior_tickets,
│              check_entitlements, check_system_status, write_response, escalate_to_human
│
├── AgentTool → account_specialist
│   └── Tools: check_sso_config, check_audit_log, get_workspace_account_summary,
│               list_workspace_users, modify_permissions, reset_2fa
│
├── AgentTool → billing_specialist
│   └── Tools: get_billing_history, check_plan_entitlements, issue_refund,
│               adjust_invoice, check_payment_method
│
└── AgentTool → technical_specialist
    └── Tools: read_error_logs, check_webhook_deliveries, test_api_key,
               inspect_integration_config, get_rate_limit_status, get_api_usage_metrics
```

**Key design choice — `AgentTool` not `sub_agents`:** `sub_agents=[]` transfers control exclusively to one agent (the root cause of Bug 1). `AgentTool` keeps the coordinator in control and allows calling multiple specialists sequentially — both `account_specialist` and `billing_specialist` for a ticket like T-4471.

## How Each Bug Is Fixed

| Bug | Root Cause | Fix |
|---|---|---|
| Multi-category tickets | `spawn_specialist` was single-dispatch | `AgentTool` wiring + coordinator prompt with `=== MULTI-CATEGORY TICKETS ===` section |
| Metrics tool not called | `fetch_customer_v2_databricks` was buried among 5 overlapping coordinator lookup tools | Renamed to `get_api_usage_metrics`, moved to technical specialist, 16 coordinator tools → 7 |
| Cache not working | `cache_control: ephemeral` is Anthropic API-specific, silently ignored by Gemini | Removed; Gemini 2.5 applies implicit caching automatically |

## Project Structure

```
meridian/                        # ADK agent package
├── __init__.py                  # exports root_agent
├── agent.py                     # coordinator definition
├── prompts.py                   # all system prompts as Python constants
├── specialists/
│   ├── account_agent.py
│   ├── billing_agent.py
│   └── technical_agent.py
└── tools/
    ├── coordinator_tools.py     # 7 tools (consolidated from original 16)
    ├── account_tools.py
    ├── billing_tools.py
    └── technical_tools.py      # includes get_api_usage_metrics

main.py                          # programmatic test runner
```

## Running

```bash
# Interactive web UI with full event trace
uv run adk web meridian

# Test Bug 1 fix — T-4471 (SSO outage + billing overcharge, Northwind Traders)
uv run main.py

# Test Bug 2 fix — T-4502 (rate limit from retry storm, StackBlitz Demo)
uv run main.py T-4502
```

### Verifying the fixes

**Bug 1 (T-4471):** The final response should contain both SSO cert fix instructions *and* a refund confirmation with ID `rfnd_8xK2mQ`. In the ADK web UI event trace, both `account_specialist` and `billing_specialist` should appear as tool calls.

**Bug 2 (T-4502):** The final response should reference the retry storm / `exponential_retry` pattern — data that only comes from `get_api_usage_metrics`. It should tell the customer to fix their retry backoff, not just check their plan limit.

## Case Study Artifacts

The original system's prompts, tool definitions, and API traces are preserved as reference:

| File | Contents |
|---|---|
| `system-prompt-coordinator.txt` | Original coordinator prompt (6KB, 5 few-shot examples) |
| `system-prompt-subagent-*.txt` | Original specialist prompts |
| `coordinator-tools.json` | Original 16-tool coordinator spec (shows the proliferation problem) |
| `subagent-*-tools.json` | Original specialist tool specs |
| `trace-T-4471-coordinator.json` | Full Anthropic API trace showing Bug 1 and Bug 3 in action |
| `trace-T-4471-subagent-account.json` | Account specialist trace showing scope bleed |
| `case study meridian email.pdf` | Priya's incident report |

## Setup

```bash
uv sync
cp .env.example .env  # add your GOOGLE_API_KEY
```

Requires `GOOGLE_API_KEY` (Google AI Studio) in `.env`. Set `GOOGLE_GENAI_USE_VERTEXAI=FALSE` for AI Studio or `TRUE` for Vertex AI.
