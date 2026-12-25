"""Haftalık maç analizlerini Gemini API'den alıp analysis/ai_analysis.json'a yazar."""
import os
import sys
import json
import time
import requests
from ai_prompt import HEADER, upcoming_matches

MODEL = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"
BATCH_SIZE = 10
OUTPUT = os.path.join(os.path.dirname(__file__), "..", "analysis", "ai_analysis.json")

def ask_gemini(key, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}
    for attempt in range(3):
        res = requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=180)
        if res.status_code == 200:
            parts = res.json()["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if res.status_code not in (429, 500, 503) or attempt == 2:
            raise RuntimeError(f"Gemini {res.status_code}: {res.text[:500]}")
        time.sleep(60)

def parse(text, wanted_ids):
    items = json.loads(text[text.index("["):text.rindex("]") + 1])
    valid = []
    for item in items:
        if (isinstance(item, dict) and item.get("id") in wanted_ids
                and item.get("pick") in ("1", "X", "2")
                and isinstance(item.get("confidence"), int)
                and item.get("en") and item.get("tr")):
            valid.append({k: item[k] for k in ("id", "pick", "confidence", "en", "tr")})
    return valid

def main():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY is not set.")
    matches = upcoming_matches()
    if not matches:
        print("No upcoming matches; file left unchanged.")
        return

    analyses = []
    for start in range(0, len(matches), BATCH_SIZE):
        batch = matches[start:start + BATCH_SIZE]
        prompt = HEADER + "\n".join(line for _, line in batch)
        try:
            analyses += parse(ask_gemini(key, prompt), {match_id for match_id, _ in batch})
        except Exception as e:
            print(f"Batch {start // BATCH_SIZE + 1} failed: {e}")

    print(f"{len(analyses)} of {len(matches)} matches analysed.")
    if not analyses:
        sys.exit("No valid analysis; file left unchanged.")
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as out:
        json.dump(analyses, out, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
