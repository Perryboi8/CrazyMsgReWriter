import React, { useState } from "react";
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
  const selected = PERSONALITIES.find((item) => item.value === personality);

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

  function submit(event) {
    event.preventDefault();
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
    // This structured request can be sent to the model API when it is available.
    setRequest({
      original: message.trim(),
      style: personality,
      intensity,
      protected_details: protectedDetails,
    });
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
              />
              <div className="message-meta">
                <span>Write what you want to say.</span>
                <span>{message.length} characters</span>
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
                <button className="primary-button" type="submit">
                  <span aria-hidden="true">✳</span> Preview request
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
                  <strong>Preview mode</strong>The model is not connected yet.
                </p>
              </div>
            </aside>
          </div>
        </form>
        <section
          className={`card result${request ? " has-request" : ""}`}
          aria-live="polite"
        >
          <div className="result-icon" aria-hidden="true">
            ✧
          </div>
          <div className="result-content">
            {request ? (
              <>
                <span className="section-kicker">READY FOR THE MODEL</span>
                <h2>Request preview</h2>
                <blockquote>{request.original}</blockquote>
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
                <p>
                  This is a preview of your request, not a generated rewrite.
                </p>
              </>
            ) : (
              <>
                <span className="section-kicker">YOUR RESULT</span>
                <h2>Your message, with a twist</h2>
                <p>Fill in your message and preview the request here.</p>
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
