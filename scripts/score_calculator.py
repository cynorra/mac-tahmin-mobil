from firebase_admin import firestore

REFERRAL_BONUS = 25


def resolve_matches_and_award_points(results):
    """results: {fixtureId: {'result': '1'|'X'|'2', 'kickoff': epoch_seconds}}"""
    if not results:
        print("No completed matches to grade.")
        return

    db = firestore.client()
    pending = db.collection("predictions").where("status", "==", "PENDING").stream()
    gradable = [(p, p.to_dict()) for p in pending]
    gradable = [(p, d) for p, d in gradable if d.get("fixtureId") in results]
    # Seri doğru hesaplansın diye maç saatine göre sırala
    gradable.sort(key=lambda x: results[x[1]["fixtureId"]]["kickoff"])

    batch = db.batch()
    writes = 0
    for pred, data in gradable:
        match = results[data["fixtureId"]]
        created = data.get("createdAt")
        user_ref = db.collection("users").document(data["userId"])

        if not created or created.timestamp() >= match["kickoff"]:
            # Maç başladıktan sonra yapılan tahmin sayılmaz
            batch.update(pred.reference, {"status": "VOID"})
        elif data.get("pick") == match["result"]:
            batch.update(pred.reference, {"status": "WON"})
            batch.set(user_ref, {
                "totalPoints": firestore.Increment(10),
                "currentStreak": firestore.Increment(1)
            }, merge=True)
        else:
            batch.update(pred.reference, {"status": "LOST"})
            batch.set(user_ref, {"currentStreak": 0}, merge=True)

        writes += 2
        if writes >= 400:
            batch.commit()
            batch = db.batch()
            writes = 0

    if writes:
        batch.commit()
    print(f"Graded {len(gradable)} predictions.")


def award_referral_bonuses():
    """Davet linkiyle gelip giriş yapan kullanıcıya bir kez bonus puan verir."""
    db = firestore.client()
    invited = [u for u in db.collection("users").where("referredBy", ">", "").stream()
               if not u.to_dict().get("referralRewarded")]
    if not invited:
        return

    codes = {u.id[:6].upper(): u.id for u in db.collection("users").select([]).stream()}
    for user in invited:
        referrer = codes.get(str(user.to_dict()["referredBy"]).upper())
        if referrer and referrer != user.id:
            user.reference.set({
                "totalPoints": firestore.Increment(REFERRAL_BONUS),
                "referralRewarded": True
            }, merge=True)
            print("Referral bonus awarded.")
