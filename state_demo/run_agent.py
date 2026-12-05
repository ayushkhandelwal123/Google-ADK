import asyncio
from pathlib import Path

from dotenv import load_dotenv

# adk web does this for you; a script must do it itself.
# Resolved relative to this file, so it works from any working directory.
load_dotenv(Path(__file__).parent / "state_agent" / ".env")

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from state_agent.agent import root_agent  # <- your existing agent

APP_NAME = "state_agent"
USER_ID = "Ayush"

# ---------------------------------------------------------------
# 1. SessionService: where sessions are stored
# ---------------------------------------------------------------
session_service = InMemorySessionService()

# ---------------------------------------------------------------
# 2. Runner: connects the agent to the session service
# ---------------------------------------------------------------
runner = Runner(agent=root_agent, 
                app_name=APP_NAME, 
                session_service=session_service
            )


# ---------------------------------------------------------------
# 3. Create a session (one conversation)
#    Session services are async, so we wrap the call in asyncio.run()
# ---------------------------------------------------------------
def create_session():
    session = asyncio.run(
        session_service.create_session(app_name=APP_NAME, # session id is automatically generated
                                       user_id=USER_ID,
                                       state={"student_name": "Ayush"}  # initial state
                                    )
    )
    print(f"State at creation: {session.state}")
    return session


# ---------------------------------------------------------------
# 4. Send one message to a session through the Runner
# ---------------------------------------------------------------
def ask(session_id: str, text: str, state_delta: dict | None = None):
    
    print(f"User: {text}")
    message = types.Content(role="user", 
                            parts=[types.Part(text=text)]
                        )

    for event in runner.run(user_id=USER_ID, 
                            session_id=session_id, 
                            new_message=message,
                            state_delta=state_delta
                        ):
        if event.is_final_response():
            print(f"Agent: {event.content.parts[0].text}\n")


def show_state(session_id: str):
    session = asyncio.run(session_service.get_session(app_name=APP_NAME,
                                                      user_id=USER_ID,
                                                      session_id=session_id
                                                    )
                        )
    print(f"State: {session.state}\n")


# ---------------------------------------------------------------
# Demo
# ---------------------------------------------------------------
print("=== Conversation 1 ===")
chat_1 = create_session()
# ask(chat_1.id, "Hi, what is my name?")
# ask(chat_1.id, "I want to take Agentic AI course")
# ask(chat_1.id, "What is the fee for this course?")

ask(chat_1.id, "What is an AI agent?", state_delta={"mode": "beginner"})
ask(chat_1.id, "What is an AI agent?", state_delta={"mode": "advanced"})
show_state(chat_1.id)

# ask(chat_1.id, "I want to take Gen AI course")
# ask(chat_1.id, "What is the fee for this course?")
# show_state(chat_1.id)