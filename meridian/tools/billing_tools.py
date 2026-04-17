"""
Billing specialist tools — invoices, refunds, credits, plan changes, payment methods.
Exact implementation of subagent-billing-tools.json with mock data for T-4471.
"""

# ---------------------------------------------------------------------------
# Mock data
# ---------------------------------------------------------------------------

_BILLING_HISTORIES = {
    "cust_8fK2mQ": {
        "customer_id": "cust_8fK2mQ",
        "plan_change_on": "2026-02-26",
        "plan_change_from": "scale",
        "plan_change_to": "growth",
        "invoices": [
            {
                "invoice_id": "inv_Mar2026",
                "date": "2026-03-01",
                "amount": 2000.00,
                "plan": "scale",
                "status": "paid",
                "note": "Generated before billing cycle adjusted for mid-cycle downgrade from Scale to Growth on 2026-02-26. Overcharged by $1,200.",
            },
            {
                "invoice_id": "inv_Feb2026",
                "date": "2026-02-01",
                "amount": 2000.00,
                "plan": "scale",
                "status": "paid",
            },
            {
                "invoice_id": "inv_Jan2026",
                "date": "2026-01-01",
                "amount": 2000.00,
                "plan": "scale",
                "status": "paid",
            },
        ],
        "payments": [
            {"date": "2026-03-01", "amount": 2000.00, "method": "card", "status": "succeeded"},
            {"date": "2026-02-01", "amount": 2000.00, "method": "card", "status": "succeeded"},
        ],
    },
    "cust_4hJ9pR": {
        "customer_id": "cust_4hJ9pR",
        "invoices": [
            {
                "invoice_id": "inv_4hJ9pR_Mar2026",
                "date": "2026-03-01",
                "amount": 800.00,
                "plan": "growth",
                "status": "paid",
            },
        ],
        "payments": [
            {"date": "2026-03-01", "amount": 800.00, "method": "card", "status": "succeeded"},
        ],
    },
}

_PLAN_ENTITLEMENTS = {
    "growth": {
        "name": "Growth",
        "price_per_month": 800,
        "api_calls_per_month": 1_000_000,
        "rate_limit_per_min": 10_000,
        "seats": 25,
        "webhook_retries": 5,
        "sso_enabled": True,
        "data_retention_days": 90,
        "support": "standard",
    },
    "scale": {
        "name": "Scale",
        "price_per_month": 2000,
        "api_calls_per_month": 5_000_000,
        "rate_limit_per_min": 50_000,
        "seats": 100,
        "webhook_retries": 10,
        "sso_enabled": True,
        "data_retention_days": 365,
        "support": "priority",
    },
}

_PAYMENT_METHODS = {
    "cust_8fK2mQ": {
        "customer_id": "cust_8fK2mQ",
        "card_last4": "4242",
        "card_brand": "Visa",
        "card_expiry": "2028-09",
        "status": "active",
        "last_failure": None,
    },
    "cust_4hJ9pR": {
        "customer_id": "cust_4hJ9pR",
        "card_last4": "5555",
        "card_brand": "Mastercard",
        "card_expiry": "2027-03",
        "status": "active",
        "last_failure": None,
    },
}

_REFUND_COUNTER = {"n": 0}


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


def get_billing_history(customer_id: str) -> dict:
    """Returns the last 12 months of invoices, payments, and plan changes for a customer.

    Args:
        customer_id: The customer's ID.

    Returns:
        Billing history with invoices list, payments list, and any plan change events.
    """
    history = _BILLING_HISTORIES.get(customer_id)
    if history:
        return history
    return {"error": f"billing history not found for customer: {customer_id}"}


def check_plan_entitlements(customer_id: str) -> dict:
    """Returns the features and limits of the customer's current plan tier.

    Args:
        customer_id: The customer's ID.

    Returns:
        Plan entitlements including API limits, seat counts, and feature flags.
    """
    from meridian.tools.coordinator_tools import _CUSTOMERS_BY_EMAIL
    customer = None
    for c in _CUSTOMERS_BY_EMAIL.values():
        if c["customer_id"] == customer_id:
            customer = c
            break
    if not customer:
        return {"error": f"customer not found: {customer_id}"}
    tier = customer["tier"]
    entitlements = _PLAN_ENTITLEMENTS.get(tier, {})
    return {"customer_id": customer_id, "tier": tier, "entitlements": entitlements}


def issue_refund(transaction_id: str, amount: float, reason: str) -> dict:
    """Issues a refund for a specific transaction. Calls Stripe under the hood.

    Args:
        transaction_id: The invoice or transaction ID to refund (e.g. inv_Mar2026).
        amount: The amount to refund in USD.
        reason: One of: duplicate_charge, billing_error, service_credit, goodwill.

    Returns:
        Refund confirmation with refund_id, status, and estimated processing days.
    """
    valid_reasons = {"duplicate_charge", "billing_error", "service_credit", "goodwill"}
    if reason not in valid_reasons:
        return {"error": f"invalid reason: {reason}. Must be one of: {', '.join(valid_reasons)}"}
    _REFUND_COUNTER["n"] += 1
    refund_id = f"rfnd_8xK2mQ" if transaction_id == "inv_Mar2026" else f"rfnd_{_REFUND_COUNTER['n']:04d}"
    return {
        "refund_id": refund_id,
        "transaction_id": transaction_id,
        "amount": amount,
        "reason": reason,
        "status": "processed",
        "eta_days": 5,
        "message": f"Refund of ${amount:.2f} initiated. Will appear on card within 5 business days.",
    }


def adjust_invoice(invoice_id: str, credit_amount: float, credit_description: str) -> dict:
    """Adds a credit or correction to an open invoice.

    Args:
        invoice_id: The invoice to adjust.
        credit_amount: The credit amount in USD (positive = credit to customer).
        credit_description: Human-readable description of the credit reason.

    Returns:
        Confirmation of the invoice adjustment.
    """
    return {
        "status": "adjusted",
        "invoice_id": invoice_id,
        "credit_amount": credit_amount,
        "credit_description": credit_description,
        "new_balance": f"Credit of ${credit_amount:.2f} applied.",
    }


def check_payment_method(customer_id: str) -> dict:
    """Returns the payment method on file, its status, and any recent failure details.

    Args:
        customer_id: The customer's ID.

    Returns:
        Payment method details with card info, status, and last failure if any.
    """
    method = _PAYMENT_METHODS.get(customer_id)
    if method:
        return method
    return {"error": f"payment method not found for customer: {customer_id}"}
