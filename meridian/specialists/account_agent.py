from google.adk.agents import Agent

from meridian.prompts import ACCOUNT_SPECIALIST_PROMPT
from meridian.tools.account_tools import (
    check_audit_log,
    check_sso_config,
    get_ticket,
    get_workspace_account_summary,
    list_workspace_users,
    lookup_customer_by_email,
    modify_permissions,
    reset_2fa,
)


def create_account_agent() -> Agent:
    return Agent(
        name="account_specialist",
        model="anthropic/claude-sonnet-4-6",
        description=(
            "Handles SSO/SAML configuration, user seat management, workspace permissions, "
            "roles, 2FA security settings, and audit log access."
        ),
        instruction=ACCOUNT_SPECIALIST_PROMPT,
        tools=[
            get_ticket,
            lookup_customer_by_email,
            check_sso_config,
            check_audit_log,
            get_workspace_account_summary,
            list_workspace_users,
            modify_permissions,
            reset_2fa,
        ],
        output_key="account_findings",
    )


account_agent = create_account_agent()
