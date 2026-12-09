# Run the trained model with the frontend

For a fresh install, follow the [root README's release setup](../README.md#option-1-run-with-the-published-adapter), which includes cloning the current branch, downloading/verifying the release ZIP, selecting its adapter path, and starting the complete app. To train your own weights first, use the [NRP and kubectl guide](../training/README.md).

Run commands from the repository root. The server uses Qwen2.5-0.5B-Instruct and the downloaded LoRA adapter. It loads the model once and generates real sentences, with no canned-response fallback. The live prompt allows meaning changes while requiring exact protected strings. The current adapter is a smoke-test experiment; fluency and style are still limited by its training.

## First-time setup (CPU demo)

Python 3.12 is recommended. Use a virtual environment to keep packages separate from system Python:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements.txt
```

For a CUDA GPU, install a compatible CUDA-enabled PyTorch build instead of the CPU wheel above. The server automatically uses CUDA when available and otherwise uses CPU. First startup downloads the base model from Hugging Face, approximately 1 GB, into the ignored `.cache/huggingface` project directory (or the existing `HF_HOME` location if set). Subsequent runs reuse it.

By default the adapter loads from `~/cmr-training-results/run/adapter`. It must contain `adapter_config.json`, `adapter_model.safetensors`, and the tokenizer files saved by training. To use another location, set `CMR_ADAPTER_PATH` before starting the server. Keep trained weights, model caches and virtual environments out of Git.

## Review the complete app at one address

Build the UI, then run one server worker from the repository root:

```bash
npm --prefix frontend ci
npm --prefix frontend run build
source .venv/bin/activate
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 once the terminal reports application startup complete. Use Try an example, choose a personality and intensity, and press Rewrite message. The result comes from the trained model. Original messages and rewrites are not saved by the app. Google Fonts may load remotely.

If startup cannot load the adapter, the server still serves the interface with a Model unavailable state. Inspect the terminal, correct the adapter location or dependency issue, restart the server, then use Check connection. Ctrl+C stops the server. No NRP pod is needed for a local CPU demo.

## While editing the frontend

Keep the API running on port 8000. In a second terminal run `npm --prefix frontend run dev` and open the address Vite prints. Vite proxies `/api` requests to the model server, so no CORS configuration is needed. The same proxy is configured for `npm run preview`. Rebuild and restart the Python server before reviewing a changed production build.

## API and checks

- `GET /api/health`: readiness, base-model identifier and device.
- `POST /api/rewrite`: accepts `original`, `style`, `intensity`, and `protected_details`; returns `rewrite` and `protected_details_preserved`.
- Styles match the frontend: `medieval`, `pirate`, `irish gangster`. Intensities: `low`, `medium`, `high`.
- Inputs are limited to 1,000 characters, 20 protected details and 384 prompt tokens to keep the demo bounded. A retry allows up to 768 prompt tokens. Output normally allows 128 tokens, with a larger budget when needed to fit protected phrases; requests requiring more than 512 output tokens are rejected. Use short messages for review.
- Protected phrases are enforced during token generation. The model chooses surrounding text; after a short gap or before it can end early, a decoding processor requires the next missing phrase verbatim, then lets the model continue. This uses the trained model plus explicit decoding constraints, rather than demonstrating that the adapter learned perfect preservation. Meaning can change; word placement and fluency may be awkward.
- The final exact-string check and one retry remain as safeguards for unusual tokenizer or output-format cases. A second failure is rejected instead of returning a result that is missing a requested phrase. No code copies the original or appends a keyword list as a fallback.
- The demo handles one generation at a time; overlapping requests receive HTTP 429. Run a single worker to avoid duplicating model memory. A browser timeout does not stop an already-running generation.
- This is a local review server. Public hosting needs an appropriate serving setup with authentication, request limits and deployment configuration.

API contract checks can run without model weights:

```bash
python -m pip install pytest httpx
python -m pytest backend/test_app.py backend/test_constraints.py -q
```

References: [PEFT model loading](https://huggingface.co/docs/peft/en/package_reference/peft_model), [Vite API proxy](https://vite.dev/config/server-options#server-proxy).
