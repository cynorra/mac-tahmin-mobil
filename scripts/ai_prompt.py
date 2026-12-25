"""Gemini'ye yapıştırılacak haftalık analiz istemini üretir."""
import os
import datetime
from sync_engine import fetch_espn_fixtures_for_dates

HEADER = """You are a football analyst. Analyse every match listed below.
Use up-to-date information (form, injuries, standings). Never invent statistics, injuries or line-ups;
if you are unsure, say less.

Answer with ONLY a JSON array, one object per match:
[{"id": "<copy the id exactly>", "pick": "1" | "X" | "2", "confidence": <integer 0-100>,
  "en": "<2-3 sentences in English>", "tr": "<the same in Turkish>"}]
"1" = home win, "X" = draw, "2" = away win. No betting advice, no odds.

Matches:
"""

def upcoming_matches():
    """Önümüzdeki 8 günün oynanmamış maçları: (id, istem satırı)."""
    matches = []
    for f in fetch_espn_fixtures_for_dates(date_offsets=range(8)):
        if f['status'] != 'SCHEDULED':
            continue
        kickoff = datetime.datetime.fromtimestamp(f['matchTimestamp'], datetime.timezone.utc)
        matches.append((f['id'], f"{f['id']} | {kickoff:%Y-%m-%d %H:%M} UTC | {f['leagueName']} | "
                                 f"{f['homeTeamName']} vs {f['awayTeamName']}"))
    return matches

def main():
    lines = [line for _, line in upcoming_matches()]
    path = os.path.join(os.path.dirname(__file__), "..", "analysis", "prompt.txt")
    with open(path, "w", encoding="utf-8") as out:
        out.write(HEADER + "\n".join(lines) + "\n")
    print(f"{len(lines)} matches -> analysis/prompt.txt")

if __name__ == "__main__":
    main()
