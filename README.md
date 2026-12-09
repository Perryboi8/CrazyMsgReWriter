# Crazy Message Rewriter

By Ryan Perry & Brandon Livdahl

Crazy Message Rewriter generates text in a Medieval, Pirate, or Irish Gangster personality. Choose low, medium, or high intensity and optionally protect exact words or phrases. The meaning may change; protected strings must remain exactly as entered.

The React frontend sends requests to a Python/FastAPI backend. The backend loads **Qwen2.5-0.5B-Instruct plus a trained LoRA adapter** and generates a response. A decoding processor enforces protected phrases, and a final check verifies them. Training teaches personality patterns; phrase preservation also depends on explicit decoding rules.

Choose a path:

| Goal | Instructions |
| --- | --- |
| Run the application using the published weights | [Option 1 below](#option-1-run-with-the-published-adapter) |
| Train your own adapter using NRP and kubectl | [Option 2 below](#option-2-train-your-own-adapter-on-nrp) |
| Edit the frontend or troubleshoot the API | [Backend and development guide](backend/README.md) |

## Requirements and source code

These commands target **Linux or WSL with Bash**. Install Git, Python 3.12 with virtual-environment support, and Node.js 22.12 or newer with npm. On other systems, adapt the shell and Python installation steps. First startup needs Internet access to download the base model; CPU inference is supported, so a local GPU is optional.

Clone the `backend` branch for the current application instructions and phrase-enforcement code. Once this work is merged, the default branch can be used instead. The initial release tag's automatically generated **Source code** archive predates these changes; use its uploaded model ZIP together with this branch's application code.

```bash
git clone --branch backend https://github.com/Perryboi8/CrazyMsgReWriter.git
cd CrazyMsgReWriter
```

Already cloned? Switch to `backend` after saving any local changes. Run the remaining commands from the **repository root**, and keep the same terminal open so exported variables remain available.

## Option 1: Run with the published adapter

No NRP account or training run is needed for this option.

### 1. Install the local environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

This installs a CPU build of PyTorch. For a compatible NVIDIA GPU, use the appropriate CUDA build from the [official PyTorch installation instructions](https://pytorch.org/get-started/locally/) instead of that CPU command. The backend uses CUDA when available and otherwise uses CPU.

### 2. Download the release weights

Download **`cmr-training-results.zip`** from [Adapterv1 / WeightedData](https://github.com/Perryboi8/CrazyMsgReWriter/releases/tag/WeightedData). This is the uploaded model asset, separate from GitHub's Source code downloads.

The following commands place it in the ignored project cache so it does not overwrite an adapter you trained yourself:

```bash
mkdir -p .cache/releases/WeightedData
curl --fail --location --retry 3 \
  https://github.com/Perryboi8/CrazyMsgReWriter/releases/download/WeightedData/cmr-training-results.zip \
  --output .cache/releases/WeightedData/cmr-training-results.zip
```

Verify the initial release asset before extracting. **Stop if verification fails.** If the asset is replaced in the release, its checksum will change and these instructions must be updated.

```bash
sha256sum --check <<'CHECKSUM'
e532cd7233a0ebf11a10ba5c88c13dd4e25e2572f5b58f7fa291bf5494a13bd9  .cache/releases/WeightedData/cmr-training-results.zip
CHECKSUM
```

After the check reports `OK`, extract and select the adapter:

```bash
python -m zipfile -e \
  .cache/releases/WeightedData/cmr-training-results.zip \
  .cache/releases/WeightedData
export CMR_ADAPTER_PATH="$PWD/.cache/releases/WeightedData/cmr-training-results/run/adapter"
```

Check that the directory contains the weights, configuration and tokenizer:

```bash
ls "$CMR_ADAPTER_PATH"
```

Expected files include `adapter_model.safetensors`, `adapter_config.json`, `tokenizer.json`, `tokenizer_config.json`, and `chat_template.jinja`. Keep the complete adapter folder together. The ZIP also contains split files and other training artifacts for inspection.

The published training split contains **12 Medieval, 3 Pirate, and 3 Irish Gangster examples**. Its validation and test splits contain Medieval only. This is a smoke-test adapter: it demonstrates the pipeline, but personality quality, grammar and word placement can be weak.

### 3. Build and start the application

```bash
npm --prefix frontend run build
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

The backend downloads the base model on first startup into `.cache/huggingface` (or `HF_HOME` if already set), then loads the adapter once. Wait for **Application startup complete**, then open **http://127.0.0.1:8000**.

Click **Try an example**, choose a personality and intensity, and click **Rewrite message**. Loading, results, copy, original-message comparison and errors appear in the interface. The model runs on your computer; it does not call a hosted text-generation API. The app does not save user messages or generated outputs. Fonts may load from Google Fonts.

Keep the terminal running. Stop the server with **Ctrl+C**. In a new terminal, activate `.venv` and export `CMR_ADAPTER_PATH` again before restarting. A shell `export` is not stored permanently or read automatically from an `.env` file.

### 4. Verify the setup

In another terminal, check readiness:

```bash
curl --fail http://127.0.0.1:8000/api/health
```

Look for `"ready": true`. To exercise real model inference:

```bash
curl --fail-with-body http://127.0.0.1:8000/api/rewrite \
  --header 'Content-Type: application/json' \
  --data '{"original":"Please tell my wife I will be home soon.","style":"medieval","intensity":"medium","protected_details":["wife"]}'
```

The response should include generated text and `"protected_details_preserved": true`. This verifies inclusion of `wife`, not quality of the personality.

For automated API and decoding checks:

```bash
source .venv/bin/activate
python -m pip install pytest httpx
python -m pytest backend/test_app.py backend/test_constraints.py -q
```

These tests use a stub model or toy tokenizer. The browser or curl request above tests the real downloaded adapter.

## Option 2: Train your own adapter on NRP

Follow the [NRP training guide](training/README.md). It covers:

1. NRP account/namespace access, `kubectl`, `kubelogin`, and kubeconfig setup.
2. Dataset preparation and selecting a pushed source commit.
3. Creating persistent storage and submitting a one-GPU Job.
4. Watching logs and checking completion.
5. Copying the trained adapter and results to your computer.
6. Deleting the training Job and download pod while keeping the PVC.
7. Starting this application with the new adapter.

NRP training is optional for using the release. The training Job produces weights; it does not host the website or serve inference requests.

## Hosting and architecture

```mermaid
flowchart LR
    UI[React browser interface] -->|POST /api/rewrite| API[FastAPI backend]
    API --> M[Base model + LoRA adapter]
    M --> C[Protected-phrase decoding and final check]
    C -->|Generated result| UI
```

After a frontend build, one Python server serves the interface and API. During development, Vite serves the interface and proxies `/api` to port 8000. See [the backend guide](backend/README.md) for development commands and limits.

The startup command above binds to your own computer only. Public deployment additionally needs a suitable server with the model files, HTTPS, access/request controls and process management. Visitors use their browsers; only the hosting server needs the adapter. This repository currently documents local hosting, not a complete public production deployment.
