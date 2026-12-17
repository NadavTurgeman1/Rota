"""ספירת Hi-Lo רצה. קלף נספר רק כשהוא נחשף."""

from blackjack_trainer.core.rules import HI_LO, RANKS


class HiLoCounter:
    def __init__(self) -> None:
        self.running = 0
        self.seen = 0

    def reset(self) -> None:
        self.running = 0
        self.seen = 0

    def observe(self, rank: str) -> int:
        if rank not in RANKS:
            raise ValueError(f"דרגה לא חוקית: {rank}")
        self.running += HI_LO[rank]
        self.seen += 1
        return self.running

    def true_count(self, cards_remaining: int, deck_count: int) -> float:
        """מדד לימוד אופציונלי. התצוגה הראשית נשארת הספירה הרצה."""
        decks_left = max(cards_remaining / 52, 0.25)
        return round(self.running / decks_left, 2)
