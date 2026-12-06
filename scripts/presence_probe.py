# SPDX-License-Identifier: Apache-2.0
"""Probe presence_penalty over one chat server. Not for merge: a throwaway verification script.

Usage: presence_probe.py OUT.json --expect-spec|--expect-plain
"""

from __future__ import annotations

import json
import sys

import requests

PROMPTS = (
    "Repeat the word apple 40 times, separated by spaces.",
    "List 30 fruits. You may repeat names.",
    "Write a short poem where every line starts with the same word.",
)
PRESENCE_PENALTIES = (0.0, 0.5, -0.5)
ENDPOINT = "http://localhost:8000/v1/chat/completions"


def main() -> int:
    expectation = sys.argv[2]
    if expectation not in ("--expect-spec", "--expect-plain"):
        raise SystemExit(
            "usage: presence_probe.py OUT.json --expect-spec|--expect-plain"
        )
    else:
        pass
    answers: dict[str, str] = {}
    speculation: dict[str, object] = {}
    for prompt in PROMPTS:
        for presence_penalty in PRESENCE_PENALTIES:
            response = requests.post(
                ENDPOINT,
                json={
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "max_tokens": 160,
                    "presence_penalty": presence_penalty,
                    "return_spec_tokens_details": True,
                },
                timeout=600,
            )
            response.raise_for_status()
            body = response.json()
            key = f"{presence_penalty} | {prompt}"
            answers[key] = body["choices"][0]["message"]["content"]
            speculation[key] = (body.get("sglext") or {}).get("spec_tokens_details")
    with open(sys.argv[1], "w", encoding="utf-8") as handle:
        json.dump(answers, handle, ensure_ascii=False, indent=1)
    # Kept out of the answers file so a diff of two runs compares text only.
    with open(f"{sys.argv[1]}.spec.json", "w", encoding="utf-8") as handle:
        json.dump(speculation, handle, ensure_ascii=False, indent=1)
    distinct = len({text for text in answers.values()})
    print(f"wrote {sys.argv[1]}: {len(answers)} answers, {distinct} distinct")
    for prompt in PROMPTS:
        neutral = answers[f"0.0 | {prompt}"]
        changed = answers[f"0.5 | {prompt}"] != neutral
        print(f"presence 0.5 changed the answer: {changed}  <- {prompt[:40]}")
    verified = [
        key
        for key, details in speculation.items()
        if isinstance(details, dict) and (details.get("spec_verify_ct") or 0) > 0
    ]
    print(f"answers that went through a verify step: {len(verified)}/{len(answers)}")
    if expectation == "--expect-spec" and len(verified) != len(answers):
        print(
            "FAIL: a draft server answered without verifying, so this run proves nothing"
        )
        return 1
    elif expectation == "--expect-plain" and verified:
        print("FAIL: a plain server reported verify steps")
        return 1
    else:
        pass
    if not any(
        answers[f"0.5 | {prompt}"] != answers[f"0.0 | {prompt}"] for prompt in PROMPTS
    ):
        print("FAIL: no observable output change from presence_penalty")
        return 1
    else:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
