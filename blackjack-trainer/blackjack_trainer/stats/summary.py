"""סיכומי שחקן מתוך הנתונים השמורים."""

from blackjack_trainer.storage.db import Store


def summarize_session(store: Store, session_id: int) -> dict:
    rounds = store.closed_rounds(session_id)
    round_ids = [int(row["id"]) for row in rounds]
    hands = store.hands_for_rounds(round_ids)
    hand_ids = [int(row["id"]) for row in hands]
    decisions = store.decisions_for_hands(hand_ids)
    checks = store.count_checks_for_rounds(round_ids)
    outcomes = [row["outcome"] for row in hands]
    stats = {
        "rounds_played": len(rounds),
        "hands_played": len(hands),
        "decisions_count": len(decisions),
        "strategy_match_count": sum(int(row["matched_strategy"]) for row in decisions),
        "wins": outcomes.count("win"),
        "losses": outcomes.count("loss"),
        "pushes": outcomes.count("push"),
        "blackjacks": outcomes.count("blackjack"),
        "surrenders": outcomes.count("surrender"),
        "count_checks": len(checks),
        "count_matches": sum(int(row["matched"]) for row in checks),
    }
    store.write_session_stats(session_id, stats)
    return stats


def match_percent(stats: dict) -> float | None:
    if not stats["decisions_count"]:
        return None
    return round(100 * stats["strategy_match_count"] / stats["decisions_count"], 1)


def history(store: Store) -> list[dict]:
    rows = []
    for row in store.sessions_with_stats():
        item = dict(row)
        decisions = item.get("decisions_count") or 0
        matches = item.get("strategy_match_count") or 0
        item["match_percent"] = None if not decisions else round(100 * matches / decisions, 1)
        rows.append(item)
    return rows


def common_mistakes(store: Store, session_id: int | None = None) -> list[dict]:
    return [dict(row) for row in store.mistake_rows(session_id)]
