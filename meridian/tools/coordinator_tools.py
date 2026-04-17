"""
Coordinator tools — 7 clean tools (consolidated from the original 16).

Removed:
- 5 overlapping customer-lookup tools (get_customer, fetch_customer_details,
  fetch_customer_v2_databricks, lookup_customer_info, customer_data_retrieval)
  → replaced by a single lookup_customer_by_email
- 4 opaque generics (helper, process, get_data, validate)
- tool_3_v2 (dead/vestigial)
- spawn_specialist (replaced by AgentTool wiring in agent.py)

fetch_customer_v2_databricks is renamed get_api_usage_metrics and moved to
technical_tools.py where it belongs — the coordinator never needs raw metrics.
"""

# ---------------------------------------------------------------------------
# Mock data keyed by ticket/customer identifier
# ---------------------------------------------------------------------------

_TICKETS = {
    "T-4471": {
        "ticket_id": "T-4471",
        "submitted_by": "devops@northwind-traders.example",
        "subject": "SSO broken + owed a refund",
        "body": (
            "Two things:\n\n"
            "1. Since this morning nobody on our team can log in via Okta. "
            "We get 'SAML assertion validation failed' on every attempt. "
            "Password login still works but we have that disabled for everyone except me. "
            "40 people locked out.\n\n"
            "2. Separately — you charged us $2,000 on March 1st for the Scale plan "
            "but we downgraded to Growth ($800) on Feb 26th. I have the confirmation email. "
            "Can you refund the $1,200 difference?\n\n"
            "The SSO thing is urgent, people can't work."
        ),
        "priority": "high",
        "created_at": "2026-03-11T13:51:00Z",
    },
    "T-4502": {
        "ticket_id": "T-4502",
        "submitted_by": "eng@stackblitz-demo.example",
        "subject": "Getting 429s on /v2/ingest — our plan says 10K req/min",
        "body": (
            "We're getting 429 Too Many Requests on /v2/ingest since about 09:00 UTC. "
            "Our Growth plan says we're allowed 10K req/min and we don't think we're "
            "anywhere close to that. Nothing changed on our end. Can you check what's going on?"
        ),
        "priority": "medium",
        "created_at": "2026-03-12T09:15:00Z",
    },
}

_CUSTOMERS_BY_EMAIL = {
    "devops@northwind-traders.example": {
        "customer_id": "cust_8fK2mQ",
        "name": "Northwind Traders",
        "tier": "growth",
        "tier_since": "2026-02-26",
        "seats": 42,
        "seats_limit": 50,
        "sso_enabled": True,
        "sso_provider": "okta",
        "mrr": 800,
        "primary_contact": "devops@northwind-traders.example",
        "billing_contact": "finance@northwind-traders.example",
    },
    "eng@stackblitz-demo.example": {
        "customer_id": "cust_4hJ9pR",
        "name": "StackBlitz Demo",
        "tier": "growth",
        "tier_since": "2025-11-01",
        "seats": 8,
        "seats_limit": 25,
        "sso_enabled": False,
        "sso_provider": None,
        "mrr": 800,
        "primary_contact": "eng@stackblitz-demo.example",
        "billing_contact": "billing@stackblitz-demo.example",
    },
}

_PRIOR_TICKETS = {
    "cust_8fK2mQ": [
        {
            "ticket_id": "T-4201",
            "subject": "Invoice question for February",
            "status": "resolved",
            "created_at": "2026-02-10T10:00:00Z",
        },
        {
            "ticket_id": "T-4350",
            "subject": "SSO setup help — initial Okta configuration",
            "status": "resolved",
            "created_at": "2026-02-18T14:30:00Z",
        },
    ],
    "cust_4hJ9pR": [],
}

_ENTITLEMENTS = {
    "cust_8fK2mQ": {
        "tier": "growth",
        "api_calls_per_month": 1_000_000,
        "rate_limit_per_min": 10_000,
        "seats": 25,
        "webhook_retries": 5,
        "sso_enabled": True,
        "data_retention_days": 90,
    },
    "cust_4hJ9pR": {
        "tier": "growth",
        "api_calls_per_month": 1_000_000,
        "rate_limit_per_min": 10_000,
        "seats": 25,
        "webhook_retries": 5,
        "sso_enabled": False,
        "data_retention_days": 90,
    },
}

_SYSTEM_STATUS = {
    "api": {"status": "operational", "latency_p99_ms": 142},
    "dashboard": {"status": "operational"},
    "webhooks": {"status": "operational", "delivery_rate_pct": 99.8},
    "sso": {"status": "operational"},
    "all": {
        "api": {"status": "operational"},
        "dashboard": {"status": "operational"},
        "webhooks": {"status": "operational"},
        "sso": {"status": "operational"},
    },
}


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


def get_ticket(ticket_id: str) -> dict:
    """Retrieves the full ticket record including subject, body, submitter email, and priority.

    Args:
        ticket_id: The ticket identifier (e.g. T-4471).

    Returns:
        Ticket record with ticket_id, submitted_by, subject, body, priority, created_at.
    """
    ticket = _TICKETS.get(ticket_id)
    if ticket:
        return ticket
    return {"error": f"ticket not found: {ticket_id}"}


def lookup_customer_by_email(email: str) -> dict:
    """Looks up a customer account by the submitter's email address.

    Use this as the single customer lookup. Returns customer_id, name, tier,
    sso_enabled, seats, and billing contact.

    Args:
        email: The email address of the ticket submitter.

    Returns:
        Customer record with customer_id, name, tier, tier_since, seats, sso_enabled.
    """
    customer = _CUSTOMERS_BY_EMAIL.get(email)
    if customer:
        return customer
    return {"error": f"customer not found for email: {email}"}


def search_prior_tickets(customer_id: str, query: str, limit: int) -> dict:
    """Searches historical tickets for a customer. Use to find patterns or prior resolutions.

    Args:
        customer_id: The customer's ID (e.g. cust_8fK2mQ).
        query: Keywords to search for in prior ticket subjects/bodies.
        limit: Maximum number of results to return.

    Returns:
        List of matching prior tickets with ticket_id, subject, status, created_at.
    """
    tickets = _PRIOR_TICKETS.get(customer_id, [])
    q = query.lower()
    results = [t for t in tickets if q in t["subject"].lower()]
    return {"tickets": results[:limit], "total": len(results)}


def check_entitlements(customer_id: str, feature: str) -> dict:
    """Returns the features and limits included in the customer's current plan tier.

    Args:
        customer_id: The customer's ID.
        feature: Optional specific feature to check (e.g. 'rate_limit_per_min', 'seats').

    Returns:
        Entitlement record for the customer's plan tier.
    """
    entitlements = _ENTITLEMENTS.get(customer_id)
    if not entitlements:
        return {"error": f"entitlements not found for customer: {customer_id}"}
    if feature and feature in entitlements:
        return {"customer_id": customer_id, "feature": feature, "value": entitlements[feature]}
    return {"customer_id": customer_id, "entitlements": entitlements}


def check_system_status(system: str) -> dict:
    """Checks live operational status of Meridian platform systems.

    Args:
        system: One of: api, dashboard, webhooks, sso, all.

    Returns:
        Current operational status for the specified system.
    """
    status = _SYSTEM_STATUS.get(system)
    if status:
        return {"system": system, **status} if system != "all" else {"systems": status}
    return {"error": f"unknown system: {system}. Valid options: api, dashboard, webhooks, sso, all"}


def write_response(ticket_id: str, response_body: str, resolution_status: str) -> dict:
    """Sends the final customer-facing response and marks the ticket resolved/escalated.

    Call this only after ALL relevant specialists have reported back. The response_body
    goes directly to the end user — write it as a helpful human support engineer would:
    lead with the resolution, cite specifics (refund IDs, cert names, exact settings),
    and sign off as 'Meridian Support'.

    Args:
        ticket_id: The ticket to respond to.
        response_body: The complete customer-facing response text.
        resolution_status: One of: resolved, escalated, needs_info.

    Returns:
        Confirmation that the response was sent.
    """
    valid_statuses = {"resolved", "escalated", "needs_info"}
    if resolution_status not in valid_statuses:
        return {"error": f"invalid resolution_status: {resolution_status}"}
    print(f"\n{'='*60}")
    print(f"RESPONSE SENT — Ticket {ticket_id} [{resolution_status.upper()}]")
    print(f"{'='*60}")
    print(response_body)
    print(f"{'='*60}\n")
    return {"status": "sent", "ticket_id": ticket_id, "resolution_status": resolution_status}


def escalate_to_human(ticket_id: str, reason: str, summary_for_human: str) -> dict:
    """Escalates the ticket to a human agent with a summary of findings so far.

    Use when the issue requires a code change, has security implications, the customer
    has explicitly escalated, or the agent is genuinely stuck after investigation.

    Args:
        ticket_id: The ticket to escalate.
        reason: One of: needs_code_change, security, customer_escalation, agent_stuck.
        summary_for_human: Brief summary of what was found and why escalation is needed.

    Returns:
        Confirmation of escalation.
    """
    valid_reasons = {"needs_code_change", "security", "customer_escalation", "agent_stuck"}
    if reason not in valid_reasons:
        return {"error": f"invalid reason: {reason}"}
    return {
        "status": "escalated",
        "ticket_id": ticket_id,
        "reason": reason,
        "assigned_to": "human-queue",
        "summary_for_human": summary_for_human,
    }
