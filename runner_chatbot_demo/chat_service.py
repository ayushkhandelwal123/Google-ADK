from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# adk web does this for you; here we do it ourselves.
# Paths are relative to this file, so it works from any working directory.
load_dotenv(BASE_DIR / "chatbot_agent" / ".env")

from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

from chatbot_agent.agent import root_agent

APP_NAME = "chatbot_agent"

# 1. SessionService: where sessions are stored (a SQLite file next to this script)
session_service = DatabaseSessionService(
    db_url=f"sqlite+aiosqlite:///{(BASE_DIR / 'sessions.db').as_posix()}"
)

# 2. Runner: connects the agent to the session service
runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)

# All functions are async: the web server (app.py) awaits them on its event loop.
# Calling asyncio.run() per request would start a new event loop each time, and the
# database connections opened on one loop can't be reused on another.


async def create_session(user_id: str) -> str:
    session = await session_service.create_session(app_name=APP_NAME, user_id=user_id)
    return session.id


async def send_message(user_id: str, session_id: str, text: str) -> str:
    message = types.Content(role="user", parts=[types.Part(text=text)])
    reply = ""
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=message
    ):
        if event.is_final_response():
            reply = _event_text(event)
    return reply


async def get_messages(user_id: str, session_id: str) -> list[dict]:
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    if session is None:
        raise LookupError(f"Session {session_id} not found")

    messages = []
    for event in session.events:  # a session's history is a list of events
        text = _event_text(event)
        if text:  # tool calls / tool results have no text, so we skip them
            role = "user" if event.author == "user" else "assistant"
            messages.append({"role": role, "text": text})
    return messages


async def list_sessions(user_id: str) -> list[dict]:
    response = await session_service.list_sessions(app_name=APP_NAME, user_id=user_id)
    sessions = sorted(response.sessions, key=lambda s: s.last_update_time, reverse=True)

    result = []
    for s in sessions:
        # list_sessions() doesn't include events, so we load each session's history
        messages = await get_messages(user_id, s.id)
        title = messages[0]["text"][:40] if messages else "New chat"
        result.append({"id": s.id, "title": title})
    return result


async def delete_session(user_id: str, session_id: str) -> None:
    # Removes the session and all of its events from the database.
    await session_service.delete_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )


def _event_text(event) -> str:
    if not event.content or not event.content.parts:
        return ""
    return "".join(part.text or "" for part in event.content.parts)
