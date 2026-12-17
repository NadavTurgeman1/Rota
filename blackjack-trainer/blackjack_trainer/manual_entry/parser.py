"""נרמול הקלדת דרגה ובדיקה מול מלאי הנעל."""

from blackjack_trainer.core.cards import Card
from blackjack_trainer.shoe.shoe import Shoe, ShoeError

_ALIASES = {
    "A": "A",
    "1": "A",
    "ACE": "A",
    "T": "10",
    "10": "10",
    "J": "J",
    "Q": "Q",
    "K": "K",
}


class ManualEntryError(ValueError):
    pass


def normalize_rank(raw: str) -> str:
    text = (raw or "").strip().upper()
    if not text:
        raise ManualEntryError("צריך להקליד דרגת קלף")
    if text in _ALIASES:
        return _ALIASES[text]
    if text in {"2", "3", "4", "5", "6", "7", "8", "9"}:
        return text
    raise ManualEntryError("דרגה לא חוקית. אפשר להקליד A, 2 עד 10, J, Q או K")


def accept_typed_card(raw: str, shoe: Shoe) -> Card:
    rank = normalize_rank(raw)
    try:
        return shoe.accept_typed(rank)
    except ShoeError as exc:
        raise ManualEntryError(str(exc)) from exc
