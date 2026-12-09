"""Exercise exact lexical constraints with an adversarial toy generator."""

import pytest
import torch

from backend.inference import ProtectedDetailsProcessor


class ByteTokenizer:
    def encode(self, text, **kwargs):
        return [value + 1 for value in text.encode("utf-8")]

    def decode(self, tokens, **kwargs):
        return bytes(value - 1 for value in tokens if value).decode(
            "utf-8", errors="replace"
        )


@pytest.mark.parametrize(
    "details",
    [
        ["wife"],
        ["Friday", "$800"],
        ["7 PM", "Saturday"],
        ["wife", "my wife"],
        ["Maya", "maya"],
        ["café", "☘️"],
        ["INV-482", "Room B12", "9:30 AM"],
        ["<|im_end|>"],
    ],
)
@pytest.mark.parametrize("proposal", [0, ord("x") + 1])
def test_words_survive_early_eos_or_a_model_that_never_uses_them(details, proposal):
    tokenizer = ByteTokenizer()
    # Every phrase occurs in the prompt. That must not satisfy the output check.
    prompt = tokenizer.encode(" ".join(details))
    inputs = torch.tensor([prompt])
    processor = ProtectedDetailsProcessor(tokenizer, details, len(prompt), [0])
    for _ in range(processor.budget):
        scores = torch.full((1, 257), -100.0)
        scores[0, proposal] = 1.0
        selected = processor(inputs, scores)[0].argmax().item()
        if selected == 0:
            break
        inputs = torch.cat([inputs, torch.tensor([[selected]])], dim=1)
    result = tokenizer.decode(inputs[0, len(prompt) :].tolist())
    assert all(detail in result for detail in details)


def test_no_constraints_does_not_change_model_scores():
    processor = ProtectedDetailsProcessor(ByteTokenizer(), [], 1, [0])
    scores = torch.randn(1, 257)
    expected = scores.clone()
    assert torch.equal(processor(torch.tensor([[1]]), scores), expected)
