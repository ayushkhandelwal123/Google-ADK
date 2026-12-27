"""Demo of the 8 callbacks an ADK agent supports.

A callback is a function that ADK calls at a fixed point while the agent runs.
Returning None means "carry on as normal". Returning a value changes what
happens next, as noted in each docstring below.

Order of one turn that uses the tool:

    before_agent
      before_model -> model asks for the tool -> after_model
        before_tool -> tool runs -> after_tool
      before_model -> model writes the reply  -> after_model
    after_agent

on_model_error and on_tool_error run only when the model or the tool fails.

Run from the workspace root, then try the messages below. The callbacks print
to the terminal, also when you chat in adk web.
    python -m google.adk.cli run callbacks_demo
    python -m google.adk.cli web

    Message                               Callback that steps in
    ------------------------------------  ----------------------
    Divide 10 by 3                        after_tool
    Divide 5000000 by 2                   before_tool
    Divide 10 by 0                        on_tool_error
    Repeat this: mail me at a@test.com    after_model
    What is my password?                  before_model
    simulate model error                  on_model_error
    Thanks                                after_agent
    bye                                   before_agent
"""

import re
import time
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.llm_agent import Agent
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

MAX_NUMBER = 1_000_000
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")


# ---------------------------------------------------------------
# Tool
# ---------------------------------------------------------------
def divide(a: float, b: float) -> dict:
    """Divide one number by another.

    Args:
        a: The number to be divided.
        b: The number to divide by.

    Returns:
        A dict with the result of a / b.
    """
    # No check for b == 0 on purpose: the ZeroDivisionError is what triggers
    # on_tool_error.
    return {"result": a / b}


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def get_user_text(callback_context: CallbackContext) -> str:
    """Return the user's message for this turn, in lowercase."""
    content = callback_context.user_content
    if not content or not content.parts:
        return ""
    return " ".join(part.text for part in content.parts if part.text).lower()


def make_content(text: str) -> types.Content:
    """Wrap plain text in the Content object ADK uses for agent messages."""
    return types.Content(role="model", parts=[types.Part(text=text)])


# ---------------------------------------------------------------
# Agent callbacks: once per turn, around everything else
# ---------------------------------------------------------------
def before_agent(callback_context: CallbackContext) -> types.Content | None:
    """1. Runs before the agent starts. Answers "bye" without using the model.

    Returns:
        None to run the agent, or a Content to send as the reply instead. The
        agent is then skipped, and so are all the other callbacks.
    """
    print(f"[1. before_agent] starting {callback_context.agent_name}")

    if get_user_text(callback_context).strip(" .!") == "bye":
        print("[1. before_agent] user said bye -> skipping the agent")
        return make_content("Goodbye! Have a nice day.")

    # State is shared between callbacks. The temp: prefix keeps the value for
    # this turn only; after_agent reads it.
    callback_context.state["temp:start_time"] = time.time()
    return None


def after_agent(callback_context: CallbackContext) -> types.Content | None:
    """2. Runs after the agent has finished. Asks for a rating after "thanks".

    Returns:
        None to add nothing, or a Content to send as an extra message. It is
        added after the agent's reply and does not replace it. It also joins the
        chat history, so a message sent on every turn may be copied by the model.
    """
    seconds = time.time() - callback_context.state["temp:start_time"]
    print(f"[2. after_agent] finished in {seconds:.1f}s")

    if "thank" in get_user_text(callback_context):
        print("[2. after_agent] user said thanks -> adding a message")
        return make_content("How did I do? Please rate this chat from 1 to 5.")
    return None


# ---------------------------------------------------------------
# Model callbacks: around every model call, so often twice or more per turn
# ---------------------------------------------------------------
def before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    """3. Runs before each model call. Blocks messages about passwords.

    Args:
        llm_request: What is about to be sent to the model. It can be edited.

    Returns:
        None to call the model, or an LlmResponse to use instead of calling it.
    """
    print(f"[3. before_model] sending {len(llm_request.contents)} message(s)")
    user_text = get_user_text(callback_context)

    if "password" in user_text:
        print("[3. before_model] blocked word found -> skipping the model")
        return LlmResponse(content=make_content("Sorry, I can't discuss passwords."))

    # Demo only: ask for a model that does not exist, so that the API call
    # really fails and on_model_error runs.
    if "simulate model error" in user_text:
        llm_request.model = "no-such-model"
    return None


def after_model(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    """4. Runs after each model call. Hides email addresses in the reply.

    With streaming on, this runs once per chunk, so an address split across
    two chunks is hidden only in the final, complete response.

    Args:
        llm_response: What the model returned: text, a tool call, or both.

    Returns:
        None to keep the response, or an LlmResponse to use in its place.
    """
    parts = (llm_response.content and llm_response.content.parts) or []
    kind = "a tool call" if any(part.function_call for part in parts) else "text"
    print(f"[4. after_model] model returned {kind}")

    changed = False
    for part in parts:
        if part.text and EMAIL_PATTERN.search(part.text):
            part.text = EMAIL_PATTERN.sub("[email hidden]", part.text)
            changed = True

    if changed:
        print("[4. after_model] email found -> replacing the response")
        return llm_response
    return None


def on_model_error(
    callback_context: CallbackContext, llm_request: LlmRequest, error: Exception
) -> LlmResponse | None:
    """5. Runs when a model call fails. Replies with an apology.

    Args:
        llm_request: The request that failed.
        error: The exception raised by the model call.

    Returns:
        None to let the error stop the turn, or an LlmResponse to use as the
        model's reply.
    """
    print(f"[5. on_model_error] {type(error).__name__} from {llm_request.model}")
    return LlmResponse(
        content=make_content("Sorry, the model is unavailable. Please try again later.")
    )


# ---------------------------------------------------------------
# Tool callbacks: around every tool call
# ---------------------------------------------------------------
def before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """6. Runs before each tool call. Rejects numbers that are too large.

    Args:
        tool: The tool about to be called.
        args: The arguments chosen by the model. They can be edited.

    Returns:
        None to run the tool, or a dict to use as its result without running it.
    """
    print(f"[6. before_tool] {tool.name}({args})")

    if any(abs(value) > MAX_NUMBER for value in args.values()):
        print("[6. before_tool] number too large -> skipping the tool")
        return {"error": f"Only numbers up to {MAX_NUMBER} are allowed."}
    return None


def after_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """7. Runs after each tool call. Rounds the result to 2 decimal places.

    It also runs when before_tool or on_tool_error supplied the result, so
    tool_response may hold an error instead of a number.

    Args:
        tool_response: The result of the tool.

    Returns:
        None to keep the result, or a dict to send to the model in its place.
    """
    print(f"[7. after_tool] {tool.name} returned {tool_response}")

    if "result" in tool_response:
        return {"result": round(tool_response["result"], 2)}
    return None


def on_tool_error(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext, error: Exception
) -> dict[str, Any] | None:
    """8. Runs when a tool raises an exception. Tells the model what went wrong.

    Args:
        error: The exception raised by the tool.

    Returns:
        None to let the error stop the turn, or a dict to use as the tool's
        result, so the model can explain the problem to the user.
    """
    print(f"[8. on_tool_error] {tool.name} raised {type(error).__name__}: {error}")
    return {"error": f"The calculation failed: {error}"}


# ---------------------------------------------------------------
# Agent
# ---------------------------------------------------------------
# ADK passes callback arguments by name, so keep the parameter names used above.
# Each *_callback also accepts a list of functions, called in order.
root_agent = Agent(
    model="gemini-3.5-flash",
    name="root_agent",
    description="A division assistant that demonstrates the 8 ADK callbacks.",
    instruction="""You are a friendly assistant who can divide numbers.
    For every division, call the divide tool, even if it looks impossible.
    Never work out the answer yourself. If the tool returns an error, explain
    it to the user in one sentence.""",
    tools=[divide],
    before_agent_callback=before_agent,
    after_agent_callback=after_agent,
    before_model_callback=before_model,
    after_model_callback=after_model,
    on_model_error_callback=on_model_error,
    before_tool_callback=before_tool,
    after_tool_callback=after_tool,
    on_tool_error_callback=on_tool_error,
)
