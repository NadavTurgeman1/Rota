"""חוקי השולחן של הגרסה הראשונה. מקום אחד לכל הקבועים."""

from dataclasses import dataclass

RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("♠", "♥", "♦", "♣")

RANK_VALUE = {
    "A": 11,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "10": 10,
    "J": 10,
    "Q": 10,
    "K": 10,
}

HI_LO = {
    "2": 1,
    "3": 1,
    "4": 1,
    "5": 1,
    "6": 1,
    "7": 0,
    "8": 0,
    "9": 0,
    "10": -1,
    "J": -1,
    "Q": -1,
    "K": -1,
    "A": -1,
}

COPIES_PER_RANK_PER_DECK = 4


@dataclass(frozen=True)
class TableRules:
    name: str = "6 חפיסות, דילר עומד על 17 רך"
    deck_count: int = 6
    dealer_hits_soft_17: bool = False
    double_after_split: bool = False
    late_surrender: bool = True
    penetration_percent: int = 75

    @property
    def shoe_size(self) -> int:
        return self.deck_count * 52

    @property
    def copies_per_rank(self) -> int:
        return self.deck_count * COPIES_PER_RANK_PER_DECK

    @property
    def cut_card_at(self) -> int:
        """מספר הקלפים שאחריהם הנעל מתערבבת בין סבבים."""
        return (self.shoe_size * self.penetration_percent) // 100


DEFAULT_RULES = TableRules()

ACTIONS = (
    "hit",
    "stand",
    "double",
    "split",
    "surrender",
    "insurance",
    "no_insurance",
)

ACTION_LABELS_HE = {
    "hit": "משיכה",
    "stand": "עמידה",
    "double": "הכפלה",
    "split": "פיצול",
    "surrender": "כניעה",
    "insurance": "ביטוח",
    "no_insurance": "בלי ביטוח",
}

OUTCOMES = ("win", "loss", "push", "blackjack", "surrender")

OUTCOME_LABELS_HE = {
    "win": "ניצחון",
    "loss": "הפסד",
    "push": "תיקו",
    "blackjack": "בלאקג'ק",
    "surrender": "כניעה",
}
