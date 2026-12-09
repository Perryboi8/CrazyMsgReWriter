"""Fine-tune a LoRA adapter; use held-out validation rather than test data."""

import argparse
import json
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

from common import MODEL, prompt


def load(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    return Dataset.from_list(
        [
            {
                "prompt": prompt(row),
                "completion": [{"role": "assistant", "content": row["rewrite"]}],
            }
            for row in rows
        ]
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", type=Path, default=Path("training/splits"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=float, default=3)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA GPU not detected; check the pod GPU request and PyTorch installation"
        )
    print(f"GPU: {torch.cuda.get_device_name(0)}", flush=True)
    config = SFTConfig(
        output_dir=str(args.output / "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        logging_steps=1,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        max_length=512,
        bf16=torch.cuda.is_bf16_supported(),
        fp16=not torch.cuda.is_bf16_supported(),
        report_to="none",
        seed=42,
    )
    adapter = LoraConfig(
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "v_proj"],
    )
    trainer = SFTTrainer(
        model=MODEL,
        args=config,
        train_dataset=load(args.splits / "train.json"),
        eval_dataset=load(args.splits / "validation.json"),
        peft_config=adapter,
    )
    trainer.train()
    trainer.save_model(str(args.output / "adapter"))
    trainer.processing_class.save_pretrained(str(args.output / "adapter"))
    print(f"Adapter saved to {args.output / 'adapter'}")


if __name__ == "__main__":
    main()
