#!/usr/bin/env python3
"""CLI: ask.py "prompt" page.png [page2.png ...] [--max-tokens N] [--logprobs K]  -> JSON on stdout."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import client
ap = argparse.ArgumentParser()
ap.add_argument("prompt"); ap.add_argument("images", nargs="*")
ap.add_argument("--max-tokens", type=int, default=2048); ap.add_argument("--logprobs", type=int, default=0)
a = ap.parse_args()
r = client.ask(a.prompt, a.images, max_tokens=a.max_tokens, logprobs=a.logprobs)
if not a.logprobs: r.pop("logprobs", None)
print(json.dumps(r, ensure_ascii=False))
