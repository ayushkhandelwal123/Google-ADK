import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import * as api from "./api.js";

const APP_TITLE = "ADK Chatbot";

// GFM adds tables, strikethrough and task lists. remark-math + rehype-katex render
// LaTeX the model often uses, e.g. $\rightarrow$ (→) or $$E = mc^2$$.
const remarkPlugins = [remarkGfm, remarkMath];
const rehypePlugins = [[rehypeKatex, { throwOnError: false, strict: false }]];

// A single $ also starts inline math, so "costs $5 or $10" would render
// "5 or " as a formula. Treat a $ directly before a digit as a currency sign by
// escaping it, except inside code blocks and inline code.
function escapeCurrency(markdown) {
  return markdown
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g)
    .map((part, i) => (i % 2 ? part : part.replace(/\$(?=\d)/g, "\\$")))
    .join("");
}

// Links in replies open in a new tab so the chat isn't navigated away.
const markdownComponents = {
  a: ({ node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" />,
};

// Starter prompts shown on an empty chat; clicking one sends it.
const SUGGESTIONS = [
  "Explain the difference between Gen AI and agentic AI",
  "Write a Python function that checks if a string is a palindrome",
  "Give me 5 tips for writing better prompts",
  "Summarize how large language models work in simple terms",
];

// ---- Icons (inline SVG, inherit the text colour) ----
const Icon = ({ d, size = 18 }) => (
  <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true">
    <path
      d={d}
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);
const ICONS = {
  plus: "M12 5v14M5 12h14",
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z",
  trash:
    "M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3",
  send: "M5 12h14M13 6l6 6-6 6",
  close: "M6 6l12 12M18 6L6 18",
};

// The app's logo mark: a four-point sparkle on a gradient tile.
function Logo({ size = 32 }) {
  return (
    <span className="logo" style={{ width: size, height: size }} aria-hidden="true">
      <svg viewBox="0 0 24 24" width={size * 0.6} height={size * 0.6}>
        <path
          d="M12 2c.6 4.6 2.4 7.4 10 10-7.6 2.6-9.4 5.4-10 10-.6-4.6-2.4-7.4-10-10 7.6-2.6 9.4-5.4 10-10z"
          fill="currentColor"
        />
      </svg>
    </span>
  );
}

export default function App() {
  const [sessions, setSessions] = useState([]); // [{id, title}], newest first
  const [activeId, setActiveId] = useState(null); // null = a new chat not yet saved
  const [messages, setMessages] = useState([]); // [{role, text}]
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  // The session the user is looking at right now. A reply that arrives after the
  // user has switched to another chat must not be shown in that other chat.
  const activeRef = useRef(null);
  const messagesRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    refreshSessions();
  }, []);

  // Keep the newest message in view. Scroll only the message list itself:
  // scrollIntoView() would also scroll the page and any other scrollable parent.
  useEffect(() => {
    const el = messagesRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  // Grow the message box with its content, up to a limit (then it scrolls).
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [input]);

  async function refreshSessions() {
    try {
      setSessions(await api.listSessions());
    } catch (e) {
      setError(`Couldn't load chats: ${e.message}`);
    }
  }

  function selectChat(id) {
    activeRef.current = id;
    setActiveId(id);
    setError("");
    setMessages([]);
    textareaRef.current?.focus();
    if (id === null) return; // "New chat": nothing to load
    api
      .getMessages(id)
      .then((msgs) => {
        if (activeRef.current === id) setMessages(msgs);
      })
      .catch((e) => setError(`Couldn't load this chat: ${e.message}`));
  }

  async function sendText(rawText) {
    const text = rawText.trim();
    if (!text || sending) return;

    setInput("");
    setError("");
    setSending(true);
    setMessages((m) => [...m, { role: "user", text }]);

    try {
      // A new chat is only saved once its first message is sent, so clicking
      // "New chat" without typing anything doesn't leave empty chats behind.
      let id = activeId;
      if (id === null) {
        id = (await api.createSession()).id;
        activeRef.current = id;
        setActiveId(id);
      }
      const { reply } = await api.sendMessage(id, text);
      if (activeRef.current === id) {
        setMessages((m) => [...m, { role: "assistant", text: reply }]);
      }
      refreshSessions(); // updates the title and moves this chat to the top
    } catch (e) {
      setError(`Message failed: ${e.message}`);
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    sendText(input);
  }

  function handleKeyDown(e) {
    // Enter sends; Shift+Enter inserts a new line.
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendText(input);
    }
  }

  async function handleDelete(session) {
    if (!window.confirm(`Delete "${session.title}"? This can't be undone.`)) return;
    try {
      await api.deleteSession(session.id);
      if (session.id === activeRef.current) selectChat(null);
      setSessions((list) => list.filter((s) => s.id !== session.id));
    } catch (e) {
      setError(`Couldn't delete chat: ${e.message}`);
    }
  }

  const isEmpty = messages.length === 0 && !sending;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <Logo size={34} />
          <h1>{APP_TITLE}</h1>
        </div>
        <span className="badge">
          <span className="dot" aria-hidden="true" />
          Powered by Gemini
        </span>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <button className="new-chat" onClick={() => selectChat(null)}>
            <Icon d={ICONS.plus} />
            New chat
          </button>

          <p className="section-label">Recent chats</p>
          <nav className="session-list" aria-label="Chat history">
            {sessions.length === 0 && (
              <p className="empty">Your conversations will appear here.</p>
            )}
            {sessions.map((s) => (
              <div
                key={s.id}
                className={`session ${s.id === activeId ? "active" : ""}`}
              >
                <button
                  className="session-title"
                  onClick={() => selectChat(s.id)}
                  title={s.title}
                >
                  <Icon d={ICONS.chat} size={16} />
                  <span>{s.title}</span>
                </button>
                <button
                  className="delete"
                  onClick={() => handleDelete(s)}
                  aria-label={`Delete chat "${s.title}"`}
                  title="Delete chat"
                >
                  <Icon d={ICONS.trash} size={16} />
                </button>
              </div>
            ))}
          </nav>
        </aside>

        <main className="chat">
          <div className="messages" ref={messagesRef}>
            <div className="thread">
              {isEmpty && (
                <div className="welcome">
                  <Logo size={56} />
                  <h2>How can I help you today?</h2>
                  <p>Ask anything. Your chats are saved in the sidebar.</p>
                  <div className="suggestions">
                    {SUGGESTIONS.map((s) => (
                      <button key={s} className="suggestion" onClick={() => sendText(s)}>
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, i) =>
                m.role === "assistant" ? (
                  <div key={i} className="row assistant">
                    <Logo size={30} />
                    <div className="bubble assistant markdown">
                      <ReactMarkdown
                        remarkPlugins={remarkPlugins}
                        rehypePlugins={rehypePlugins}
                        components={markdownComponents}
                      >
                        {escapeCurrency(m.text)}
                      </ReactMarkdown>
                    </div>
                  </div>
                ) : (
                  // User messages are shown exactly as typed (no Markdown).
                  <div key={i} className="row user">
                    <div className="bubble user">{m.text}</div>
                  </div>
                )
              )}

              {sending && (
                <div className="row assistant">
                  <Logo size={30} />
                  <div className="bubble assistant typing" aria-label="Thinking">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="composer-wrap">
            {error && (
              <div className="error" role="alert">
                <span>{error}</span>
                <button onClick={() => setError("")} aria-label="Dismiss error">
                  <Icon d={ICONS.close} size={16} />
                </button>
              </div>
            )}
            <form className="composer" onSubmit={handleSubmit}>
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={`Message ${APP_TITLE}…`}
                rows={1}
                autoFocus
              />
              <button
                type="submit"
                className="send"
                disabled={sending || !input.trim()}
                aria-label="Send message"
              >
                <Icon d={ICONS.send} size={18} />
              </button>
            </form>
            <p className="hint">Enter to send · Shift + Enter for a new line</p>
          </div>
        </main>
      </div>
    </div>
  );
}
