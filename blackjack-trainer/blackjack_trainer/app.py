"""מרכיב את המודולים ומתחיל או ממשיך סשן."""

from __future__ import annotations

from pathlib import Path

from blackjack_trainer.core.rules import DEFAULT_RULES
from blackjack_trainer.counting.hilo import HiLoCounter
from blackjack_trainer.manual_entry.parser import ManualEntryError
from blackjack_trainer.round.engine import RoundEngine, RoundError
from blackjack_trainer.shoe.shoe import Shoe
from blackjack_trainer.stats.summary import summarize_session
from blackjack_trainer.storage.db import Store

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "trainer.sqlite"


class TrainerApp:
    def __init__(self, db_path: Path = DB_PATH, seed: int | None = None) -> None:
        self.store = Store(db_path)
        self.seed = seed
        self.rules = DEFAULT_RULES
        self.session_id: int | None = None
        self.shoe_id: int | None = None
        self.entry_mode = "simulation"
        self.show_advice_before_choice = True
        self.shoe = Shoe(self.rules, seed=seed)
        self.counter = HiLoCounter()
        self.engine: RoundEngine | None = None
        self.round_id: int | None = None
        self.last_advice: str | None = None
        self.last_choice_note = ""

    def close(self) -> None:
        self.store.close()

    def open_session_row(self):
        return self.store.open_session()

    def start_session(self, entry_mode: str, show_advice_before_choice: bool) -> None:
        if self.session_id is not None:
            self.end_session()
        existing = self.store.open_session()
        if existing:
            summarize_session(self.store, int(existing["id"]))
            self.store.end_session(int(existing["id"]))
        self.session_id = self.store.start_session(entry_mode, show_advice_before_choice)
        self.entry_mode = entry_mode
        self.show_advice_before_choice = show_advice_before_choice
        self._new_shoe()
        self.engine = None
        self.round_id = None
        self.last_advice = None
        self.last_choice_note = ""

    def continue_session(self) -> bool:
        row = self.store.open_session()
        if row is None:
            return False
        self.session_id = int(row["id"])
        self.entry_mode = row["entry_mode"]
        self.show_advice_before_choice = bool(row["show_advice_before_choice"])
        self.store.abandon_open_rounds(self.session_id)
        shoe_row = self.store.current_shoe(self.session_id)
        if shoe_row is None:
            self._new_shoe()
        else:
            self.shoe_id = int(shoe_row["id"])
            ranks = self.store.dealt_ranks(self.shoe_id)
            self.shoe = Shoe(self.rules, seed=self.seed)
            if ranks:
                self.shoe.rebuild_remaining(ranks)
            self.counter = HiLoCounter()
            for rank in self.store.revealed_ranks(self.shoe_id):
                self.counter.observe(rank)
            if self.shoe.needs_shuffle():
                self._reshuffle()
        self.engine = None
        self.round_id = None
        return True

    def start_round(self) -> None:
        if self.session_id is None or self.shoe_id is None:
            raise RoundError("אין סשן פתוח")
        if self.engine and self.engine.phase not in ("idle", "complete"):
            raise RoundError("הסבב הנוכחי עדיין פתוח")
        if self.shoe.needs_shuffle():
            self._reshuffle()
        self.engine = RoundEngine(
            self.shoe,
            self.counter,
            entry_mode=self.entry_mode,
            rules=self.rules,
        )
        self.round_id = self.store.start_round(
            self.session_id,
            self.shoe_id,
            self.store.next_round_index(self.session_id),
            self.counter.running,
        )
        self.last_advice = None
        self.last_choice_note = ""
        self.engine.start()
        self._remember_advice()
        self._persist_if_complete()

    def submit_typed(self, raw: str) -> None:
        if self.engine is None:
            raise RoundError("אין סבב פתוח")
        self.engine.submit_typed(raw)
        self._remember_advice()
        self._persist_if_complete()

    def submit_action(self, action: str) -> None:
        if self.engine is None:
            raise RoundError("אין סבב פתוח")
        advice = self.engine.current_advice()
        self.engine.submit_action(action)
        if advice and not self.show_advice_before_choice:
            matched = "תאם" if action == advice else "לא תאם"
            self.last_choice_note = f"ההמלצה הייתה {advice}. הבחירה {matched}."
        self._remember_advice()
        self._persist_if_complete()

    def submit_count_guess(self, raw: str) -> str:
        if self.round_id is None or self.engine is None or self.engine.phase != "complete":
            raise RoundError("אפשר לבדוק ספירה רק בסוף סבב")
        try:
            guess = int(raw.strip())
        except ValueError as exc:
            raise RoundError("הספירה צריכה להיות מספר שלם") from exc
        self.store.save_count_check(self.round_id, guess, self.counter.running)
        if self.session_id is not None:
            summarize_session(self.store, self.session_id)
        if guess == self.counter.running:
            return "הספירה תאמה"
        return f"הספירה במערכת היא {self.counter.running}"

    def end_session(self) -> None:
        if self.session_id is None:
            return
        if self.engine and self.engine.phase not in ("idle", "complete"):
            self.store.abandon_open_rounds(self.session_id)
        summarize_session(self.store, self.session_id)
        if self.shoe_id is not None:
            self.store.finish_shoe(self.shoe_id, self.shoe.cards_dealt, self.counter.running)
        self.store.end_session(self.session_id)
        self.session_id = None
        self.engine = None
        self.round_id = None

    def snapshot(self) -> dict:
        engine = self.engine
        advice = None
        if engine and self.show_advice_before_choice:
            advice = engine.current_advice()
        elif engine and engine.phase == "complete":
            advice = self.last_advice
        hands = []
        if engine:
            for index, hand in enumerate(engine.hands):
                hands.append(
                    {
                        "cards": [card.label() for card in hand.cards],
                        "total": hand.total if hand.cards else None,
                        "outcome": hand.outcome,
                        "active": engine.phase == "player" and index == engine.active_hand,
                    }
                )
        return {
            "session_open": self.session_id is not None,
            "entry_mode": self.entry_mode,
            "phase": engine.phase if engine else "idle",
            "message": engine.message if engine else "פתח סשן כדי להתחיל",
            "dealer": engine.dealer_visible() if engine else [],
            "hands": hands,
            "legal_actions": engine.legal_actions() if engine else [],
            "advice": advice,
            "choice_note": self.last_choice_note,
            "running_count": self.counter.running,
            "true_count": self.counter.true_count(self.shoe.cards_remaining, self.rules.deck_count),
            "cards_remaining": self.shoe.cards_remaining,
            "cards_dealt": self.shoe.cards_dealt,
            "dealt_table": self.shoe.snapshot_counts(),
            "awaiting_card": bool(engine and engine.phase in ("dealing", "awaiting_card") and self.entry_mode == "manual"),
            "pending_recipient": engine.pending_recipient if engine else None,
            "round_complete": bool(engine and engine.phase == "complete"),
        }

    def _new_shoe(self) -> None:
        if self.session_id is None:
            raise RoundError("אין סשן פתוח")
        self.shoe = Shoe(self.rules, seed=self.seed)
        self.counter = HiLoCounter()
        index = self.store.shoe_count(self.session_id) + 1
        self.shoe_id = self.store.start_shoe(self.session_id, index)

    def _reshuffle(self) -> None:
        if self.shoe_id is not None:
            self.store.finish_shoe(self.shoe_id, self.shoe.cards_dealt, self.counter.running)
        self._new_shoe()

    def _remember_advice(self) -> None:
        if self.engine:
            self.last_advice = self.engine.current_advice()

    def _persist_if_complete(self) -> None:
        if self.engine is None or self.engine.phase != "complete":
            return
        if self.round_id is None or self.shoe_id is None or self.session_id is None:
            return
        self.store.save_round_result(
            self.round_id,
            self.shoe_id,
            self.engine.dealer,
            self.engine.hands,
            self.engine.events,
            self.engine.decisions,
            self.shoe.cards_dealt,
        )
        summarize_session(self.store, self.session_id)


# נשמר כדי שהממשק יוכל לתפוס שגיאת הקלדה בנפרד משגיאת סבב.
__all__ = ["TrainerApp", "ManualEntryError", "RoundError", "DB_PATH"]
