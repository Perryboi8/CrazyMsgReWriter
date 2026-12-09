import json

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
STYLES = ("medieval", "pirate", "irish gangster")
INTENSITIES = ("low", "medium", "high")
SYSTEM = "Rewrite the message in the requested style and intensity. Preserve its meaning and every protected detail exactly. Do not add facts. Return only the rewrite."


def prompt(row):
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps({key: row[key] for key in ("original", "style", "intensity", "protected_details")}, ensure_ascii=False)},
    ]
