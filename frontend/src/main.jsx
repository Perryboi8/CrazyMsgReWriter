import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const PERSONALITIES = [
  {
    value: "medieval",
    label: "Medieval",
    icon: "♜",
    description: "A little old-world charm. A message fit for the royal court.",
  },
  {
    value: "pirate",
    label: "Pirate",
    icon: "🏴‍☠️",
    description:
      "A treacherous outlaw of the sea. A message fit for the worst of them",
  },
  {
    value: "irish gangster",
    label: "Irish Gangster",
    icon: "☘️",
    description:
      "Quick Tempered Guinness loving notorious gangster from the 1920's Era. A message fit for the bar fight",
  },
];

function App() {
  const [message, setMessage] = useState("");
  const [personality, setPersonality] = useState("medieval");
  const [intensity, setIntensity] = useState("medium");
  const [words, setWords] = useState([]);
  const [draftWord, setDraftWord] = useState("");
  const [error, setError] = useState("");
  const [request, setRequest] = useState(null);
  const [busy, setBusy] = useState(false);
  const [connection, setConnection] = useState("checking");
  const [connectionError, setConnectionError] = useState("");
  const [copied, setCopied] = useState(false);
  const activeRequest = useRef(null);
  const selected = PERSONALITIES.find((item) => item.value === personality);

  async function checkConnection(signal) {
    setConnection("checking");
    setConnectionError("");
    try {
      const response = await fetch("/api/health", { signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(10000)]) : AbortSignal.timeout(10000) });
      if (!response.ok) throw new Error();
      const health = await response.json();
      setConnection(health.ready ? "ready" : "offline");
      if (!health.ready) setConnectionError(health.error || "The model is not ready yet.");
    } catch (err) {
      if (signal?.aborted) return;
      setConnection("offline");
      setConnectionError("The model connection is unavailable. Check again when it is ready.");
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    checkConnection(controller.signal);
    return () => { controller.abort(); activeRequest.current?.abort(); };
  }, []);

  function updateMessage(value) {
    setMessage(value);
    setRequest(null);
    setError("");
  }

  function addWord() {
    const word = draftWord.trim();
    if (!word) return;
    if (!message.includes(word)) {
      setError(
        "That exact word or phrase must appear in your message, including capitalization.",
      );
      return;
    }
    if (!words.includes(word)) setWords([...words, word]);
    setDraftWord("");
    setError("");
    setRequest(null);
  }

  async function submit(event) {
    event.preventDefault();
    if (activeRequest.current) return;
    const pending = draftWord.trim();
    const protectedDetails = [
      ...new Set([...words, ...(pending ? [pending] : [])]),
    ];
    if (!message.trim()) {
      setError("Write a message first.");
      return;
    }
    const missing = protectedDetails.filter((word) => !message.includes(word));
    if (missing.length) {
      setError(
        `These protected details are missing from your message: ${missing.join(", ")}`,
      );
      return;
    }
    setWords(protectedDetails);
    setDraftWord("");
    setError("");
    const payload = {
      original: message,
      style: personality,
      intensity,
      protected_details: protectedDetails,
    };
    const controller = new AbortController();
    activeRequest.current = controller;
    setBusy(true);
    setRequest(null);
    setCopied(false);
    try {
      const response = await fetch("/api/rewrite", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(180000)]),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        if (response.status === 503) setConnection("offline");
        const detail = data?.detail;
        throw new Error(typeof detail === "string" ? detail : "The message could not be processed. Check its length and protected details.");
      }
      if (typeof data?.rewrite !== "string" || !data.rewrite.trim() || data.protected_details_preserved !== true) {
        throw new Error("An incomplete result was received. Please try again.");
      }
      setRequest({ ...payload, rewrite: data.rewrite });
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(err.name === "TimeoutError" ? "The rewrite took too long. Try a shorter message." : err instanceof TypeError ? "The model connection was interrupted. Please check the connection and try again." : err.message);
    } finally {
      activeRequest.current = null;
      setBusy(false);
    }
  }

  async function copyRewrite() {
    try {
      await navigator.clipboard.writeText(request.rewrite);
      setCopied(true);
    } catch {
      setError("Copy is unavailable. You can select and copy the rewrite directly.");
    }
  }

  function reset() {
    setMessage("");
    setWords([]);
    setDraftWord("");
    setError("");
    setRequest(null);
    setPersonality("medieval");
    setIntensity("medium");
  }

  function loadExample() {
    setMessage("Your rent is due Friday. Please send me $800.");
    setWords(["Friday", "$800"]);
    setDraftWord("");
    setError("");
    setRequest(null);
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a
          className="brand"
          href="#main"
          aria-label="Crazy Message Rewriter home"
        >
          <span className="brand-icon" aria-hidden="true">
            ✳
          </span>
          <span>
            CMR<span className="brand-divider">/</span>
            <span className="brand-label">Message studio</span>
          </span>
        </a>
        <span className="phase-badge">Ryan Perry & Brandon Livdahl</span>
      </header>

      <main id="main">
        <section className="intro">
          <span className="eyebrow">A LITTLE MORE PERSONALITY</span>
          <h1>
            Say it with <span>character.</span>
          </h1>
          <p>
            Give your everyday messages a new voice while keeping the details
            that matter.
          </p>
        </section>
        <form onSubmit={submit}>
          <fieldset className="editor-fields" disabled={busy}>
          <legend className="sr-only">Compose a rewrite</legend>
          <div className="workspace">
            <section
              className="card composer"
              aria-labelledby="message-heading"
            >
              <div className="card-heading">
                <div>
                  <span className="section-kicker">YOUR MESSAGE</span>
                  <h2 id="message-heading">Start with the basics</h2>
                </div>
                <button
                  className="text-button"
                  type="button"
                  onClick={loadExample}
                >
                  Try an example
                </button>
              </div>
              <label className="sr-only" htmlFor="message">
                Your message
              </label>
              <textarea
                id="message"
                value={message}
                onChange={(event) => updateMessage(event.target.value)}
                placeholder="Type or paste your message here..."
                maxLength={1000}
              />
              <div className="message-meta">
                <span>Write what you want to say.</span>
                <span>{message.length} / 1,000 characters</span>
              </div>
              <div className="field-heading">
                <label htmlFor="protected">Protect important details</label>
                <span className="optional">Optional</span>
              </div>
              <p className="field-help" id="protected-help">
                Add exact words or phrases that should stay in your message.
              </p>
              <div className="word-entry">
                <input
                  id="protected"
                  value={draftWord}
                  onChange={(event) => setDraftWord(event.target.value)}
                  aria-describedby="protected-help"
                  placeholder="e.g. Friday or $800"
                  maxLength={200}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      addWord();
                    }
                  }}
                />
                <button
                  className="add-button"
                  type="button"
                  onClick={addWord}
                  disabled={!draftWord.trim()}
                >
                  Add <span>+</span>
                </button>
              </div>
              <div className="tags">
                {words.map((word) => (
                  <span
                    className={`tag${message.includes(word) ? "" : " tag-missing"}`}
                    key={word}
                  >
                    {word}
                    <button
                      type="button"
                      aria-label={`Remove ${word}`}
                      onClick={() => {
                        setWords(words.filter((item) => item !== word));
                        setRequest(null);
                      }}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}
              <div className="form-footer">
                <button className="reset-button" type="button" onClick={reset}>
                  Start over
                </button>
                <button className="primary-button" type="submit" disabled={busy || connection !== "ready"}>
                  <span aria-hidden="true">✳</span> {busy ? "Rewriting…" : "Rewrite message"}
                </button>
              </div>
            </section>
            <aside className="card settings" aria-labelledby="settings-heading">
              <span className="section-kicker">MAKE IT YOURS</span>
              <h2 id="settings-heading">Set the tone</h2>
              <p className="settings-intro">
                Choose a personality and how strongly it comes through.
              </p>
              <label htmlFor="personality">Personality</label>
              <div className="select-wrap">
                <select
                  id="personality"
                  value={personality}
                  onChange={(event) => {
                    setPersonality(event.target.value);
                    setRequest(null);
                  }}
                >
                  {PERSONALITIES.map((item) => (
                    <option value={item.value} key={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="personality-note">
                <span className="personality-icon" aria-hidden="true">
                  {selected.icon}
                </span>
                <div>
                  <strong>{selected.label}</strong>
                  <p>{selected.description}</p>
                </div>
              </div>
              <fieldset>
                <legend>Intensity</legend>
                <div className="intensity-options">
                  {["low", "medium", "high"].map((level) => (
                    <label
                      className={intensity === level ? "active" : ""}
                      key={level}
                    >
                      <input
                        type="radio"
                        name="intensity"
                        value={level}
                        checked={intensity === level}
                        onChange={() => {
                          setIntensity(level);
                          setRequest(null);
                        }}
                      />
                      {level}
                    </label>
                  ))}
                </div>
                <p className="field-help">
                  Choose how much personality to add.
                </p>
              </fieldset>
              <div className="model-note">
                <span aria-hidden="true">✧</span>
                <p>
                  <strong>{connection === "ready" ? "Trained model connected" : connection === "checking" ? "Connecting to the model…" : "Model unavailable"}</strong>
                  {connection === "ready" ? "Your protected words stay exactly as written. Let the rest of the message take on a new personality." : connectionError}
                  <button type="button" className="text-button connection-button" disabled={connection === "checking" || busy} onClick={() => checkConnection()}>Check connection</button>
                </p>
              </div>
            </aside>
          </div>
          </fieldset>
        </form>
        <section
          className={`card result${request ? " has-request" : ""}`}
          aria-live="polite"
          aria-busy={busy}
        >
          <div className="result-icon" aria-hidden="true">
            ✧
          </div>
          <div className="result-content">
            {busy ? (
              <><span className="section-kicker">WORKING ON YOUR MESSAGE</span><h2>Adding a little character…</h2><p>This may take a moment. Your rewrite will appear here.</p></>
            ) : request ? (
              <>
                <div className="result-heading"><div><span className="section-kicker">YOUR REWRITE</span><h2>Your message, with character</h2></div><button type="button" className="text-button" onClick={copyRewrite}>{copied ? "Copied!" : "Copy rewrite"}</button></div>
                <blockquote>{request.rewrite}</blockquote>
                <div className="request-meta">
                  <span>
                    Personality: <strong>{request.style}</strong>
                  </span>
                  <span>
                    Intensity: <strong>{request.intensity}</strong>
                  </span>
                  <span>
                    Protected:{" "}
                    <strong>
                      {request.protected_details.join(", ") || "None"}
                    </strong>
                  </span>
                </div>
                <p>{request.protected_details.length ? "✓ All protected details are present. " : ""}Meaning may change with the personality.</p>
                <details className="original-message"><summary>View original message</summary><p>{request.original}</p></details>
              </>
            ) : (
              <>
                <span className="section-kicker">YOUR RESULT</span>
                <h2>Your message, with a twist</h2>
                <p>Write a message, choose its personality, and make it your own.</p>
              </>
            )}
          </div>
        </section>
        <footer className="page-footer">
          <span>Crazy Message Rewriter</span>
          <span>Made for messages with personality.</span>
        </footer>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
