"""SQLite מקומי. שאר המודולים לא כותבים SQL."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from blackjack_trainer.core.rules import DEFAULT_RULES, TableRules
from blackjack_trainer.round.engine import CardEvent, Decision, HandState

SCHEMA = """
CREATE TABLE IF NOT EXISTS table_rules (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    deck_count INTEGER NOT NULL,
    dealer_hits_soft_17 INTEGER NOT NULL,
    double_after_split INTEGER NOT NULL,
    late_surrender INTEGER NOT NULL,
    penetration_percent INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    rules_id INTEGER NOT NULL REFERENCES table_rules(id),
    entry_mode TEXT NOT NULL,
    show_advice_before_choice INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS shoes (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    shoe_index INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    cards_dealt INTEGER NOT NULL DEFAULT 0,
    final_running_count INTEGER
);

CREATE TABLE IF NOT EXISTS rounds (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    shoe_id INTEGER NOT NULL REFERENCES shoes(id),
    round_index INTEGER NOT NULL,
    dealer_upcard TEXT,
    dealer_hole_card TEXT,
    dealer_total INTEGER,
    running_count_at_start INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hands (
    id INTEGER PRIMARY KEY,
    round_id INTEGER NOT NULL REFERENCES rounds(id),
    hand_index INTEGER NOT NULL,
    is_split_hand INTEGER NOT NULL,
    final_total INTEGER,
    outcome TEXT,
    bet_units INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS card_events (
    id INTEGER PRIMARY KEY,
    shoe_id INTEGER NOT NULL REFERENCES shoes(id),
    round_id INTEGER NOT NULL REFERENCES rounds(id),
    hand_id INTEGER REFERENCES hands(id),
    sequence_in_shoe INTEGER NOT NULL,
    rank TEXT NOT NULL,
    suit TEXT,
    source TEXT NOT NULL,
    recipient TEXT NOT NULL,
    revealed INTEGER NOT NULL,
    running_count_after INTEGER
);

CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    hand_id INTEGER NOT NULL REFERENCES hands(id),
    decision_index INTEGER NOT NULL,
    player_total INTEGER NOT NULL,
    hand_kind TEXT NOT NULL,
    dealer_upcard TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    chosen_action TEXT NOT NULL,
    matched_strategy INTEGER NOT NULL,
    running_count_before INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS count_checks (
    id INTEGER PRIMARY KEY,
    round_id INTEGER NOT NULL REFERENCES rounds(id),
    player_running_count INTEGER NOT NULL,
    system_running_count INTEGER NOT NULL,
    matched INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS session_stats (
    session_id INTEGER PRIMARY KEY REFERENCES sessions(id),
    rounds_played INTEGER NOT NULL,
    hands_played INTEGER NOT NULL,
    decisions_count INTEGER NOT NULL,
    strategy_match_count INTEGER NOT NULL,
    wins INTEGER NOT NULL,
    losses INTEGER NOT NULL,
    pushes INTEGER NOT NULL,
    blackjacks INTEGER NOT NULL,
    surrenders INTEGER NOT NULL,
    count_checks INTEGER NOT NULL,
    count_matches INTEGER NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.rules_id = self._ensure_rules(DEFAULT_RULES)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def _ensure_rules(self, rules: TableRules) -> int:
        row = self.conn.execute(
            "SELECT id FROM table_rules WHERE name = ?",
            (rules.name,),
        ).fetchone()
        if row:
            return int(row["id"])
        cur = self.conn.execute(
            """
            INSERT INTO table_rules (
                name, deck_count, dealer_hits_soft_17, double_after_split,
                late_surrender, penetration_percent
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                rules.name,
                rules.deck_count,
                int(rules.dealer_hits_soft_17),
                int(rules.double_after_split),
                int(rules.late_surrender),
                rules.penetration_percent,
            ),
        )
        return int(cur.lastrowid)

    def open_session(self) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()

    def start_session(self, entry_mode: str, show_advice_before_choice: bool) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO sessions (started_at, rules_id, entry_mode, show_advice_before_choice)
            VALUES (?, ?, ?, ?)
            """,
            (utc_now(), self.rules_id, entry_mode, int(show_advice_before_choice)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def end_session(self, session_id: int) -> None:
        self.conn.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (utc_now(), session_id),
        )
        self.conn.commit()

    def start_shoe(self, session_id: int, shoe_index: int) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO shoes (session_id, shoe_index, started_at, cards_dealt)
            VALUES (?, ?, ?, 0)
            """,
            (session_id, shoe_index, utc_now()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def finish_shoe(self, shoe_id: int, cards_dealt: int, running_count: int) -> None:
        self.conn.execute(
            """
            UPDATE shoes
            SET ended_at = ?, cards_dealt = ?, final_running_count = ?
            WHERE id = ?
            """,
            (utc_now(), cards_dealt, running_count, shoe_id),
        )
        self.conn.commit()

    def current_shoe(self, session_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            """
            SELECT * FROM shoes
            WHERE session_id = ? AND ended_at IS NULL
            ORDER BY id DESC LIMIT 1
            """,
            (session_id,),
        ).fetchone()

    def shoe_count(self, session_id: int) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM shoes WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return int(row["n"])

    def dealt_ranks(self, shoe_id: int) -> list[str]:
        rows = self.conn.execute(
            "SELECT rank FROM card_events WHERE shoe_id = ? ORDER BY sequence_in_shoe, id",
            (shoe_id,),
        ).fetchall()
        return [row["rank"] for row in rows]

    def revealed_ranks(self, shoe_id: int) -> list[str]:
        rows = self.conn.execute(
            """
            SELECT rank FROM card_events
            WHERE shoe_id = ? AND revealed = 1
            ORDER BY id
            """,
            (shoe_id,),
        ).fetchall()
        return [row["rank"] for row in rows]

    def abandon_open_rounds(self, session_id: int) -> None:
        self.conn.execute(
            "UPDATE rounds SET status = 'abandoned' WHERE session_id = ? AND status = 'open'",
            (session_id,),
        )
        self.conn.commit()

    def next_round_index(self, session_id: int) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(round_index), 0) AS n FROM rounds WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return int(row["n"]) + 1

    def start_round(self, session_id: int, shoe_id: int, round_index: int, running_count: int) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO rounds (
                session_id, shoe_id, round_index, running_count_at_start, status
            ) VALUES (?, ?, ?, ?, 'open')
            """,
            (session_id, shoe_id, round_index, running_count),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def save_round_result(
        self,
        round_id: int,
        shoe_id: int,
        dealer: list,
        hands: list[HandState],
        events: list[CardEvent],
        decisions: list[Decision],
        cards_dealt: int,
    ) -> None:
        hand_ids: dict[int, int] = {}
        for index, hand in enumerate(hands):
            cur = self.conn.execute(
                """
                INSERT INTO hands (
                    round_id, hand_index, is_split_hand, final_total, outcome, bet_units
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    round_id,
                    index,
                    int(hand.from_split),
                    hand.total,
                    hand.outcome,
                    hand.bet_units,
                ),
            )
            hand_ids[index] = int(cur.lastrowid)

        for event in events:
            hand_id = None if event.hand_index is None else hand_ids.get(event.hand_index)
            self.conn.execute(
                """
                INSERT INTO card_events (
                    shoe_id, round_id, hand_id, sequence_in_shoe, rank, suit,
                    source, recipient, revealed, running_count_after
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    shoe_id,
                    round_id,
                    hand_id,
                    event.sequence_in_shoe,
                    event.rank,
                    event.suit,
                    event.source,
                    event.recipient,
                    int(event.revealed),
                    event.running_count_after,
                ),
            )

        for decision in decisions:
            self.conn.execute(
                """
                INSERT INTO decisions (
                    hand_id, decision_index, player_total, hand_kind, dealer_upcard,
                    recommended_action, chosen_action, matched_strategy, running_count_before
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hand_ids[decision.hand_index],
                    decision.decision_index,
                    decision.player_total,
                    decision.hand_kind,
                    decision.dealer_upcard,
                    decision.recommended_action,
                    decision.chosen_action,
                    int(decision.matched_strategy),
                    decision.running_count_before,
                ),
            )

        dealer_total = None
        if dealer:
            from blackjack_trainer.core.hand import hand_value

            dealer_total = hand_value(dealer)[0]
        self.conn.execute(
            """
            UPDATE rounds
            SET dealer_upcard = ?, dealer_hole_card = ?, dealer_total = ?, status = 'closed'
            WHERE id = ?
            """,
            (
                dealer[0].rank if dealer else None,
                dealer[1].rank if len(dealer) > 1 else None,
                dealer_total,
                round_id,
            ),
        )
        self.conn.execute(
            "UPDATE shoes SET cards_dealt = ? WHERE id = ?",
            (cards_dealt, shoe_id),
        )
        self.conn.commit()

    def save_count_check(self, round_id: int, player_count: int, system_count: int) -> None:
        self.conn.execute(
            """
            INSERT INTO count_checks (
                round_id, player_running_count, system_running_count, matched
            ) VALUES (?, ?, ?, ?)
            """,
            (round_id, player_count, system_count, int(player_count == system_count)),
        )
        self.conn.commit()

    def write_session_stats(self, session_id: int, stats: dict) -> None:
        self.conn.execute(
            """
            INSERT INTO session_stats (
                session_id, rounds_played, hands_played, decisions_count,
                strategy_match_count, wins, losses, pushes, blackjacks,
                surrenders, count_checks, count_matches
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                rounds_played = excluded.rounds_played,
                hands_played = excluded.hands_played,
                decisions_count = excluded.decisions_count,
                strategy_match_count = excluded.strategy_match_count,
                wins = excluded.wins,
                losses = excluded.losses,
                pushes = excluded.pushes,
                blackjacks = excluded.blackjacks,
                surrenders = excluded.surrenders,
                count_checks = excluded.count_checks,
                count_matches = excluded.count_matches
            """,
            (
                session_id,
                stats["rounds_played"],
                stats["hands_played"],
                stats["decisions_count"],
                stats["strategy_match_count"],
                stats["wins"],
                stats["losses"],
                stats["pushes"],
                stats["blackjacks"],
                stats["surrenders"],
                stats["count_checks"],
                stats["count_matches"],
            ),
        )
        self.conn.commit()

    def session_stats_row(self, session_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM session_stats WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    def closed_rounds(self, session_id: int | None = None) -> list[sqlite3.Row]:
        if session_id is None:
            return self.conn.execute(
                "SELECT * FROM rounds WHERE status = 'closed' ORDER BY id"
            ).fetchall()
        return self.conn.execute(
            "SELECT * FROM rounds WHERE session_id = ? AND status = 'closed' ORDER BY id",
            (session_id,),
        ).fetchall()

    def hands_for_rounds(self, round_ids: list[int]) -> list[sqlite3.Row]:
        if not round_ids:
            return []
        marks = ",".join("?" for _ in round_ids)
        return self.conn.execute(
            f"SELECT * FROM hands WHERE round_id IN ({marks})",
            round_ids,
        ).fetchall()

    def decisions_for_hands(self, hand_ids: list[int]) -> list[sqlite3.Row]:
        if not hand_ids:
            return []
        marks = ",".join("?" for _ in hand_ids)
        return self.conn.execute(
            f"SELECT * FROM decisions WHERE hand_id IN ({marks})",
            hand_ids,
        ).fetchall()

    def count_checks_for_rounds(self, round_ids: list[int]) -> list[sqlite3.Row]:
        if not round_ids:
            return []
        marks = ",".join("?" for _ in round_ids)
        return self.conn.execute(
            f"SELECT * FROM count_checks WHERE round_id IN ({marks})",
            round_ids,
        ).fetchall()

    def sessions_with_stats(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT sessions.id, sessions.started_at, sessions.ended_at, sessions.entry_mode,
                   session_stats.rounds_played, session_stats.hands_played,
                   session_stats.decisions_count, session_stats.strategy_match_count,
                   session_stats.wins, session_stats.losses, session_stats.pushes,
                   session_stats.blackjacks, session_stats.surrenders,
                   session_stats.count_checks, session_stats.count_matches
            FROM sessions
            LEFT JOIN session_stats ON session_stats.session_id = sessions.id
            ORDER BY sessions.id
            """
        ).fetchall()

    def mistake_rows(self, session_id: int | None = None) -> list[sqlite3.Row]:
        sql = """
            SELECT decisions.hand_kind, decisions.dealer_upcard, COUNT(*) AS misses
            FROM decisions
            JOIN hands ON hands.id = decisions.hand_id
            JOIN rounds ON rounds.id = hands.round_id
            WHERE decisions.matched_strategy = 0 AND rounds.status = 'closed'
        """
        params: tuple = ()
        if session_id is not None:
            sql += " AND rounds.session_id = ?"
            params = (session_id,)
        sql += " GROUP BY decisions.hand_kind, decisions.dealer_upcard ORDER BY misses DESC"
        return self.conn.execute(sql, params).fetchall()
