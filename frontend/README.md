# Message studio frontend

The React interface sends the original message, personality, intensity and protected details to `POST /api/rewrite`. It displays model connection status, loading, generated output, original-message comparison, copy, and actionable errors. It never substitutes a canned rewrite if the model is unavailable.

For the full setup and one-address professor demo, see [the backend guide](../backend/README.md). To edit the interface with hot reload, run the model API on port 8000 and then `npm run dev` from this directory. Vite proxies `/api` to the backend. For a built UI, `npm run build` creates `dist`; the Python backend serves that directory when started.

Personality values match the training data: `medieval`, `pirate`, and `irish gangster`. Messages are sent to the configured local server and not saved by the app. Fonts load from Google Fonts with local fallbacks.
