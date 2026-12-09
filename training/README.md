# Train your own adapter on NRP

This guide fine-tunes a LoRA adapter on **Qwen2.5-0.5B-Instruct**, saves it to an NRP persistent volume, and downloads it for use in the app. It does not pretrain a language model from scratch or deploy an inference service.

For running the app without training, use the [published-adapter setup](../README.md#option-1-run-with-the-published-adapter). Commands below use Linux/WSL Bash and run from the repository root. Use the same terminal throughout, or restore the environment variables when opening a new one.

## 1. Get access and connect kubectl

You need your own NRP account and membership in a namespace that can create Jobs, Pods and PVCs and request a compatible NVIDIA GPU. Access to this public Git repository does not grant cluster access.

Follow the official [NRP getting-access guide](https://nrp.ai/documentation/userdocs/start/getting-started/) to register/join a namespace and install:

- [`kubectl`](https://kubernetes.io/docs/tasks/tools/), the Kubernetes command-line tool.
- The [`kubelogin` OIDC plugin](https://github.com/int128/kubelogin) used by NRP's kubeconfig.
- The [NRP kubeconfig](https://nrp.ai/config), configured as described in the NRP guide. If you already have a kubeconfig for other clusters, use a separate file and `KUBECONFIG` rather than overwriting it. Do not commit kubeconfig or tokens to Git.

After configuration, inspect your contexts and select the Nautilus context. If your context has a different name, substitute that name:

```bash
kubectl config get-contexts
kubectl config use-context nautilus
kubectl config set-context --current --namespace=YOUR_NAMESPACE
kubectl config view --minify -o jsonpath='{..namespace}{"\n"}'
kubectl get pods
kubectl get resourcequota
kubectl get storageclass
```

Replace `YOUR_NAMESPACE` with your actual namespace. The first cluster request may open a browser for login. An empty pod list is normal. A `Forbidden` error means access or namespace membership needs to be resolved before creating resources.

The supplied manifests request one generic `nvidia.com/gpu`, two CPUs and 8 GiB RAM with equal requests/limits. The PVC requests 10 GiB from `rook-cephfs`. Check that your namespace can use these resources. Special GPU types have different resource names and access rules; see [NRP GPU Pods](https://nrp.ai/documentation/userdocs/running/gpu-pods/). Available storage classes and regional restrictions are described in [NRP Ceph storage](https://nrp.ai/documentation/userdocs/storage/ceph/).

## 2. Prepare the source and data

If you have not cloned the project, follow [the root README](../README.md#requirements-and-source-code). To change and publish your own dataset, fork the public repository and use your fork as the source.

Each row in `data/dataset.json` contains:

```json
{
  "original": "Please tell my wife I will be home soon.",
  "style": "medieval",
  "intensity": "medium",
  "protected_details": ["wife"],
  "rewrite": "Pray, tell my wife that I shall return home soon."
}
```

Use the exact style labels `medieval`, `pirate`, `irish gangster` and intensity labels `low`, `medium`, `high`. Protected phrases must appear exactly in both the original and target rewrite. Include varied, reviewed originals and balance styles and intensities. The current dataset is only for a smoke test, with six distinct original messages; the Pirate and Irish Gangster examples share one original. It cannot provide meaningful evaluation of all three personalities.

The live app allows meaning changes. The existing training prompt in `training/common.py` still asks to preserve meaning, and `training/evaluate.py` uses that training prompt. Decide on the intended objective before a new training run: if creative changes are desired, update `SYSTEM` and review the target rewrites to match that objective. The app's decoding constraints enforce protected strings separately from what the adapter learns.

Check and split the data locally; this needs Python only, not a local GPU or training packages:

```bash
python3.12 training/prepare.py --output /tmp/cmr-splits
```

The script prints per-style/per-intensity counts for training, validation and test. All variants of the same original stay together. Related paraphrases need manual grouping or deduplication, because grouping is based on exact originals after trimming whitespace.

After expanding the data, require all personalities in each split:

```bash
python3.12 training/prepare.py --output /tmp/cmr-three-style-splits --require-all-styles
```

This strict command is expected to fail on the current small dataset: validation/test have no Pirate or Irish Gangster examples. Presence in each split is a minimum coverage check, not evidence of enough data. Review all intensity counts as well. The deterministic split is not stratified.

Keep the final test set untouched while choosing training settings. The job runs preparation from its checked-out dataset; for the same data and seed it recreates the same split. Freeze the source commit and split files for a reported experiment.

## 3. Choose the training commit and settings

Commit and push your reviewed dataset and training-code changes. Run:

```bash
git status
git rev-parse HEAD
```

Copy the full 40-character SHA of the **pushed** commit. Local edits do not reach the cluster automatically.

Open `training/nrp/job.yaml` and update these values before every new experiment:

| Setting | What to check |
| --- | --- |
| `GIT_REF` | Replace the existing example SHA with your pushed commit SHA. Leaving it unchanged trains the old dataset. |
| GitHub archive URL | The job downloads from `Perryboi8/CrazyMsgReWriter`. For a fork, change this URL to your public fork. |
| Archive directory in `cd` | If you renamed the fork, match GitHub's `<repository-name>-<SHA>` archive folder. |
| `--epochs 1` | One epoch is a pipeline smoke test. For a larger experiment, choose a value such as `--epochs 3` and compare validation results. More epochs do not guarantee better results. |
| Preparation command | Add `--require-all-styles` for a three-style experiment once the dataset passes coverage checks. |
| Output paths | `/work/run`, `/work/splits`, and `/work/source-commit.txt` are reused. Download earlier results before rerunning or choose new paths consistently. |

The job downloads a public commit ZIP with Python, so its image does not need Git installed. It installs the pinned top-level training dependencies inside the GPU container; you do not need CUDA training packages installed on your laptop.

The submitted manifest is read from your local file, so an edit that only sets `GIT_REF` does not itself need another push. The source commit it references must already be public and must contain your dataset and scripts.

## 4. Create persistent storage and launch

The project uses a separate PVC, `crazy-message-training`. If that name already belongs to an unrelated experiment in a shared namespace, change `claimName`/PVC names in all three manifests and the commands below.

```bash
kubectl apply -f training/nrp/pvc.yaml
kubectl get pvc crazy-message-training -w
```

Wait for `Bound`, then press Ctrl+C to stop the watch. The PVC keeps results after a pod ends. If it stays pending, inspect `kubectl describe pvc crazy-message-training` and the storage-class/access configuration.

If a Job named `crazy-message-smoke` already exists from your previous run, save any logs/results you need, then delete that Job before resubmitting. Kubernetes usually does not allow changing an existing Job's pod template. Do not delete someone else's Job or the PVC.

```bash
kubectl apply -f training/nrp/job.yaml
kubectl get pods -l job-name=crazy-message-smoke -w
```

Once the pod starts, stop the watch with Ctrl+C and follow the logs:

```bash
kubectl logs -f job/crazy-message-smoke
```

A successful run downloads the model, prepares data, trains one adapter, saves it, and generates validation comparisons. Look for `Adapter saved to /work/run/adapter`, then check that the entire Job finished:

```bash
kubectl get job crazy-message-smoke
```

Expect `1/1` completions. If the Job fails, preserve its logs before deleting it:

```bash
kubectl describe pod -l job-name=crazy-message-smoke
kubectl logs job/crazy-message-smoke
```

A pending pod is a scheduling/storage/quota issue, not necessarily a training error. Check GPU compatibility with the image's CUDA version, CPU/memory policy, namespace access and outbound connectivity. The template uses `backoffLimit: 0`, so failures do not automatically retry. Fix the cause, then delete/recreate the failed Job. Do not leave idle GPU pods running.

## 5. Download the adapter and results

A completed training container cannot be used for normal `kubectl cp`. Start the supplied temporary **CPU-only**, read-only download pod on the same PVC:

```bash
kubectl apply -f training/nrp/download-pod.yaml
kubectl wait --for=condition=Ready pod/cmr-download --timeout=120s
kubectl exec cmr-download -- ls /work/run/adapter
```

Create a new local result directory for this run and copy the artifacts. Do this only after training is complete:

```bash
cmr_results_dir="$HOME/cmr-training-results-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$cmr_results_dir"
kubectl cp cmr-download:/work/run "$cmr_results_dir/run"
kubectl cp cmr-download:/work/splits "$cmr_results_dir/splits"
kubectl cp cmr-download:/work/source-commit.txt "$cmr_results_dir/source-commit.txt"
kubectl logs job/crazy-message-smoke > "$cmr_results_dir/training.log"
ls "$cmr_results_dir/run/adapter"
```

Keep the complete `adapter` directory together, especially its `.safetensors` weights, adapter configuration and tokenizer files. The `run` directory also includes checkpoints and validation outputs. There is no need to download the large `/work/huggingface` base-model cache; the local app can download the base model itself.

`run/validation-results.json` compares raw base-model and adapter outputs with the training prompt. It does **not** run the web app's protected-phrase processor. Use it to assess learned behavior, then separately test the complete app. Exact-string scores alone do not measure personality, fluency or intensity.

For a final test comparison, run the following in a compatible CUDA Python environment with the training dependencies and mounted/copied files, after training decisions are fixed. This is a Python command inside that environment, not a `kubectl` command to execute on a completed container:

```bash
python training/evaluate.py --input /work/splits/test.json --adapter /work/run/adapter --output /work/run/test-results.json
```

If you perform that additional evaluation, copy the new results too. The existing Job evaluates validation data only.

## 6. Clean up compute resources

Once the files are copied, delete the project Job and helper pod. The helper has no GPU and exits after one hour, but still remove it promptly:

```bash
kubectl delete pod cmr-download --ignore-not-found
kubectl delete job crazy-message-smoke --ignore-not-found
kubectl get pods
```

Deleting the Job also removes its training pod. Leave unrelated resources alone. These commands keep the PVC and its results. The PVC's storage class uses a Delete reclaim policy; deleting the PVC can permanently delete its data, so keep local backups.

## 7. Run the app with your new adapter

Install the local environment and build the frontend using [the root setup instructions](../README.md#option-1-run-with-the-published-adapter). Skip the published-release download, since you already have your own adapter.

In the same terminal used for downloading, point to this run:

```bash
source .venv/bin/activate
export CMR_ADAPTER_PATH="$cmr_results_dir/run/adapter"
npm --prefix frontend run build
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

In another terminal or on another day, substitute the actual absolute path to your downloaded `run/adapter` directory. Restart the backend whenever changing adapters; editing the dataset alone does not change a running model. Open http://127.0.0.1:8000 after startup. No NRP pod is needed for local CPU inference.

For reproducible experiments, record the complete package environment, GPU/CUDA versions, dataset splits, prompts and base-model revision. Top-level dependencies are pinned, but transitive dependencies and the base-model revision are not. The template does not automatically resume from checkpoints after interruption.
