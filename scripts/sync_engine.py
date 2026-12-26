import os
import json
import datetime
import requests

# ESPN public scoreboard leagues (returns full daily & multi-day schedules with team logos and venues)
ESPN_LEAGUES = [
    {'slug': 'uefa.champions', 'code': 'ucl', 'name': 'UEFA Champions League', 'country': 'EU'},
    {'slug': 'uefa.europa', 'code': 'uel', 'name': 'UEFA Europa League', 'country': 'EU'},
    {'slug': 'tur.1', 'code': 'superlig', 'name': 'Trendyol Süper Lig', 'country': 'TR'},
    {'slug': 'eng.1', 'code': 'epl', 'name': 'Premier League', 'country': 'GB'},
    {'slug': 'eng.2', 'code': 'championship', 'name': 'EFL Championship', 'country': 'GB'},
    {'slug': 'esp.1', 'code': 'laliga', 'name': 'La Liga EA Sports', 'country': 'ES'},
    {'slug': 'ger.1', 'code': 'bundesliga', 'name': 'German Bundesliga', 'country': 'DE'},
    {'slug': 'ita.1', 'code': 'seriea', 'name': 'Italian Serie A', 'country': 'IT'},
    {'slug': 'fra.1', 'code': 'ligue1', 'name': 'Ligue 1', 'country': 'FR'},
    {'slug': 'ned.1', 'code': 'eredivisie', 'name': 'Eredivisie', 'country': 'NL'},
    {'slug': 'por.1', 'code': 'primeira', 'name': 'Primeira Liga', 'country': 'PT'},
    {'slug': 'bel.1', 'code': 'proleague', 'name': 'Belgian Pro League', 'country': 'BE'},
    {'slug': 'sco.1', 'code': 'scotprem', 'name': 'Scottish Premiership', 'country': 'SC'},
    {'slug': 'gre.1', 'code': 'greek', 'name': 'Greek Super League', 'country': 'GR'},
    {'slug': 'usa.1', 'code': 'mls', 'name': 'MLS', 'country': 'US'},
    {'slug': 'mex.1', 'code': 'ligamx', 'name': 'Liga MX', 'country': 'MX'},
    {'slug': 'bra.1', 'code': 'brasileirao', 'name': 'Brasileirão', 'country': 'BR'},
    {'slug': 'arg.1', 'code': 'argentina', 'name': 'Liga Argentina', 'country': 'AR'},
    {'slug': 'ksa.1', 'code': 'saudi', 'name': 'Saudi Pro League', 'country': 'SA'},
]

# Fallback TheSportsDB league IDs
SPORTSDB_LEAGUES = {
    '4328': {'code': 'epl', 'name': 'Premier League', 'country': 'GB'},
    '4335': {'code': 'laliga', 'name': 'La Liga EA Sports', 'country': 'ES'},
    '4339': {'code': 'superlig', 'name': 'Trendyol Süper Lig', 'country': 'TR'},
    '4331': {'code': 'bundesliga', 'name': 'German Bundesliga', 'country': 'DE'},
    '4332': {'code': 'seriea', 'name': 'Italian Serie A', 'country': 'IT'}
}

def load_ai_analysis(path=None):
    """analysis/ai_analysis.json (haftalık Gemini çıktısı) -> {fixtureId: alanlar}. Hatalı kayıtlar atlanır."""
    path = path or os.path.join(os.path.dirname(__file__), "..", "analysis", "ai_analysis.json")
    try:
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read()
        # Gemini cevabı kod bloğu veya açıklama ile gelebilir: yalnızca diziyi al
        items = json.loads(text[text.index("["):text.rindex("]") + 1])
    except Exception as e:
        print(f"AI analysis file not used: {e}")
        return {}

    analyses = {}
    for item in items:
        try:
            if item["pick"] not in ("1", "X", "2") or not (item["en"] and item["tr"]):
                raise ValueError("bad pick or empty text")
            analyses[str(item["id"])] = {
                'officialPick': item["pick"],
                'officialConfidence': max(0, min(100, int(item["confidence"]))),
                'aiAnalysis': str(item["en"]),
                'aiAnalysisTr': str(item["tr"])
            }
        except Exception as e:
            print(f"Skipped AI analysis entry: {e}")
    print(f"Loaded {len(analyses)} AI analyses.")
    return analyses

def parse_iso_timestamp(ts_str):
    if not ts_str:
        return int(datetime.datetime.now(datetime.timezone.utc).timestamp()) + 7200
    try:
        clean_ts = ts_str.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(clean_ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return int(dt.timestamp())
    except Exception:
        return int(datetime.datetime.now(datetime.timezone.utc).timestamp()) + 7200

def fetch_espn_fixtures(days_back=3, days_ahead=35):
    """Her lig için ay bazlı sorgu: kış arasındaki ligin ilk maçı da listeye girer."""
    fixtures = []
    seen_ids = set()
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    first = now_utc - datetime.timedelta(days=days_back)
    last = now_utc + datetime.timedelta(days=days_ahead)
    months = sorted({(first + datetime.timedelta(days=i)).strftime("%Y%m") for i in range((last - first).days + 1)})

    for month in months:
        for cfg in ESPN_LEAGUES:
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{cfg['slug']}/scoreboard?limit=300&dates={month}"
            try:
                res = requests.get(url, headers=headers, timeout=15)
                if res.status_code != 200:
                    print(f"ESPN {cfg['slug']} {month}: HTTP {res.status_code}")
                    continue
                events = res.json().get('events') or []
                for ev in events:
                    ev_id = str(ev.get('id') or '')
                    if not ev_id or ev_id in seen_ids:
                        continue

                    comp = (ev.get('competitions') or [{}])[0]
                    competitors = comp.get('competitors') or []
                    if len(competitors) < 2:
                        continue

                    home_comp = next((c for c in competitors if c.get('homeAway') == 'home'), competitors[0])
                    away_comp = next((c for c in competitors if c.get('homeAway') == 'away'), competitors[1])

                    home_team = home_comp.get('team') or {}
                    away_team = away_comp.get('team') or {}

                    home_name = home_team.get('displayName') or home_team.get('name') or 'Home'
                    away_name = away_team.get('displayName') or away_team.get('name') or 'Away'
                    home_logo = home_team.get('logo') or ''
                    away_logo = away_team.get('logo') or ''

                    timestamp = parse_iso_timestamp(ev.get('date'))
                    status_type = (ev.get('status') or {}).get('type') or {}
                    state = status_type.get('state', 'pre')
                    completed = bool(status_type.get('completed', False))

                    if not first.timestamp() <= timestamp <= last.timestamp():
                        continue
                    seen_ids.add(ev_id)
                    venue = (comp.get('venue') or {}).get('fullName') or 'Main Stadium'

                    is_locked = completed or (state != 'pre')
                    result_pick = None
                    if completed:
                        try:
                            h_score = int(home_comp.get('score', 0))
                            a_score = int(away_comp.get('score', 0))
                            result_pick = "1" if h_score > a_score else ("2" if a_score > h_score else "X")
                        except Exception:
                            pass

                    fixture_dict = {
                        'id': f"espn_{ev_id}",
                        'leagueId': cfg['code'],
                        'leagueName': cfg['name'],
                        'countryCode': cfg['country'],
                        'homeTeamName': home_name,
                        'homeTeamLogo': home_logo,
                        'awayTeamName': away_name,
                        'awayTeamLogo': away_logo,
                        'stadiumName': venue,
                        'matchTimestamp': timestamp,
                        'userPick': None,
                        'isLocked': is_locked,
                        'status': 'FINISHED' if completed else ('LIVE' if state == 'in' else 'SCHEDULED'),
                        'result_pick': result_pick,
                    }
                    fixtures.append(fixture_dict)
            except Exception as e:
                print(f"ESPN fetch warning ({cfg['name']} - {month}): {e}")

    fixtures.sort(key=lambda x: x['matchTimestamp'])
    return fixtures

def fetch_fallback_sportsdb_fixtures():
    fixtures = []
    seen_events = set()
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

    for league_id, cfg in SPORTSDB_LEAGUES.items():
        url = f"https://www.thesportsdb.com/api/v1/json/123/eventsnextleague.php?id={league_id}"
        try:
            res = requests.get(url, headers=headers, timeout=12)
            if res.status_code == 200:
                events = res.json().get('events') or []
                for ev in events:
                    ev_id = ev.get('idEvent')
                    if not ev_id or ev_id in seen_events:
                        continue
                    seen_events.add(ev_id)

                    home_name = ev.get('strHomeTeam') or 'Home'
                    away_name = ev.get('strAwayTeam') or 'Away'
                    timestamp = parse_iso_timestamp(ev.get('strTimestamp'))

                    fixture_dict = {
                        'id': f"real_{ev_id}",
                        'leagueId': cfg['code'],
                        'leagueName': cfg['name'],
                        'countryCode': cfg['country'],
                        'homeTeamName': home_name,
                        'homeTeamLogo': ev.get('strHomeTeamBadge') or '',
                        'awayTeamName': away_name,
                        'awayTeamLogo': ev.get('strAwayTeamBadge') or '',
                        'stadiumName': ev.get('strVenue') or 'Main Stadium',
                        'matchTimestamp': timestamp,
                        'userPick': None,
                        'isLocked': False,
                    }
                    fixtures.append(fixture_dict)
        except Exception as e:
            print(f"Failed to fetch fallback league {cfg['name']}: {e}")

    return fixtures

def main():
    # Geçmiş günler de çekilir: son çalışmadan sonra biten maçlar da puanlanabilsin
    all_fixtures = fetch_espn_fixtures()
    results = {
        f['id']: {'result': f['result_pick'], 'kickoff': f['matchTimestamp']}
        for f in all_fixtures if f.get('status') == 'FINISHED' and f.get('result_pick')
    }
    cutoff_past = int(datetime.datetime.now(datetime.timezone.utc).timestamp()) - 6 * 3600
    fixtures = [f for f in all_fixtures if not (f['status'] == 'FINISHED' and f['matchTimestamp'] < cutoff_past)]
    if not fixtures:
        fixtures = fetch_fallback_sportsdb_fixtures()

    analyses = load_ai_analysis()
    for f in fixtures:
        f.update(analyses.get(f['id'], {}))

    # Her ligden en yakın maçlar (Firestore belgesi 1 MB sınırının çok altında kalır)
    by_league = {}
    for f in fixtures:
        by_league.setdefault(f['leagueId'], []).append(f)

    balanced = []
    for lg, items in by_league.items():
        balanced.extend(items[:18 if lg in ('ucl', 'uel') else 10])

    balanced.sort(key=lambda x: x['matchTimestamp'])
    fixtures = balanced
    print(f"Fetched {len(fixtures)} real fixtures from sports API across {len(by_league)} leagues.")

    # Save to local assets for offline/embedded instant seed
    assets_dir = os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets")
    os.makedirs(assets_dir, exist_ok=True)
    assets_path = os.path.join(assets_dir, "fixtures_live.json")
    with open(assets_path, "w", encoding="utf-8") as f:
        json.dump(fixtures, f, ensure_ascii=False, indent=2)
    print(f"Saved real fixtures to assets: {assets_path}")

    # Sync to Firestore if service account configured
    cred_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT")
    local_cred_path = os.path.join(os.path.dirname(__file__), "..", "matchpick-pro-firebase-adminsdk-fbsvc-8e851e5b98.json")

    cred = None
    if cred_json and cred_json.strip():
        from firebase_admin import credentials
        cred = credentials.Certificate(json.loads(cred_json))
    elif os.path.exists(local_cred_path):
        from firebase_admin import credentials
        cred = credentials.Certificate(local_cred_path)

    if cred is not None:
        try:
            import firebase_admin
            from firebase_admin import firestore, messaging
            if not firebase_admin._apps:
                firebase_admin.initialize_app(cred)
            db = firestore.client()

            today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
            bundle_ref = db.collection("daily_bundles").document(today_str)
            bundle_ref.set({
                "date": today_str,
                "fixtures": fixtures,
                "updatedAt": firestore.SERVER_TIMESTAMP
            }, merge=True)
            print(f"Successfully synced {len(fixtures)} real fixtures to Firestore: daily_bundles/{today_str}")

            # Resolve completed predictions via score_calculator
            try:
                from score_calculator import resolve_matches_and_award_points, award_referral_bonuses
                resolve_matches_and_award_points(results)
                award_referral_bonuses()
            except Exception as sc_err:
                print(f"Score calculator note: {sc_err}")

            # Günde en fazla bir bildirim (08:00 UTC sonrası, o gün maç varsa)
            now = datetime.datetime.now(datetime.timezone.utc)
            has_match_today = any(
                datetime.datetime.fromtimestamp(f['matchTimestamp'], datetime.timezone.utc).date() == now.date()
                and f.get('status') == 'SCHEDULED' for f in fixtures)
            already_sent = (bundle_ref.get().to_dict() or {}).get("notifiedAt")
            if now.hour >= 8 and has_match_today and not already_sent:
                try:
                    msg = messaging.Message(
                        data={
                            "title": "MatchPick Live Fixtures",
                            "body": "Today's matches are ready. Make your picks now.",
                            "action": "OPEN_PREDICTIONS"
                        },
                        topic="all_users"
                    )
                    res = messaging.send(msg)
                    bundle_ref.set({"notifiedAt": firestore.SERVER_TIMESTAMP}, merge=True)
                    print(f"FCM Notification sent: {res}")
                except Exception as fcm_err:
                    print(f"FCM Notification skipped: {fcm_err}")

        except Exception as fb_err:
            print(f"Firestore sync warning: {fb_err}")
    else:
        print("Note: FIREBASE_SERVICE_ACCOUNT is empty in environment. Skipped remote Firestore write.")

if __name__ == "__main__":
    main()
