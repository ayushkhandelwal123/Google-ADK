"""Demo of app, user and session state with restaurant_agent.

Run from the workspace root:
    python restaurant_agent/run_agent.py

1. Customer ayush, session 1: sets preferences, orders, places the order.
2. Customer ayush, session 2: a new conversation. user: state (name, diet,
   spice level, order history) carries over; the session's cart starts empty.
3. Customer priya, session 1: a different user. Only app: state (restaurant
   name, menu) is shared; none of ayush's preferences are visible.
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

# adk web does this for you; a script must do it itself.
WORKSPACE = Path(__file__).resolve().parent.parent
load_dotenv(Path(__file__).parent / ".env")
sys.path.insert(0, str(WORKSPACE))  # so "restaurant_agent" is importable

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from restaurant_agent.agent import root_agent

APP_NAME = "restaurant_agent"

# One session service for every conversation, so app: and user: state are
# shared between the sessions it creates.
session_service = InMemorySessionService()
runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)


def create_session(user_id: str) -> str:
    session = asyncio.run(
        session_service.create_session(app_name=APP_NAME, user_id=user_id)
    )
    print_state("State at creation", session.state)
    return session.id


def ask(user_id: str, session_id: str, text: str):
    print(f"User: {text}")
    message = types.Content(role="user", parts=[types.Part(text=text)])

    for event in runner.run(user_id=user_id, session_id=session_id, new_message=message):
        for call in event.get_function_calls():
            print(f"  [tool] {call.name}({dict(call.args or {})})")
        if event.is_final_response() and event.content and event.content.parts:
            print(f"Agent: {event.content.parts[0].text}\n")


def print_state(label: str, state: dict):
    """Print state grouped by scope. The menu is shortened to <menu>."""
    scopes = {"app": {}, "user": {}, "session": {}}
    for key, value in state.items():
        if key.startswith("app:"):
            scopes["app"][key] = "<menu>" if key == "app:menu" else value
        elif key.startswith("user:"):
            scopes["user"][key] = value
        else:
            scopes["session"][key] = value

    print(f"{label}:")
    for scope, values in scopes.items():
        print(f"  {scope:8} {values}")
    print()


def show_state(user_id: str, session_id: str):
    session = asyncio.run(
        session_service.get_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)
    )
    print_state("State", session.state)


print("=== ayush, session 1 ===")
ayush_1 = create_session("ayush")
ask("ayush", ayush_1, "Hi, I'm Ayush. I'm vegetarian and I like medium spice.")
ask("ayush", ayush_1, "Show me the menu.")
ask("ayush", ayush_1, "Add 2 Paneer Butter Masala and 1 Masala Dosa.")
ask("ayush", ayush_1, "Also add a Butter Chicken.")  # diet is veg -> warns first
ask("ayush", ayush_1, "Yes, I know it's non-veg. Add it anyway.")  # now added
ask("ayush", ayush_1, "That's all, I'm ready to order.")  # agent reads it back
ask("ayush", ayush_1, "Yes, place the order.")
show_state("ayush", ayush_1)

print("=== ayush, session 2 (same user, new conversation) ===")
ayush_2 = create_session("ayush")
ask("ayush", ayush_2, "Hi! What did I order last time, and what would you recommend today?")
show_state("ayush", ayush_2)

print("=== priya, session 1 (different user) ===")
priya_1 = create_session("priya")
ask("priya", priya_1, "Hi, what's on the menu?")
show_state("priya", priya_1)
