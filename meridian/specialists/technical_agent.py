from google.adk.agents import Agent

from meridian.prompts import TECHNICAL_SPECIALIST_PROMPT
from meridian.tools.technical_tools import (
    check_webhook_deliveries,
    get_api_usage_metrics,
    get_rate_limit_status,
    get_ticket,
    inspect_integration_config,
    lookup_customer_by_email,
    read_error_logs,
    test_api_key,
)


def create_technical_agent() -> Agent:
    return Agent(
        name="technical_specialist",
        model="anthropic/claude-sonnet-4-6",
        description=(
            "Handles API errors, webhook delivery issues, rate limiting, SDK problems, "
            "and integration diagnostics. Has get_api_usage_metrics to diagnose traffic "
            "patterns, retry storms, and per-endpoint anomalies."
        ),
        instruction=TECHNICAL_SPECIALIST_PROMPT,
        tools=[
            get_ticket,
            lookup_customer_by_email,
            read_error_logs,
            check_webhook_deliveries,
            test_api_key,
            inspect_integration_config,
            get_rate_limit_status,
            get_api_usage_metrics,
        ],
        output_key="technical_findings",
    )


technical_agent = create_technical_agent()
