"""Generate comparable base and adapter outputs for human review."""

import argparse
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from common import INTENSITIES, MODEL, STYLES, prompt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input", type=Path, default=Path("training/splits/validation.json")
    )
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU not detected")
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=torch.float16).to(
        "cuda"
    )
    model = PeftModel.from_pretrained(model, str(args.adapter)).eval()
    rows = json.loads(args.input.read_text(encoding="utf-8"))
    results = []
    for row in rows:
        inputs = tokenizer.apply_chat_template(
            prompt(row), tokenize=True, add_generation_prompt=True, return_tensors="pt"
        ).to("cuda")
        outputs = {}
        for name in ("base", "fine_tuned"):
            with torch.inference_mode():
                if name == "base":
                    with model.disable_adapter():
                        tokens = model.generate(
                            inputs,
                            max_new_tokens=256,
                            do_sample=False,
                            pad_token_id=tokenizer.eos_token_id,
                        )
                else:
                    tokens = model.generate(
                        inputs,
                        max_new_tokens=256,
                        do_sample=False,
                        pad_token_id=tokenizer.eos_token_id,
                    )
            text = tokenizer.decode(
                tokens[0, inputs.shape[-1] :], skip_special_tokens=True
            ).strip()
            outputs[name] = {
                "rewrite": text,
                "missing_details": [
                    d for d in row["protected_details"] if d not in text
                ],
            }
        results.append({"example": row, **outputs})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for name in ("base", "fine_tuned"):
        protected = [r for r in results if r["example"]["protected_details"]]
        passed = sum(not r[name]["missing_details"] for r in protected)
        print(
            f"{name}: all protected details present in {passed}/{len(protected)} outputs with protected details; review meaning and style manually"
        )
        for style in STYLES:
            for intensity in INTENSITIES:
                subset = [r for r in results if r["example"]["style"] == style and r["example"]["intensity"] == intensity and r["example"]["protected_details"]]
                if subset:
                    count = sum(not r[name]["missing_details"] for r in subset)
                    print(f"  {style}/{intensity}: {count}/{len(subset)} preserved all protected details")


if __name__ == "__main__":
    main()
