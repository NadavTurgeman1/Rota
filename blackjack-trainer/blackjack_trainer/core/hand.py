"""יד: סכום, רכות, בלאקג'ק, זוג ופסילה."""

from blackjack_trainer.core.cards import Card


def hand_value(cards: list[Card]) -> tuple[int, bool]:
    """מחזיר (סכום, האם היד רכה). יד רכה היא יד שבה אס אחד נספר כ־11."""
    total = 0
    aces = 0
    for card in cards:
        if card.rank == "A":
            aces += 1
            total += 11
        else:
            total += card.value
    soft_aces = aces
    while total > 21 and soft_aces:
        total -= 10
        soft_aces -= 1
    is_soft = soft_aces > 0 and total <= 21
    return total, is_soft


def is_blackjack(cards: list[Card], from_split: bool = False) -> bool:
    if from_split or len(cards) != 2:
        return False
    total, _ = hand_value(cards)
    return total == 21


def is_pair(cards: list[Card]) -> bool:
    return len(cards) == 2 and cards[0].rank == cards[1].rank


def is_bust(cards: list[Card]) -> bool:
    total, _ = hand_value(cards)
    return total > 21


def hand_kind(cards: list[Card]) -> str:
    if is_pair(cards):
        return "pair"
    _, soft = hand_value(cards)
    if soft:
        return "soft"
    return "hard"
