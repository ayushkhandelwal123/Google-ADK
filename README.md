# Google ADK Agents

Small, self-contained examples for learning Google's [Agent Development Kit (ADK)](https://google.github.io/adk-docs/), from a basic chatbot to agents with tools, state, memory and callbacks. They run on Gemini or on Groq's `openai/gpt-oss-120b`.

- [Quick start](#quick-start)
- [What's inside](#whats-inside)
- [API keys](#api-keys)
- [Agent guides](#agent-guides)
- [Demo guides](#demo-guides)
- [Add your own agent](#add-your-own-agent)
- [Troubleshooting](#troubleshooting)

## Quick start

You need Python 3.13 (the version this was built and tested with). `mcp_agent`, `coding_agent` and the `runner_chatbot_demo` frontend also need [Node.js](https://nodejs.org/).

**1. Install.** Run this, and every other command in this README, from the repository root:

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # PowerShell
# source .venv/Scripts/activate     # Git Bash
# source .venv/bin/activate         # macOS / Linux

pip install -r requirements.txt
```

**2. Add an API key.** Each agent has its own `.env` file. Copy the example, then put your key in the copy:

```bash
cp callbacks_demo/.env.example callbacks_demo/.env
```

`callbacks_demo` needs only a `GOOGLE_API_KEY`. See [API keys](#api-keys) for the other agents.

**3. Run it.**

```bash
adk run callbacks_demo   # chat in the terminal
adk web                  # or chat in the browser, picking an agent from a dropdown
```

Something not working? See [Troubleshooting](#troubleshooting), especially if Windows blocks `adk`.

## What's inside

### Agents

Run these with `adk run <name>`, or pick them in `adk web`.

| Agent | What it does | Model |
|---|---|---|
| `test_bot` | Answers general questions; the simplest agent here | Groq |
| `google_agent` | Answers questions using Google Search | Gemini |
| `tavily_search_agent` | Answers questions using Tavily web search, citing sources | Groq |
| `world_clock_agent` | Tells the time and date anywhere in the world | Groq |
| `combined_agent` | Web search and world clock in one agent | Groq |
| [`structured_output_agent`](#structured_output_agent) | Turns a customer support message into a structured ticket | Gemini |
| [`callbacks_demo`](#callbacks_demo) | Shows the 8 ADK callbacks at work | Gemini |
| [`restaurant_agent`](#restaurant_agent) | Takes food orders, using app, user and session state | Gemini |
| [`mcp_agent`](#mcp_agent) | Manages files through an MCP server, and researches topics with Google Search | Gemini |
| [`coding_agent`](#coding_agent) | Builds and fixes small Python projects through MCP servers | Gemini |

### Demos

These run an agent from your own Python code instead of the `adk` command.

| Demo | What it shows | Run |
|---|---|---|
| [`session_runner_demo`](#session_runner_demo) | Running an agent from a script, with sessions | `python session_runner_demo/run_agent.py` |
| [`state_demo`](#state_demo) | Using session state in instructions and tools | `python state_demo/run_agent.py` |
| [`memory_demo`](#memory_demo) | Remembering past conversations | `python memory_demo/run_agent.py` |
| [`runner_chatbot_demo`](#runner_chatbot_demo) | A full chat app: FastAPI, React and saved chats | [two terminals](#runner_chatbot_demo) |

All Gemini agents use `gemini-3.5-flash`, and all Groq agents use `openai/gpt-oss-120b` through LiteLLM.

## API keys

| Key | Needed by | Get one at |
|---|---|---|
| `GOOGLE_API_KEY` | every Gemini agent, and all the demos | https://aistudio.google.com/apikey |
| `GROQ_API_KEY` | every Groq agent | https://console.groq.com/keys |
| `TAVILY_API_KEY` | `tavily_search_agent`, `combined_agent` | https://app.tavily.com |
| `GITHUB_PAT` (optional) | `coding_agent`, for its GitHub tools | https://github.com/settings/tokens |

In the demos, the `.env` file belongs in the agent folder inside the demo:

- `session_runner_demo/session_agent/`
- `state_demo/state_agent/`
- `memory_demo/memory_agent/`
- `runner_chatbot_demo/chatbot_agent/`

`.env` files are not committed. Google Search and Gemini calls are billed to your Google AI Studio account.

## Agent guides

### `structured_output_agent`

Gets typed output from a model instead of free text. Send it a customer support message and it replies with a ticket: category, priority, sentiment, summary and action items.

- **`output_schema`** is a Pydantic model (`SupportTicket`). The model must reply with JSON matching it, and ADK validates the reply.
- **`output_key="ticket"`** also saves the result to session state, for other agents or code to read.
- **`Field(description=...)`** text is sent to the model, so it guides the answer as much as the types do.

### `callbacks_demo`

A callback is a function that ADK calls at a fixed point while the agent runs. This agent divides numbers and uses all 8 callbacks. Each one prints a line to the terminal (also when you chat in `adk web`) and does one small job.

Returning `None` from a callback carries on as normal. Returning a value has the effect shown here:

| Callback | Runs | Returning a value |
|---|---|---|
| `before_agent` | before the agent starts | skips the agent |
| `after_agent` | after the agent finishes | adds an extra message |
| `before_model` | before each model call | skips the model call |
| `after_model` | after each model call | replaces the response |
| `on_model_error` | when a model call fails | replaces the error |
| `before_tool` | before each tool call | skips the tool |
| `after_tool` | after each tool call | replaces the result |
| `on_tool_error` | when a tool raises an exception | replaces the error |

Send these messages to see each one step in:

| Message | Callback | What happens |
|---|---|---|
| `bye` | `before_agent` | Says goodbye without using the model |
| `Thanks` | `after_agent` | Adds a message asking for a rating |
| `What is my password?` | `before_model` | Blocks the message |
| `Repeat this: mail me at a@test.com` | `after_model` | Hides the email address |
| `simulate model error` | `on_model_error` | Replies with an apology |
| `Divide 5000000 by 2` | `before_tool` | Rejects numbers over 1,000,000 |
| `Divide 10 by 3` | `after_tool` | Rounds the result to 2 decimal places |
| `Divide 10 by 0` | `on_tool_error` | Tells the model what went wrong |

### `restaurant_agent`

Takes orders for the Spice Garden restaurant, and shows the three scopes of session state. ADK picks the scope from the start of the key:

| Key starts with | Shared by | Used here for |
|---|---|---|
| `app:` | every user and session | restaurant name, currency, menu |
| `user:` | all sessions of one user | name, diet, spice level, order history |
| no prefix | the current session only | the cart (`current_order`) |

```bash
python restaurant_agent/run_agent.py
```

The script runs three conversations, printing each tool call and the state:

1. Customer `ayush` sets his preferences and places an order.
2. In a new session, the agent still knows `ayush`'s name, preferences and last order, but the cart is empty.
3. Customer `priya` sees the same menu, but nothing about `ayush`.

**Try it in `adk web`:** open the **State** tab while you chat. Click **New Session** to see `user:` state carry over, or change the **User ID** to see that only `app:` state is shared.

<details>
<summary>How it works</summary>

- **Seeding the menu:** `init_app_state`, a `before_agent_callback`, fills in the `app:` keys when they are missing. The menu has 4 veg and 4 non-veg dishes, priced in INR.
- **Changing state:** `set_preferences` saves the `user:` keys. `add_to_order` and `remove_from_order` change the cart. `place_order` adds the order to `user:order_history` and empties the cart.
- **Reading state:** the instruction uses placeholders such as `{app:restaurant_name}` and `{user:diet?}`, so the agent can greet returning customers by name.
- **Veg customers:** `show_menu` shows them only veg dishes. If they order a non-veg dish, `add_to_order` returns a warning instead of adding it. If they still want it, the agent calls the tool again with `confirmed_non_veg=True`. Their saved diet doesn't change.
- **Placing an order:** the agent reads the order back and waits for confirmation first.
- **Updating lists:** the tools build new lists rather than changing stored ones, because ADK records a state change only when a key is assigned.
- **Starting fresh:** `adk web` keeps sessions in `restaurant_agent/.adk/session.db`, so `app:` and `user:` state survive restarts. Delete that file to reset them, or to pick up changes to `MENU`.

</details>

### `mcp_agent`

Reads, writes, edits and organises files in `mcp_agent/files/`. It can also research a topic with Google Search and save the results there.

- It uses the official [filesystem MCP server](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem), started with `npx`. The first run downloads it from npm.
- The server can access only `mcp_agent/files/`, and has no delete tool. The folder is created automatically and is not committed.
- The instruction includes today's date, so a search for "this week's news" returns current results.

### `coding_agent`

Builds and fixes small Python projects in `coding_agent/workspace/`. It can edit files, run tests, start the app, push code and open pull requests. It combines three MCP servers:

| Server | What it can do | Needs your approval |
|---|---|---|
| Files | Read and edit files in the workspace | no |
| Shell | Run `python`, `pytest`, `pip` and `git` in the workspace, and start the app at http://127.0.0.1:8001 | yes, except `pytest`, `git status`, `git diff` and `git log` |
| GitHub (optional) | Read repos, issues and pull requests; create repos and branches, push files, open pull requests, comment on issues | for everything except reading |

- **Workspace:** created automatically and not committed. Set `WORKSPACE_DIR` in `.env` to use another folder.
- **Shell:** risky commands such as `git push` and `git reset` are blocked. Commands use the same Python environment as the agent. The code is in `coding_agent/servers/shell_server.py`.
- **GitHub:** available only when `GITHUB_PAT` is set.

## Demo guides

### `session_runner_demo`

The smallest example of running an agent from your own script. `run_agent.py` connects an agent to a `Runner` and an `InMemorySessionService`, then holds two conversations:

1. The agent is told a name and remembers it later in the same session.
2. In a new session it doesn't know the name, because each session has its own history.

Sessions are kept in memory, so they are lost when the script ends.

```bash
python session_runner_demo/run_agent.py
```

### `state_demo`

Shows how session state reaches the agent's instruction. The instruction contains `{student_name?}` and `{mode?}`, and ADK fills them in from state on every turn.

```bash
python state_demo/run_agent.py
```

The script asks "What is an AI agent?" twice, first with `mode` set to `beginner` and then to `advanced`, so the two answers are pitched at different levels. It then prints the session's state.

<details>
<summary>How it works</summary>

- **Optional placeholders:** the `?` in `{student_name?}` makes it optional, so a missing key becomes an empty string. Without the `?`, a missing key raises a "context variable not found" error.
- **State from your code:** the session starts with `state={"student_name": "Ayush"}`. `runner.run(..., state_delta=...)` then changes `mode` together with each message, before the agent runs.
- **State from the reply:** `output_key="final_response"` saves each final reply to state.
- **State from tools:** a tool with a `tool_context: ToolContext` parameter can use `tool_context.state`. ADK fills in that parameter itself and hides it from the model.
  - `save_course_choice(course)` stores the student's course in `selected_course`.
  - `get_course_fee()` reads `selected_course` and looks up its fee. It returns an error if no course is saved or the name is unknown.
- **Trying the tools:** the conversation that uses them is in `run_agent.py`, commented out.

</details>

### `memory_demo`

Adds long-term memory to the restaurant agent. State holds facts under keys chosen in advance; memory is a searchable archive of past conversations, so the agent can recall things that no key was designed for.

| Kept in | What | How the agent gets it |
|---|---|---|
| State | menu, name, diet, spice level, cart | on every turn, through the instruction and tools |
| Memory | past orders, and anything else the customer said | when the model decides to search, with ADK's `load_memory` tool |

The script can use either of two memory services:

```bash
python memory_demo/run_agent.py                   # InMemoryMemoryService: forgets when the script ends
python memory_demo/run_agent.py --memory sqlite   # SqliteMemoryService: saved in memory_demo/memory.db
```

1. `rahul` asks what he ordered last time. Nothing is found on a first run.
2. In a new session he mentions his daughter's birthday and a dish he disliked, then places an order. The script saves this conversation to memory.
3. In another new session, the agent recalls the order, the birthday and the dish.
4. `priya` asks about her last order and gets nothing, because memory is kept per user.

**Run each command twice to see the difference:** the second SQLite run can answer question 1 from the run before. Delete `memory_demo/memory.db` to start fresh.

<details>
<summary>Use it in <code>adk web</code></summary>

```bash
adk web memory_demo --memory_service_uri sqlite:///memory_demo/memory.db
```

Pick `memory_agent`, order something, click **New Session** and ask what you ordered last time. Set the **User ID** to `rahul` to search what the script saved.

- **Pass `--memory_service_uri` every time.** Without it, memory is lost when the server restarts. This is easy to miss, because old chats, names and diets are stored separately and still appear.
- **To save a chat from a run without the option,** restart with it, open that chat and send any message. The whole session is then saved.
- **Run it from the repository root,** because the database path is relative to the current folder.
- **`memory_demo` is the folder to pass,** because `adk web` lists only the agents directly inside the folder it is given.

</details>

<details>
<summary>How it works, and its limits</summary>

- **Saving is up to you:** ADK never saves a conversation to memory unless your code asks it to. The script calls `memory_service.add_session_to_memory(session)`, and searches for "birthday" before and after to show the difference. In `adk web`, the agent's `after_agent_callback` saves after every reply; the script turns that off.
- **Search matches words, not meaning:** "child" doesn't find "daughter". The instruction tells the agent to search for words likely to appear in the conversation.
- **Only message text is searchable,** not tool results. Past orders are found because the agent repeats them in its replies.
- **Results per search:** up to 10 with `InMemoryMemoryService`, and up to 50 by default with `SqliteMemoryService`, which uses SQLite's FTS5 search when available.
- **State still resets in the script:** its sessions are always in memory, so name, diet and spice level are lost when it ends, even with `--memory sqlite`. `adk web` stores sessions on disk.
- **The current chat is searchable too** in `adk web`, because it is saved after every reply.

</details>

### `runner_chatbot_demo`

A chat app in the browser, with saved chats that survive restarts. Start the backend and the frontend in two terminals:

```bash
# Terminal 1: backend
python runner_chatbot_demo/app.py
```

```bash
# Terminal 2: frontend
cd runner_chatbot_demo/frontend
npm install        # first time only
npm run dev
```

Then open http://localhost:5173.

| Part | What it does |
|---|---|
| `chat_service.py` | Runs the agent, and creates, lists, reads and deletes chats. Chats are stored with `DatabaseSessionService` in `runner_chatbot_demo/sessions.db` (SQLite, not committed). |
| `app.py` | FastAPI server at http://127.0.0.1:8080, with a REST API under `/api/sessions`. There is no login; everyone is `local_user`. |
| `frontend/` | React + Vite page with a sidebar of saved chats. Shows Markdown, tables and LaTeX math, and follows your system's light or dark mode. |

Each chat is titled with the start of its first message. Vite forwards `/api` calls to the backend.

## Add your own agent

```bash
adk create my_agent
```

Edit `my_agent/agent.py`. Tools are plain Python functions passed in `tools=[...]`; ADK reads each function's type hints and docstring to tell the model how to call it.

To use Groq instead of Gemini, set the model like this:

```python
from google.adk.models.lite_llm import LiteLlm
from common.retry_llm_client import RetryingLiteLLMClient

model=LiteLlm(
    model="groq/openai/gpt-oss-120b",
    llm_client=RetryingLiteLLMClient(),
    include_reasoning=False,
)
```

`RetryingLiteLLMClient` retries when Groq's rate limit is hit (HTTP 429), waiting longer each time. `include_reasoning=False` keeps the model's reasoning out of its replies.

## Troubleshooting

| Problem | Fix |
|---|---|
| Windows blocks `adk.exe` ("blocked by your organization's Device Guard policy") | Use `python -m google.adk.cli` in place of `adk`, for example `python -m google.adk.cli web` |
| `UnicodeEncodeError` from an `adk` command on Windows | Set `PYTHONIOENCODING=utf-8` first. In PowerShell: `$env:PYTHONIOENCODING = "utf-8"` |
| `ImportError: DLL load failed` when running `runner_chatbot_demo` | Smart App Control is blocking SQLAlchemy; reinstall it as shown below |
| `402 RESOURCE_EXHAUSTED` from Gemini | Your Google AI Studio account has run out of prepaid credits |

To reinstall SQLAlchemy without the compiled modules that Smart App Control blocks (Git Bash syntax):

```bash
DISABLE_SQLALCHEMY_CEXT=1 python -m pip install --force-reinstall --no-deps --no-binary sqlalchemy sqlalchemy==2.1.9
```
