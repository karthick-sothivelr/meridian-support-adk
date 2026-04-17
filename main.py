"""
Programmatic test runner for the Meridian Support ADK agent.

Usage:
    uv run main.py                  # runs T-4471 (SSO + billing — tests Bug 1 fix)
    uv run main.py T-4502           # runs T-4502 (rate limit — tests Bug 2 fix)

Interactive web UI (recommended for exploring the event trace):
    uv run adk web meridian
"""

import asyncio
import sys
from dotenv import load_dotenv

load_dotenv()

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from meridian import root_agent


async def run_ticket(ticket_id: str) -> None:
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="meridian",
        user_id="test",
        session_id=f"session_{ticket_id}",
    )
    runner = Runner(
        agent=root_agent,
        app_name="meridian",
        session_service=session_service,
    )
    print(f"\nProcessing ticket: {ticket_id}")
    print("-" * 60)

    async for event in runner.run_async(
        user_id="test",
        session_id=session.id,
        new_message=types.Content(
            role="user",
            parts=[types.Part.from_text(text=f"New ticket: {ticket_id}")],
        ),
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                print(event.content.parts[0].text)


def main() -> None:
    ticket_id = sys.argv[1] if len(sys.argv) > 1 else "T-4471"
    asyncio.run(run_ticket(ticket_id))


if __name__ == "__main__":
    main()
