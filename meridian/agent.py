"""
Meridian coordinator agent.

Architecture fix — AgentTool vs sub_agents:
  sub_agents=[] transfers control exclusively to ONE agent (the original Bug 1 root cause).
  AgentTool() keeps the coordinator in control and allows calling multiple specialists
  sequentially — account_specialist AND billing_specialist for a multi-category ticket
  like T-4471 (SSO + billing overcharge).

Tool consolidation fix — 16 → 7 coordinator tools:
  Removed 5 overlapping customer-lookup tools, 4 opaque generics, tool_3_v2, and
  spawn_specialist (replaced by the AgentTool wiring below). The model now has one
  unambiguous lookup tool and can reach the right specialist directly.
"""

from google.adk.agents import Agent
from google.adk.tools import AgentTool

from meridian.prompts import COORDINATOR_PROMPT
from meridian.specialists.account_agent import account_agent
from meridian.specialists.billing_agent import billing_agent
from meridian.specialists.technical_agent import technical_agent
from meridian.tools.coordinator_tools import (
    check_entitlements,
    check_system_status,
    escalate_to_human,
    get_ticket,
    lookup_customer_by_email,
    search_prior_tickets,
    write_response,
)

root_agent = Agent(
    name="meridian_coordinator",
    model="anthropic/claude-sonnet-4-6",
    instruction=COORDINATOR_PROMPT,
    tools=[
        # Coordinator's own tools (7 — down from original 16)
        get_ticket,
        lookup_customer_by_email,
        search_prior_tickets,
        check_entitlements,
        check_system_status,
        write_response,
        escalate_to_human,
        # Specialists as tools — coordinator stays in control, can call multiple
        AgentTool(account_agent),   # SSO, seats, permissions, 2FA
        AgentTool(billing_agent),   # invoices, refunds, plan changes
        AgentTool(technical_agent), # API errors, webhooks, rate limits, metrics
    ],
)
