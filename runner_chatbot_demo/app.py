"""FastAPI backend for the chatbot. The React + Vite frontend (frontend/) calls these
endpoints; all the session and agent logic lives in chat_service.py.

Run with:  python app.py   (serves on http://127.0.0.1:8080)
"""

import uvicorn
from fastapi import FastAPI, HTTPException
from google.adk.errors.session_not_found_error import SessionNotFoundError
from pydantic import BaseModel

import chat_service

# A single fixed user: this is a personal, local chatbot with no login.
USER_ID = "local_user"

app = FastAPI(title="Runner Chatbot Demo")


class MessageIn(BaseModel):
    text: str


@app.get("/api/sessions")
async def list_sessions() -> list[dict]:
    """All chat sessions, most recently updated first, each with an id and title."""
    return await chat_service.list_sessions(USER_ID)


@app.post("/api/sessions")
async def create_session() -> dict:
    """Start a new, empty chat session."""
    return {"id": await chat_service.create_session(USER_ID)}


@app.get("/api/sessions/{session_id}/messages")
async def get_messages(session_id: str) -> list[dict]:
    """The full message history of one session."""
    try:
        return await chat_service.get_messages(USER_ID, session_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Session not found")


@app.post("/api/sessions/{session_id}/messages")
async def send_message(session_id: str, body: MessageIn) -> dict:
    """Send a user message to the agent and return its reply."""
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message is empty")
    try:
        return {"reply": await chat_service.send_message(USER_ID, session_id, text)}
    except SessionNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")


@app.delete("/api/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str) -> None:
    """Delete a session and its whole history."""
    await chat_service.delete_session(USER_ID, session_id)


if __name__ == "__main__":
    # Port 8080 avoids clashing with adk web (8000) and coding_agent's app (8001).
    uvicorn.run(app, host="127.0.0.1", port=8080)
