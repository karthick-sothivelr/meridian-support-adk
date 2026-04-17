"""
Account specialist tools — SSO/SAML, seat management, permissions, roles, 2FA, audit logs.
Exact implementation of subagent-account-tools.json with mock data for T-4471.
"""

# ---------------------------------------------------------------------------
# Mock data
# ---------------------------------------------------------------------------

_SSO_CONFIGS = {
    "cust_8fK2mQ": {
        "provider": "okta",
        "status": "error",
        "idp_cert_expiry": "2026-03-11T08:00:00Z",
        "idp_cert_uploaded": "2025-03-11T14:22:00Z",
        "last_successful_auth": "2026-03-11T07:58:41Z",
        "error": "certificate_expired",
        "entity_id": "https://meridian.io/sso/saml/cust_8fK2mQ",
        "acs_url": "https://meridian.io/sso/saml/cust_8fK2mQ/acs",
    },
}

_AUDIT_LOGS = {
    "cust_8fK2mQ": [
        {
            "timestamp": "2026-02-26T16:42:00Z",
            "event": "plan_change",
            "actor": "finance@northwind-traders.example",
            "details": {"from": "scale", "to": "growth"},
        },
        {
            "timestamp": "2026-03-11T07:58:41Z",
            "event": "sso_login",
            "actor": "user@northwind-traders.example",
            "details": {"method": "saml", "status": "success"},
        },
        {
            "timestamp": "2026-03-11T08:01:05Z",
            "event": "sso_login",
            "actor": "user@northwind-traders.example",
            "details": {"method": "saml", "status": "failed", "error": "certificate_expired"},
        },
    ],
}

_WORKSPACE_SUMMARIES = {
    "cust_8fK2mQ": {
        "customer_id": "cust_8fK2mQ",
        "name": "Northwind Traders",
        "seats_used": 42,
        "seats_limit": 50,
        "admins": ["devops@northwind-traders.example", "it-admin@northwind-traders.example"],
        "sso_status": "error",
        "created_at": "2024-08-15T00:00:00Z",
        "plan": "growth",
    },
}

_WORKSPACE_USERS = {
    "cust_8fK2mQ": [
        {"email": "devops@northwind-traders.example", "role": "admin", "last_login": "2026-03-11T07:58:41Z"},
        {"email": "it-admin@northwind-traders.example", "role": "admin", "last_login": "2026-03-10T09:00:00Z"},
        {"email": "alice@northwind-traders.example", "role": "member", "last_login": "2026-03-11T07:59:10Z"},
        {"email": "bob@northwind-traders.example", "role": "member", "last_login": "2026-03-10T17:30:00Z"},
    ],
}


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


def get_ticket(ticket_id: str) -> dict:
    """Retrieves the full ticket record.

    Args:
        ticket_id: The ticket identifier (e.g. T-4471).

    Returns:
        Ticket record with ticket_id, submitted_by, subject, body, priority, created_at.
    """
    from meridian.tools.coordinator_tools import get_ticket as _get_ticket
    return _get_ticket(ticket_id)


def lookup_customer_by_email(email: str) -> dict:
    """Looks up a customer account by the submitter's email address.

    Args:
        email: The email address of the ticket submitter.

    Returns:
        Customer record with customer_id and name.
    """
    from meridian.tools.coordinator_tools import lookup_customer_by_email as _lookup
    result = _lookup(email)
    if "error" in result:
        return result
    return {"customer_id": result["customer_id"], "name": result["name"]}


def check_sso_config(customer_id: str) -> dict:
    """Returns the SSO/SAML configuration including IdP settings, certificate status,
    last successful auth timestamp, and current error state.

    Args:
        customer_id: The customer's ID.

    Returns:
        SSO config with provider, status, idp_cert_expiry, error state, and endpoint URLs.
    """
    config = _SSO_CONFIGS.get(customer_id)
    if config:
        return config
    return {"customer_id": customer_id, "sso_enabled": False, "status": "not_configured"}


def check_audit_log(customer_id: str, event_type: str, after: str, limit: int) -> dict:
    """Queries the workspace audit log, filterable by event type and date range.

    Args:
        customer_id: The customer's ID.
        event_type: Optional event type filter (e.g. plan_change, sso_login, permission_change).
        after: Optional ISO 8601 date string to filter events after this timestamp.
        limit: Maximum number of events to return.

    Returns:
        List of matching audit events.
    """
    events = _AUDIT_LOGS.get(customer_id, [])
    if event_type:
        events = [e for e in events if e["event"] == event_type]
    if after:
        events = [e for e in events if e["timestamp"] >= after]
    return {"customer_id": customer_id, "events": events[:limit] if limit else events}


def get_workspace_account_summary(customer_id: str) -> dict:
    """Returns workspace summary: seats used/limit, admin list, SSO status, and account age.

    Args:
        customer_id: The customer's ID.

    Returns:
        Workspace summary with seats, admins, SSO status, plan, and created date.
    """
    summary = _WORKSPACE_SUMMARIES.get(customer_id)
    if summary:
        return summary
    return {"error": f"workspace not found for customer: {customer_id}"}


def list_workspace_users(customer_id: str, role: str) -> dict:
    """Lists workspace users with their roles and last-login timestamps.

    Args:
        customer_id: The customer's ID.
        role: Optional role filter — one of: admin, member, viewer.

    Returns:
        List of users with email, role, and last_login.
    """
    users = _WORKSPACE_USERS.get(customer_id, [])
    if role:
        users = [u for u in users if u["role"] == role]
    return {"customer_id": customer_id, "users": users, "count": len(users)}


def modify_permissions(customer_id: str, user_email: str, new_role: str) -> dict:
    """Changes a user's role in the workspace. Downgrades require admin confirmation.

    Args:
        customer_id: The customer's ID.
        user_email: Email of the user whose role should be changed.
        new_role: New role to assign — one of: admin, member, viewer.

    Returns:
        Confirmation of the role change.
    """
    valid_roles = {"admin", "member", "viewer"}
    if new_role not in valid_roles:
        return {"error": f"invalid role: {new_role}. Must be one of: admin, member, viewer"}
    users = _WORKSPACE_USERS.get(customer_id, [])
    for user in users:
        if user["email"] == user_email:
            old_role = user["role"]
            user["role"] = new_role
            return {
                "status": "updated",
                "customer_id": customer_id,
                "user_email": user_email,
                "old_role": old_role,
                "new_role": new_role,
            }
    return {"error": f"user not found: {user_email}"}


def reset_2fa(customer_id: str, user_email: str) -> dict:
    """Clears a user's 2FA enrollment so they can re-enroll on next login.

    Args:
        customer_id: The customer's ID.
        user_email: Email of the user whose 2FA should be reset.

    Returns:
        Confirmation that 2FA enrollment was cleared.
    """
    return {
        "status": "reset",
        "customer_id": customer_id,
        "user_email": user_email,
        "message": "2FA enrollment cleared. User will be prompted to re-enroll on next login.",
    }
