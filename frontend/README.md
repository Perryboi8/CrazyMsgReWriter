

`src/main.jsx` defines `PERSONALITIES` and the form submission handler. The handler currently builds this request in React state:

```json
{
  "original": "Your rent is due Friday. Please send me $800.",
  "style": "medieval",
  "intensity": "medium",
  "protected_details": ["Friday", "$800"]
}
```

Replace the preview step with a call to your backend when available. Personality values should match the dataset labels. Only offer trained personalities once the model is connected. The frontend check validates user selections; the backend must separately verify protected details in generated rewrites.

The app does not store or send messages. Fonts load from Google Fonts, with local fallback fonts if unavailable.
