"""Demo of long-term memory with memory_agent, on two memory services.

Run from the workspace root:
    python memory_demo/run_agent.py                   # InMemoryMemoryService
    python memory_demo/run_agent.py --memory sqlite   # SqliteMemoryService

Run each one twice. In-memory starts blank every time; SQLite remembers the
previous run, because its memories are stored in memory_demo/memory.db. Delete
that file to start fresh.

1. ayush asks about his last order. Found only if an earlier run saved it.
2. ayush chats and orders. The script then saves the conversation to memory.
3. ayush, in a new session, asks about things from conversation 2.
4. priya asks the same. Memory is kept per user, so nothing is found.
"""

import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv
from google.adk.memory import InMemoryMemoryService, SqliteMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from memory_agent.agent import root_agent

# Load the API key before the agent makes its first model call.
# adk web does this for you; a script must do it itself.
HERE = Path(__file__).resolve().parent
load_dotenv(HERE / "memory_agent" / ".env")

APP_NAME = "memory_agent"

parser = argparse.ArgumentParser(description="ADK memory demo")
parser.add_argument("--memory", choices=["inmemory", "sqlite"], default="inmemory")
args = parser.parse_args()

# ---------------------------------------------------------------
# 1. MemoryService: where past conversations are stored and searched
#    Both have the same methods, so nothing else in the script changes.
# ---------------------------------------------------------------
if args.memory == "sqlite":
    memory_service = SqliteMemoryService(db_path=HERE / "memory.db")
else:
    memory_service = InMemoryMemoryService()

# Sessions are always in memory, so whatever survives a restart of this script
# can only have come from the memory service.
session_service = InMemorySessionService()

# The agent saves every reply to memory by itself, which adk web needs. Turn that
# off here, so nothing is saved until this script calls save_to_memory().
root_agent.after_agent_callback = None

# ---------------------------------------------------------------
# 2. Runner: gives the agent's load_memory tool its memory service
# ---------------------------------------------------------------
runner = Runner(
    agent=root_agent,
    app_name=APP_NAME,
    session_service=session_service,
    memory_service=memory_service,
)


def create_session(user_id: str) -> str:
    """Start a new, empty conversation.

    Args:
        user_id: The customer the session belongs to.

    Returns:
        The ID of the new session.
    """
    session = asyncio.run(
        session_service.create_session(app_name=APP_NAME, user_id=user_id)
    )
    return session.id


def ask(user_id: str, session_id: str, text: str) -> None:
    """Send one message to the agent and print its tool calls and reply.

    Args:
        user_id: The customer sending the message.
        session_id: The conversation to send it in.
        text: The message text.
    """
    print(f"User: {text}")
    message = types.Content(role="user", parts=[types.Part(text=text)])

    for event in runner.run(user_id=user_id, session_id=session_id, new_message=message):
        for call in event.get_function_calls():
            print(f"  [tool] {call.name}({dict(call.args or {})})")
        if event.is_final_response() and event.content and event.content.parts:
            print(f"Agent: {event.content.parts[0].text}\n")


# ---------------------------------------------------------------
# 3. Save a finished conversation. ADK never does this by itself.
# ---------------------------------------------------------------
def save_to_memory(user_id: str, session_id: str) -> None:
    """Save a conversation to the memory service so it can be searched later.

    Args:
        user_id: The customer the session belongs to.
        session_id: The conversation to save.
    """
    # Read the session back: the one returned by create_session has no events.
    session = asyncio.run(
        session_service.get_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)
    )
    asyncio.run(memory_service.add_session_to_memory(session))
    print(f">>> Saved session {session_id} to memory\n")


# ---------------------------------------------------------------
# 4. Search memory directly, without the agent or the model
# ---------------------------------------------------------------
def search(user_id: str, query: str) -> None:
    """Search a customer's memories by keyword and print the matches.

    Args:
        user_id: The customer whose memories are searched.
        query: The words to search for. A memory matches if it has any of them.
    """
    response = asyncio.run(
        memory_service.search_memory(app_name=APP_NAME, user_id=user_id, query=query)
    )
    print(f"Memory search for '{query}' ({user_id}): {len(response.memories)} found")
    for memory in response.memories:
        text = " ".join(part.text for part in memory.content.parts if part.text)
        text = " ".join(text.split())
        print(f"  [{memory.timestamp}] {memory.author}: {text[:100]}")
    print()


print(f"Memory service: {type(memory_service).__name__}\n")

print("=== 1. ayush, before this run has saved anything ===")
ayush_1 = create_session("ayush")
ask("ayush", ayush_1, "Hi, it's Ayush. What did I order last time?")

print("=== 2. ayush, a conversation worth remembering ===")
ayush_2 = create_session("ayush")
ask("ayush", ayush_2, "Hi, I'm Ayush. I'm vegetarian and I like medium spice.")
ask(
    "ayush",
    ayush_2,
    "By the way, my daughter's birthday is on Friday and she loves dosa. "
    "Also, the Veg Biryani I had here once was too oily for me.",
)
ask("ayush", ayush_2, "Add 2 Paneer Butter Masala and 1 Dal Makhani. That's all.")
ask("ayush", ayush_2, "Yes, that's correct. Place the order.")

search("ayush", "birthday")  # this conversation is not in memory yet
save_to_memory("ayush", ayush_2)
search("ayush", "birthday")  # now it is

print("=== 3. ayush, a new session ===")
ayush_3 = create_session("ayush")
ask("ayush", ayush_3, "Hi again! What did I order last time?")
ask("ayush", ayush_3, "What did I tell you about my daughter? Suggest a dish for her.")
ask("ayush", ayush_3, "Was there a dish I told you I didn't enjoy?")

print("=== 4. priya, a different user ===")
priya_1 = create_session("priya")
ask("priya", priya_1, "Hi, I'm Priya. What did I order last time?")
