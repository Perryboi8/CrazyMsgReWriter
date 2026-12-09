# Model training experiment

This is an independent smoke-test pipeline; it does not modify or connect the frontend. It fine-tunes a LoRA adapter on Qwen2.5-0.5B-Instruct, a pretrained model. It does not pretrain a model from scratch. The current dataset is far too small for a meaningful quality evaluation: six distinct original messages produce four training, one validation and one test original. Review and expand examples before using the result.

## Three personalities

The model takes a style as an input and trains one adapter for all three personalities. Use these exact values, which match the frontend: `medieval`, `pirate`, and `irish gangster`. The intensity values are `low`, `medium`, and `high`. The source data includes three smoke-test examples for each of pirate and Irish gangster, all based on a single original message. These examples are only enough to exercise the training pipeline, not to teach or evaluate those styles reliably. Prompting the base model for a style is not evidence that fine-tuning taught it that style.

Add varied original messages and, where practical, provide examples for each style and intensity on the same original. Preserve the original meaning and exact protected details; avoid turning a gangster tone into threats or invented facts. Review all examples, including the existing rent examples, before using them for training. Keep examples reasonably balanced across styles and intensities. Group related or paraphrased originals before splitting if they could leak the same content across splits; the script only groups exact originals after trimming whitespace.

Preparation prints counts for each style and intensity in every split and warns if a style is missing. For a three-style experiment, use `--require-all-styles` to fail if any style is absent from train, validation, or test. The deterministic split is not stratified, so a particular seed may lack coverage even when the complete dataset includes all styles; add sufficiently varied data and inspect the counts. Presence alone is not enough for a meaningful comparison. The evaluator reports protected-detail preservation by style and intensity, but each style and intensity also needs human review for tone, intensity and meaning.

## What each step does

- `prepare.py` checks the JSON fields and exact protected details, then deterministically splits by original message so intensity variants stay together. It does not check meaning, tone, semantic duplicates or data licensing; review these manually.
- `train.py` trains only LoRA adapter weights, evaluates on validation data and saves checkpoints and the adapter.
- `evaluate.py` generates both base and adapted outputs using the same prompt and deterministic decoding. It reports exact-detail checks and saves outputs for human review. This check alone does not establish that meaning or tone is correct.
- The test split is held out. Use validation results for development, and use the test split for a final comparison after choices are fixed.

## Local data check

From the repository root, using Python 3:

```bash
python training/prepare.py --output /tmp/cmr-splits
```

Once examples for all three styles are available, check coverage with:

```bash
python training/prepare.py --output /tmp/cmr-three-style-splits --require-all-styles
```

The provided NRP job deliberately allows incomplete coverage for a pipeline smoke test. For a real three-style experiment, add `--require-all-styles` to its preparation command and use reviewed, representative data.

Do not place real private user messages in the public Git repository. Save and version the dataset splits for any actual experiment. If examples are expanded, make new splits once, without looking at test results while tuning.

## NRP smoke test

Prerequisites: an NRP namespace, a working `kubectl` context, permission to create PVCs and Jobs, access to one compatible NVIDIA GPU, and outbound access to GitHub, PyPI and Hugging Face. Confirm the image and CUDA driver are compatible with the assigned node. NRP scheduling or namespace policy may require different CPU, memory, storage or GPU settings. The sample is not yet tested on your cluster.

1. Commit and push this branch to GitHub. Note its commit SHA with `git rev-parse HEAD`. The repository is public, so only push content you intend to publish.
2. Edit `training/nrp/job.yaml` and set `GIT_REF` to that SHA. The Job downloads the public GitHub archive for that commit, so the commit must already be reachable there. For reproducibility use a full published commit SHA, not a moving branch name. If you edit the manifest after the commit, the change to the local manifest need not be pushed for `kubectl apply` to read it.
3. Create the separate volume and wait until it is bound:

   ```bash
   kubectl apply -f training/nrp/pvc.yaml
   kubectl get pvc crazy-message-training -w
   ```

   Stop the watch with Ctrl+C once the status is `Bound`. The class uses a `Delete` reclaim policy; deleting the PVC can permanently delete its data. Back up valuable outputs.
4. Launch and monitor the Job:

   ```bash
   kubectl apply -f training/nrp/job.yaml
   kubectl get pods -l job-name=crazy-message-smoke -w
   kubectl logs -f job/crazy-message-smoke
   ```

   If pending, inspect `kubectl describe pod -l job-name=crazy-message-smoke` for scheduling events. The job uses `/work` on the PVC for the model cache, splits, checkpoints, source commit and validation outputs. Each run writes to the same paths: copy any results you want to keep before rerunning. Deleting and recreating the Job may be needed for another run.
5. After a successful run, retrieve `run/adapter` **and** the run configuration, split files, source commit, logs, and evaluation outputs from the PVC. The adapter requires the base model to be loaded. For a final held-out comparison, run `evaluate.py --input /work/splits/test.json --adapter /work/run/adapter --output /work/run/test-results.json` in a compatible GPU environment after development decisions are fixed.

The job installs pinned top-level dependencies at runtime; transitive dependencies and the base-model revision are not pinned. For a reproducible research run, lock the complete environment, pin the base model revision, and record CUDA, GPU, package versions, prompts, and evaluation settings. An opportunistic job can be preempted; persistent checkpoints help, but this example does not automatically resume training.
