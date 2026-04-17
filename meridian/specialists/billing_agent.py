from google.adk.agents import Agent

from meridian.prompts import BILLING_SPECIALIST_PROMPT
from meridian.tools.billing_tools import (
    adjust_invoice,
    check_payment_method,
    check_plan_entitlements,
    get_billing_history,
    get_ticket,
    issue_refund,
    lookup_customer_by_email,
)


def create_billing_agent() -> Agent:
    return Agent(
        name="billing_specialist",
        model="anthropic/claude-sonnet-4-6",
        description=(
            "Handles invoices, refunds, credits, plan changes, proration, payment failures, "
            "and usage overages. Has issue_refund capability for processing monetary refunds."
        ),
        instruction=BILLING_SPECIALIST_PROMPT,
        tools=[
            get_ticket,
            lookup_customer_by_email,
            get_billing_history,
            check_plan_entitlements,
            issue_refund,
            adjust_invoice,
            check_payment_method,
        ],
        output_key="billing_findings",
    )


billing_agent = create_billing_agent()
