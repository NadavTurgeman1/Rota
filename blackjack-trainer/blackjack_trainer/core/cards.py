"""קלף ודרגה. הצבע נשמר לתצוגה בלבד."""

from dataclasses import dataclass

from blackjack_trainer.core.rules import HI_LO, RANKS, RANK_VALUE


@dataclass(frozen=True)
class Card:
    rank: str
    suit: str | None = None

    def __post_init__(self) -> None:
        if self.rank not in RANKS:
            raise ValueError(f"דרגה לא חוקית: {self.rank}")

    @property
    def value(self) -> int:
        return RANK_VALUE[self.rank]

    @property
    def hi_lo(self) -> int:
        return HI_LO[self.rank]

    @property
    def is_ten_value(self) -> bool:
        return self.value == 10 and self.rank != "A"

    def label(self) -> str:
        if self.suit:
            return f"{self.rank}{self.suit}"
        return self.rank
