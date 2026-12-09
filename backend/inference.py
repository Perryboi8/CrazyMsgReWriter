"""Load the trained adapter once and generate with the training prompt format."""

import os
from pathlib import Path

from training.common import MODEL, prompt


class RewriteRejected(ValueError):
    pass


class Rewriter:
    def __init__(self):
        self.ready = False
        self.device = None
        self.error = None

    def load(self):
        # Keep downloaded weights inside the ignored project cache by default.
        os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parents[1] / ".cache" / "huggingface"))
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        adapter = Path(os.environ.get(
            "CMR_ADAPTER_PATH", "~/cmr-training-results/run/adapter"
        )).expanduser()
        if not (adapter / "adapter_config.json").is_file() or not (
            adapter / "adapter_model.safetensors"
        ).is_file():
            raise ValueError("Adapter files missing. Set CMR_ADAPTER_PATH to the downloaded adapter directory.")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        if self.device == "cpu":
            torch.set_num_threads(min(4, os.cpu_count() or 1))
        self.tokenizer = AutoTokenizer.from_pretrained(str(adapter), local_files_only=True)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
        )
        self.model = PeftModel.from_pretrained(base, str(adapter)).to(self.device).eval()
        self.ready = True

    def rewrite(self, row):
        import torch

        inputs = self.tokenizer.apply_chat_template(
            prompt(row), tokenize=True, add_generation_prompt=True,
            return_tensors="pt", return_dict=True,
        ).to(self.device)
        length = inputs["input_ids"].shape[-1]
        if length > 384:
            raise RewriteRejected("This message is too long for the demo. Shorten it or reduce the protected phrases.")
        with torch.inference_mode():
            tokens = self.model.generate(
                **inputs, max_new_tokens=128, do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        return self.tokenizer.decode(tokens[0, length:], skip_special_tokens=True).strip()
