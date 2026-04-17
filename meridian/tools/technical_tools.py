"""
Technical specialist tools — API errors, webhooks, rate limiting, SDK issues.

Key change from original subagent-technical-tools.json:
- Added get_api_usage_metrics (was fetch_customer_v2_databricks on the coordinator —
  wrong placement). Moved here because the coordinator should never need raw metrics;
  only the technical specialist diagnoses traffic patterns.
- Renamed to clarify it's a diagnostic/metrics tool, not a customer lookup.
"""

# ---------------------------------------------------------------------------
# Mock data
# ---------------------------------------------------------------------------

_ERROR_LOGS = {
    "cust_4hJ9pR": {
        "/v2/ingest": [
            {
                "timestamp": "2026-03-12T09:02:14Z",
                "status_code": 429,
                "endpoint": "/v2/ingest",
                "request_id": "req_aX1b2c",
                "message": "Rate limit exceeded",
            },
            {
                "timestamp": "2026-03-12T09:02:17Z",
                "status_code": 429,
                "endpoint": "/v2/ingest",
                "request_id": "req_dY3e4f",
                "message": "Rate limit exceeded",
            },
        ],
    },
    "cust_8fK2mQ": {},
}

_WEBHOOK_DELIVERIES = {
    "cust_8fK2mQ": [
        {
            "event_id": "evt_001",
            "endpoint": "https://api.northwind-traders.example/hooks/meridian",
            "status": "delivered",
            "attempts": 1,
            "delivered_at": "2026-03-11T08:30:00Z",
        },
    ],
    "cust_4hJ9pR": [],
}

_API_KEYS = {
    "mrdn_live_NW": {
        "customer_id": "cust_8fK2mQ",
        "status": "active",
        "scopes": ["read", "write", "webhooks"],
        "created_at": "2026-02-10T00:00:00Z",
        "last_used": "2026-03-11T07:58:00Z",
    },
    "mrdn_live_SB": {
        "customer_id": "cust_4hJ9pR",
        "status": "active",
        "scopes": ["read", "write"],
        "created_at": "2025-11-01T00:00:00Z",
        "last_used": "2026-03-12T09:14:50Z",
    },
}

_INTEGRATION_CONFIGS = {
    "cust_4hJ9pR": {
        "sdk_version": "meridian-python/2.3.1",
        "endpoints_configured": ["/v2/ingest", "/v2/query"],
        "retry_strategy": {
            "max_retries": 10,
            "backoff_type": "fixed",
            "retry_interval_ms": 3200,
        },
        "timeout_ms": 5000,
        "note": "Fixed 3.2s retry with max_retries=10 will cause burst storms on 429s.",
    },
    "cust_8fK2mQ": {
        "sdk_version": "meridian-node/3.1.0",
        "endpoints_configured": ["/v2/export", "/v2/query"],
        "retry_strategy": {
            "max_retries": 3,
            "backoff_type": "exponential",
            "initial_delay_ms": 500,
        },
        "timeout_ms": 10000,
    },
}

_RATE_LIMIT_STATUS = {
    "cust_4hJ9pR": {
        "/v2/ingest": {
            "customer_id": "cust_4hJ9pR",
            "endpoint": "/v2/ingest",
            "plan_limit_per_min": 10_000,
            "current_usage_per_min": 11_240,
            "over_limit": True,
            "throttle_start": "2026-03-12T09:02:00Z",
        },
        None: {
            "customer_id": "cust_4hJ9pR",
            "endpoints": {
                "/v2/ingest": {"usage_per_min": 11240, "limit": 10000, "over_limit": True},
                "/v2/query": {"usage_per_min": 42, "limit": 10000, "over_limit": False},
            },
        },
    },
    "cust_8fK2mQ": {
        None: {
            "customer_id": "cust_8fK2mQ",
            "endpoints": {
                "/v2/export": {"usage_per_min": 18, "limit": 10000, "over_limit": False},
            },
        },
    },
}

_API_USAGE_METRICS = {
    "cust_4hJ9pR": {
        "/v2/ingest": {
            "customer_id": "cust_4hJ9pR",
            "endpoint": "/v2/ingest",
            "lookback_hours": 2,
            "total_requests": 847_312,
            "total_429s": 14_820,
            "peak_rpm": 14_800,
            "peak_at": "2026-03-12T09:08:00Z",
            "spike_pattern": "exponential_retry",
            "burst_clusters": [
                {"start": "2026-03-12T09:02:00Z", "end": "2026-03-12T09:14:00Z", "rpm_avg": 13_400},
            ],
            "note": (
                "Requests arriving in burst clusters consistent with a retry storm. "
                "Fixed 3.2s retry interval seen across all source IPs — strongly suggests "
                "a single misconfigured client hitting /v2/ingest with retries set to 10 "
                "and no exponential backoff. Each 429 triggers up to 10 more retries, "
                "compounding the over-limit condition."
            ),
        },
    },
    "cust_8fK2mQ": {},
}


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


def get_ticket(ticket_id: str) -> dict:
    """Retrieves the full ticket record.

    Args:
        ticket_id: The ticket identifier.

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


def read_error_logs(customer_id: str, endpoint: str, status_code: int, since_hours: int) -> dict:
    """Reads recent error logs for a customer. Defaults to last 24 hours.

    Args:
        customer_id: The customer's ID.
        endpoint: Optional endpoint path filter (e.g. /v2/ingest).
        status_code: Optional HTTP status code filter (e.g. 429, 500).
        since_hours: Number of hours to look back. Defaults to 24 if not provided.

    Returns:
        List of error log entries with timestamp, status_code, endpoint, and message.
    """
    customer_logs = _ERROR_LOGS.get(customer_id, {})
    logs = []
    if endpoint:
        logs = customer_logs.get(endpoint, [])
    else:
        for ep_logs in customer_logs.values():
            logs.extend(ep_logs)
    if status_code:
        logs = [l for l in logs if l["status_code"] == status_code]
    return {"customer_id": customer_id, "logs": logs, "count": len(logs)}


def check_webhook_deliveries(customer_id: str, status: str, since_hours: int) -> dict:
    """Returns the webhook delivery log with retry status and success/failure details.

    Args:
        customer_id: The customer's ID.
        status: Optional filter — one of: delivered, retrying, dropped, all.
        since_hours: Number of hours to look back.

    Returns:
        Webhook delivery log entries.
    """
    deliveries = _WEBHOOK_DELIVERIES.get(customer_id, [])
    if status and status != "all":
        deliveries = [d for d in deliveries if d["status"] == status]
    return {"customer_id": customer_id, "deliveries": deliveries, "count": len(deliveries)}


def test_api_key(key_prefix: str) -> dict:
    """Validates an API key and returns its scopes and last-used timestamp.

    Args:
        key_prefix: The first portion of the API key (e.g. mrdn_live_NW).

    Returns:
        Key validation result with status, scopes, and last_used timestamp.
    """
    key = _API_KEYS.get(key_prefix)
    if key:
        return {"key_prefix": key_prefix, **key}
    return {"error": f"API key not found: {key_prefix}"}


def inspect_integration_config(customer_id: str) -> dict:
    """Returns the customer's SDK version, configured endpoints, and retry settings
    (inferred from traffic headers).

    Args:
        customer_id: The customer's ID.

    Returns:
        Integration config with SDK version, endpoints, retry strategy, and timeout.
    """
    config = _INTEGRATION_CONFIGS.get(customer_id)
    if config:
        return {"customer_id": customer_id, **config}
    return {"error": f"integration config not found for customer: {customer_id}"}


def get_rate_limit_status(customer_id: str, endpoint: str) -> dict:
    """Returns current API usage vs. plan limit — a snapshot of the last minute.

    For historical patterns and spike analysis, use get_api_usage_metrics instead.

    Args:
        customer_id: The customer's ID.
        endpoint: Optional specific endpoint to check (e.g. /v2/ingest).

    Returns:
        Current rate limit usage with plan_limit_per_min, current_usage_per_min, over_limit flag.
    """
    customer_limits = _RATE_LIMIT_STATUS.get(customer_id, {})
    if endpoint and endpoint in customer_limits:
        return customer_limits[endpoint]
    if None in customer_limits:
        return customer_limits[None]
    return {"customer_id": customer_id, "message": "no rate limit data found"}


def get_api_usage_metrics(customer_id: str, endpoint: str, lookback_hours: int) -> dict:
    """Retrieves per-endpoint API usage metrics and traffic patterns from the data warehouse.

    Use this for rate-limit investigations, usage spikes, and any diagnostic question
    about request volume or traffic shape. Unlike get_rate_limit_status (a current
    snapshot), this returns historical time-series data that reveals retry storms,
    burst patterns, and per-endpoint anomalies.

    For rate-limit complaints, ALWAYS call this in addition to get_rate_limit_status
    — the cause is usually in the shape of the traffic (retry loop, burst), not just
    the raw volume.

    Args:
        customer_id: The customer's ID.
        endpoint: The API endpoint to analyze (e.g. /v2/ingest).
        lookback_hours: Number of hours of history to retrieve (use 2 for recent incidents).

    Returns:
        Usage metrics with peak_rpm, spike_pattern, burst_clusters, and diagnostic notes.
    """
    customer_metrics = _API_USAGE_METRICS.get(customer_id, {})
    if endpoint and endpoint in customer_metrics:
        data = dict(customer_metrics[endpoint])
        data["lookback_hours"] = lookback_hours
        return data
    return {
        "customer_id": customer_id,
        "endpoint": endpoint,
        "lookback_hours": lookback_hours,
        "message": "no usage metrics found for this customer/endpoint combination",
    }
