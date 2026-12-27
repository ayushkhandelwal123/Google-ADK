# Google ADK Agents

A collection of small agents built with Google's [Agent Development Kit (ADK)](https://google.github.io/adk-docs/). Most of them run on Groq's `openai/gpt-oss-120b` model through LiteLLM; the rest use Gemini.

## Agents

| Agent | Model | Tools | What it does |
|---|---|---|---|
| `test_bot` | Groq `gpt-oss-120b` | none | General Q&A (temperature 0.4, max 1000 output tokens) |
| `google_agent` | Gemini `gemini-3.5-flash` | `google_search` | Answers questions using Google Search |
| `tavily_search_agent` | Groq `gpt-oss-120b` | `tavily_search` | Answers questions using Tavily web search, citing sources |
| `world_clock_agent` | Groq `gpt-oss-120b` | `get_current_time` | Tells the current time and date anywhere in the world |
| `combined_agent` | Groq `gpt-oss-120b` | `tavily_search`, `get_current_time` | Web search and world clock in one agent |
| `mcp_agent` | Gemini `gemini-3.5-flash` | filesystem MCP server, `google_search` | Reads, writes, edits and organises files in `mcp_agent/files/`, and can research topics with Google Search and save the results there |
| `coding_agent` | Gemini `gemini-3.5-flash` | filesystem MCP server, local shell MCP server, GitHub MCP server (optional) | Builds and fixes small Python projects in `coding_agent/workspace/`: edits files, runs tests, runs the app, and can push code and open pull requests on GitHub |
| `structured_output_agent` | Gemini `gemini-3.5-flash` | none | Turns a customer support message into a structured ticket (category, priority, sentiment, summary, action items) using a Pydantic output schema |
| `restaurant_agent` | Gemini `gemini-3.5-flash` | `set_preferences`, `show_menu`, `add_to_order`, `remove_from_order`, `place_order` | Takes food orders for the Spice Garden restaurant, keeping the menu, each customer's preferences and the current order in app, user and session state |
| `callbacks_demo` | Gemini `gemini-3.5-flash` | `divide` | Divides numbers, and shows the 8 ADK callbacks at work |

All Groq agents share `common/retry_llm_client.py`, which retries rate-limit (HTTP 429) errors with exponential backoff and jitter, and they hide gpt-oss's reasoning text from replies.

`mcp_agent` connects to the official [filesystem MCP server](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem), which it starts with `npx`. The server can only access `mcp_agent/files/` (created automatically and not committed), and has no delete tool. The agent's instruction includes today's date, so searches for "this week's news" return current results instead of ones from the model's training period.

`coding_agent` combines three MCP servers:
- **Files:** the same filesystem server, limited to its workspace folder (`coding_agent/workspace/` by default; set `WORKSPACE_DIR` in `.env` to change it). The folder is created automatically and is not committed, so each clone starts with an empty workspace.
- **Shell:** `coding_agent/servers/shell_server.py`, a local server that runs only `python`, `pytest`, `pip` and `git` inside the workspace, with risky subcommands such as `git push` and `git reset` blocked. It can also start the app with uvicorn on http://127.0.0.1:8001 (port 8000 is used by `adk web`). Commands run with the same Python environment as the agent.
- **GitHub:** GitHub's hosted MCP server, added only when `GITHUB_PAT` is set. Reading repos, issues and pull requests runs freely; creating repos or branches, pushing files, opening pull requests and commenting on issues need your approval.

Shell commands also need your approval, except `pytest`, `git status`, `git diff` and `git log`. Starting a server always needs approval.

`structured_output_agent` shows how to get typed output from a model. It passes a Pydantic model (`SupportTicket`) as the agent's `output_schema`, so the model must reply with JSON matching it, and ADK validates the reply. `output_key="ticket"` also saves the result to session state for other agents or code to read. The `Field(description=...)` text on each field is sent to the model, so it guides the answer as much as the types do.

`restaurant_agent` shows the three scopes of session state. ADK picks the scope from the key's prefix:

| Scope | Shared by | Keys | Set by |
|---|---|---|---|
| `app:` | every user and session of the app | `app:restaurant_name`, `app:currency`, `app:menu` (4 veg and 4 non-veg Indian dishes, priced in INR) | `init_app_state`, a `before_agent_callback` that seeds the keys when they are missing |
| `user:` | all sessions of one user | `user:name`, `user:diet` (`veg` or `non-veg`), `user:spice_level` (`mild`, `medium` or `hot`), `user:order_history` | `set_preferences`; `place_order` adds each placed order to the history |
| no prefix | the current session only | `current_order` (the cart) | `add_to_order` and `remove_from_order`; `place_order` empties it |

The instruction reads these keys through placeholders such as `{app:restaurant_name}` and `{user:diet?}`, so the agent greets returning customers by name and knows their preferences and past orders. `show_menu` shows a veg customer only the veg dishes. If a veg customer orders a non-veg dish, `add_to_order` doesn't add it but returns a warning. The agent passes the warning on, and if the customer still wants the dish, calls `add_to_order` again with `confirmed_non_veg=True`. The customer's saved diet doesn't change. The agent reads the order back and waits for confirmation before calling `place_order`. The tools build new lists rather than changing stored ones in place, because ADK only records a state change when a key is assigned.

`restaurant_agent/run_agent.py` runs three conversations through one `InMemorySessionService` and prints each tool call and the state grouped by scope:
1. Customer `ayush` sets his preferences, orders, gets a warning about Butter Chicken and adds it anyway, then places the order.
2. In a new session for `ayush`, the agent remembers his name, preferences and last order, but the cart starts empty.
3. Customer `priya` sees the shared menu but none of Ayush's state.

```bash
python restaurant_agent/run_agent.py
```

To try it in `adk web` instead, pick `restaurant_agent` and watch the **State** tab. Click **New Session** to check that `user:` state carries over, and change the **User ID** field to check that only `app:` state is shared. `adk web` keeps sessions in `restaurant_agent/.adk/session.db`, so `user:` and `app:` state survive restarts. Delete that file to start fresh, or to pick up changes to `MENU`, which the callback only seeds when `app:menu` is missing.

`callbacks_demo` shows the 8 callbacks an ADK agent supports. Each one prints a line to the terminal when it runs and does one small job. Returning `None` from a callback carries on as normal; returning a value has the effect below.

| Callback | Runs | Returning a value | In this demo | Try |
|---|---|---|---|---|
| `before_agent` | before the agent starts | skips the agent | answers "bye" without the model | `bye` |
| `after_agent` | after the agent finishes | adds an extra message | asks for a rating | `Thanks` |
| `before_model` | before each model call | skips the model call | blocks messages about passwords | `What is my password?` |
| `after_model` | after each model call | replaces the response | hides email addresses | `Repeat this: mail me at a@test.com` |
| `on_model_error` | when a model call fails | replaces the error | replies with an apology | `simulate model error` |
| `before_tool` | before each tool call | skips the tool | rejects numbers over 1,000,000 | `Divide 5000000 by 2` |
| `after_tool` | after each tool call | replaces the result | rounds to 2 decimal places | `Divide 10 by 3` |
| `on_tool_error` | when a tool raises an exception | replaces the error | tells the model what went wrong | `Divide 10 by 0` |

## Demos

`session_runner_demo/` runs an agent from your own Python script instead of `adk run` or `adk web`. `run_agent.py` connects `session_agent` (a plain Gemini `gemini-3.5-flash` assistant) to a `Runner` backed by an `InMemorySessionService`, then holds two conversations. In the first, the agent remembers a name it was told earlier in the same session; in the second, a new session, it doesn't know the name, because each session keeps its own history. Sessions live in memory, so they are lost when the script ends.

```bash
python session_runner_demo/run_agent.py
```

`runner_chatbot_demo/` builds a full chat app on the same idea, with history that survives restarts:

- **`chat_service.py`** drives `chatbot_agent` (Gemini `gemini-3.5-flash`) through a `Runner` backed by a `DatabaseSessionService`, which stores every session in `runner_chatbot_demo/sessions.db` (SQLite, not committed). It has async functions to create, list, read and delete chats and to send a message. Each chat's title is the start of its first message.
- **`app.py`** is a FastAPI server on http://127.0.0.1:8080 that exposes those functions as a REST API under `/api/sessions`. It uses one fixed user (`local_user`); there is no login.
- **`frontend/`** is a React + Vite UI. Saved chats are listed in a sidebar, where you can open or delete them (deleting asks for confirmation). Replies are rendered as Markdown, including tables and LaTeX math such as `$\rightarrow$`, with KaTeX. The theme follows your system's light or dark mode.

Run the backend and the frontend in two terminals, then open http://localhost:5173 (Vite forwards `/api` calls to the backend):

```bash
python runner_chatbot_demo/app.py

cd runner_chatbot_demo/frontend
npm install        # first time only
npm run dev
```

`state_demo/` shows how session state feeds into an agent's instruction. `state_agent` (Gemini `gemini-3.5-flash`) has the instruction `The student's name is {student_name?}.`, and ADK fills in the placeholder from `session.state["student_name"]` on every turn. The trailing `?` makes the variable optional: when the key isn't in state, ADK inserts an empty string. Without the `?`, a missing key raises a "context variable not found" error. The agent also updates state from its tools. Any tool function with a `tool_context: ToolContext` parameter gets the session state as `tool_context.state`. ADK fills that parameter in itself and leaves it out of the schema sent to the model.

- **`save_course_choice(course)`** stores the student's chosen course, lowercased, in `state["selected_course"]`. Choosing a different course overwrites it.
- **`get_course_fee()`** takes no arguments from the model. It reads `selected_course` from state and looks up the fee in a hard-coded `COURSE_FEES` table (Agentic AI, Gen AI, Google ADK, Machine Learning). If no course is saved, or the name isn't in the table, it returns an error.

The script can also change state from outside the agent. `ask()` takes an optional `state_delta` dict and passes it to `runner.run(..., state_delta=...)`. ADK applies the delta to the session together with the user's message, before the agent runs, so the instruction already sees the new values on that turn. The instruction has a second optional placeholder, `Explanation level: {mode?}`, and `output_key="final_response"` saves each final reply to `state["final_response"]`.

`run_agent.py` creates a session with an `InMemorySessionService`, seeded with `state={"student_name": "Ayush"}`. It asks "What is an AI agent?" twice, first with `state_delta={"mode": "beginner"}` and then with `{"mode": "advanced"}`, so the two answers are pitched at different levels. It then reads the session back with `get_session` and prints its state: `student_name`, `mode` (now `advanced`) and `final_response` (the latest reply). The course-choice conversation that exercises the tools is still in the script, commented out.

```bash
python state_demo/run_agent.py
```

`memory_demo/` takes the restaurant agent further with long-term memory. State holds facts under keys chosen in advance; memory is a searchable archive of past conversations, so the agent can recall things that no key was designed for. `memory_agent` (Gemini `gemini-3.5-flash`) has the same menu and ordering tools as `restaurant_agent`, but splits what it remembers:

| Kept in | What | How the agent gets it |
|---|---|---|
| State | menu, name, diet, spice level, cart | instruction placeholders and tools, on every turn |
| Memory | past orders, and anything else the customer said | ADK's built-in `load_memory` tool, when the model decides to search |

`run_agent.py` runs the same conversations on either of two memory services:

| | `InMemoryMemoryService` | `SqliteMemoryService` |
|---|---|---|
| Flag | `--memory inmemory` (default) | `--memory sqlite` |
| Stored in | the Python process | `memory_demo/memory.db` (not committed) |
| Survives a restart | no | yes |
| Results per search | up to 10 | up to 50 by default |
| Search | keyword | keyword (SQLite FTS5 when available) |

```bash
python memory_demo/run_agent.py
python memory_demo/run_agent.py --memory sqlite
```

1. `rahul` asks what he ordered last time. Nothing is found, unless an earlier SQLite run saved it.
2. In a new session he mentions his daughter's birthday and a dish he found too oily, then places an order. The script searches memory for "birthday", saves the conversation with `memory_service.add_session_to_memory(session)`, and searches again to show that it is now included. ADK never saves a conversation to memory unless your code asks it to.
3. In another new session, the agent uses `load_memory` to recall the order, the birthday and the oily dish.
4. `priya` asks about her last order and gets nothing, because memory is kept per user.

Run each mode twice to see the difference: the second SQLite run answers the first question from the previous run. Delete `memory_demo/memory.db` to start fresh.

To use the agent in `adk web`, pass `memory_demo` as the folder (`adk web` lists only agents directly inside it) and point it at the same database:

```bash
adk web memory_demo --memory_service_uri sqlite:///memory_demo/memory.db
```

Pick `memory_agent` and set the **User ID** to `rahul` to search what the script saved; any other user has their own memory. Order something, click **New Session** and ask what you ordered last time. Here the agent's `after_agent_callback`, `save_to_memory`, saves the conversation after every reply. `run_agent.py` turns this callback off so that it can show the save as a separate step.

Pass `--memory_service_uri` every time you start `adk web`, and run the command from the repository root, because the database path is relative to the current folder. Without the option, `adk web` keeps memory only in its own process: the agent recalls earlier chats until you restart the server, then finds nothing. This is easy to miss, because sessions are stored on disk either way, so old chats, name and diet are still there after a restart. To add a chat from such a run to `memory.db`, restart with the option, open that session and send any message; the callback saves the whole session.

Some limits to know about:
- Both services match exact words, not meaning, so a search for "child" doesn't find "daughter". The agent's instruction tells it to search for words likely to appear in the conversation.
- Only message text is searchable, not tool results. Past orders are found because the agent repeats them in its replies.
- The script always keeps sessions in memory, so name, diet and spice level reset when it restarts, even with `--memory sqlite`. `adk web` stores sessions on disk, so they are kept there.
- In `adk web` the current conversation is saved too, so a search can also return messages from it.

## Setup

Requires Python 3.13 (the version this was built and tested with). `mcp_agent` and `coding_agent` also need [Node.js](https://nodejs.org/) so that `npx` is available; the first run downloads the filesystem server from npm. `runner_chatbot_demo`'s frontend needs Node.js too.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # PowerShell
# source .venv/Scripts/activate     # Git Bash
# source .venv/bin/activate         # macOS / Linux

pip install -r requirements.txt
```

On Windows with Smart App Control on, SQLAlchemy's compiled modules are blocked (`ImportError: DLL load failed ... An Application Control policy has blocked this file`), which breaks `runner_chatbot_demo`. Reinstall SQLAlchemy as pure Python (Git Bash syntax):

```bash
DISABLE_SQLALCHEMY_CEXT=1 python -m pip install --force-reinstall --no-deps --no-binary sqlalchemy sqlalchemy==2.1.9
```

Each agent reads its API keys from its own `.env` file. Copy the example in each agent folder you want to run and fill in your keys:

```bash
cp tavily_search_agent/.env.example tavily_search_agent/.env
```

| Key | Used by | Get one at |
|---|---|---|
| `GROQ_API_KEY` | all Groq agents | https://console.groq.com/keys |
| `TAVILY_API_KEY` | `tavily_search_agent`, `combined_agent` | https://app.tavily.com |
| `GOOGLE_API_KEY` | `google_agent`, `mcp_agent`, `coding_agent`, `structured_output_agent`, `restaurant_agent`, `callbacks_demo`, `session_runner_demo`, `runner_chatbot_demo`, `state_demo`, `memory_demo` | https://aistudio.google.com/apikey |
| `GITHUB_PAT` (optional) | `coding_agent` | https://github.com/settings/tokens |

Google Search and Gemini calls are billed to your Google AI Studio account. If they fail with `402 RESOURCE_EXHAUSTED`, the account's prepaid credits have run out.

## Running

Run these from the repository root:

```bash
adk run combined_agent   # chat with one agent in the terminal
adk web                  # browser UI with every agent in a dropdown
```

On Windows, if piping input into `adk run` crashes with `UnicodeEncodeError`, set `PYTHONIOENCODING=utf-8` first.

If Windows blocks `adk.exe` (Smart App Control reports it as "blocked by your organization's Device Guard policy"), run the same CLI through Python instead: `python -m google.adk.cli run combined_agent`, `python -m google.adk.cli web`, and so on.

## Adding an agent

```bash
adk create my_agent
```

Then switch the model to Groq the same way the other agents do:

```python
from google.adk.models.lite_llm import LiteLlm
from common.retry_llm_client import RetryingLiteLLMClient

model=LiteLlm(
    model="groq/openai/gpt-oss-120b",
    llm_client=RetryingLiteLLMClient(),
    include_reasoning=False,
)
```

Tools are plain Python functions passed in `tools=[...]`. ADK reads each function's type hints and docstring to tell the model how to call it.
