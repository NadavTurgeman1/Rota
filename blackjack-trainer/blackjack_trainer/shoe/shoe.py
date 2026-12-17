"""נעל מדומה ומעקב אחרי קלפים שכבר יצאו."""

from __future__ import annotations

import random
from collections import Counter

from blackjack_trainer.core.cards import Card
from blackjack_trainer.core.rules import DEFAULT_RULES, RANKS, SUITS, TableRules


class ShoeError(ValueError):
    """קלף שאי אפשר להוציא מהנעל."""


class Shoe:
    def __init__(self, rules: TableRules = DEFAULT_RULES, seed: int | None = None) -> None:
        self.rules = rules
        self._rng = random.Random(seed)
        self._cards: list[Card] = []
        self._next_index = 0
        self.dealt_by_rank: Counter[str] = Counter()
        self.shuffle()

    def shuffle(self) -> None:
        cards = [
            Card(rank, suit)
            for _ in range(self.rules.deck_count)
            for suit in SUITS
            for rank in RANKS
        ]
        self._rng.shuffle(cards)
        self._cards = cards
        self._next_index = 0
        self.dealt_by_rank = Counter()

    @property
    def cards_dealt(self) -> int:
        return sum(self.dealt_by_rank.values())

    @property
    def cards_remaining(self) -> int:
        return self.rules.shoe_size - self.cards_dealt

    def remaining_by_rank(self, rank: str) -> int:
        return self.rules.copies_per_rank - self.dealt_by_rank[rank]

    def needs_shuffle(self) -> bool:
        return self.cards_dealt >= self.rules.cut_card_at

    def deal(self) -> Card:
        """חלוקה אוטומטית מהסדר המעורבב. רק למצב סימולציה."""
        if self._next_index >= len(self._cards):
            raise ShoeError("הנעל ריקה")
        card = self._cards[self._next_index]
        self._next_index += 1
        self._mark_dealt(card.rank)
        return card

    def accept_typed(self, rank: str) -> Card:
        """קלף שהוקלד. מעדכן מלאי בלי לחלק מהסדר המעורבב."""
        if rank not in RANKS:
            raise ShoeError("דרגה לא חוקית")
        if self.remaining_by_rank(rank) <= 0:
            raise ShoeError(f"הדרגה {rank} כבר אזלה בנעל הזו")
        self._mark_dealt(rank)
        return Card(rank, None)

    def rebuild_remaining(self, dealt_ranks: list[str]) -> None:
        """משחזר נעל אחרי פתיחה מחדש: אותן דרגות כבר יצאו, והיתרה מעורבבת."""
        self.shuffle()
        pool = list(self._cards)
        self.dealt_by_rank = Counter()
        for rank in dealt_ranks:
            match_at = next(i for i, card in enumerate(pool) if card.rank == rank)
            pool.pop(match_at)
            self._mark_dealt(rank)
        self._rng.shuffle(pool)
        self._cards = pool
        self._next_index = 0

    def _mark_dealt(self, rank: str) -> None:
        if self.remaining_by_rank(rank) <= 0:
            raise ShoeError(f"הדרגה {rank} כבר אזלה בנעל הזו")
        self.dealt_by_rank[rank] += 1

    def snapshot_counts(self) -> list[dict[str, int | str]]:
        rows = []
        for rank in RANKS:
            dealt = self.dealt_by_rank[rank]
            rows.append(
                {
                    "rank": rank,
                    "dealt": dealt,
                    "remaining": self.rules.copies_per_rank - dealt,
                }
            )
        return rows
