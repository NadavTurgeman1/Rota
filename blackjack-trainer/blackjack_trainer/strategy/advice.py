"""פעולה מומלצת ליד הנוכחית, כולל נפילה לפעולה חוקית."""

from blackjack_trainer.core.cards import Card
from blackjack_trainer.core.hand import hand_value, is_pair
from blackjack_trainer.strategy.tables import HARD, PAIRS, SOFT, dealer_index


def recommend(
    cards: list[Card],
    dealer_upcard: str,
    *,
    can_double: bool,
    can_split: bool,
    can_surrender: bool,
) -> str:
    column = dealer_index(dealer_upcard)
    code = _chart_code(cards, column, can_split)
    return _legalize(code, can_double, can_split, can_surrender, cards, dealer_upcard)


def recommend_insurance() -> str:
    """אסטרטגיה בסיסית לא לוקחת ביטוח."""
    return "no_insurance"


def _chart_code(cards: list[Card], column: int, can_split: bool) -> str:
    if can_split and is_pair(cards):
        row = PAIRS[cards[0].rank]
        return _cell(row, column)
    total, soft = hand_value(cards)
    if soft and total >= 13:
        return _cell(SOFT.get(total, "SSSSSSSSSS"), column)
    if total <= 4:
        return "H"
    if total >= 17:
        return "S"
    return _cell(HARD[total], column)


def _cell(row: str, column: int) -> str:
    # Ds הוא שני תווים. מפרקים את השורה לתאים.
    cells: list[str] = []
    i = 0
    while i < len(row):
        if row.startswith("Ds", i):
            cells.append("Ds")
            i += 2
        else:
            cells.append(row[i])
            i += 1
    if len(cells) != 10:
        raise ValueError(f"שורת אסטרטגיה לא תקינה: {row}")
    return cells[column]


def _legalize(
    code: str,
    can_double: bool,
    can_split: bool,
    can_surrender: bool,
    cards: list[Card],
    dealer_upcard: str,
) -> str:
    if code == "P":
        if can_split:
            return "split"
        # בלי פיצול משחקים לפי הסכום.
        total, soft = hand_value(cards)
        column = dealer_index(dealer_upcard)
        if soft:
            code = _cell(SOFT.get(total, "SSSSSSSSSS"), column)
        else:
            code = _cell(HARD.get(total, "H" if total < 12 else "S"), column)
    if code == "R":
        return "surrender" if can_surrender else "hit"
    if code == "D":
        return "double" if can_double else "hit"
    if code == "Ds":
        return "double" if can_double else "stand"
    if code == "S":
        return "stand"
    return "hit"
