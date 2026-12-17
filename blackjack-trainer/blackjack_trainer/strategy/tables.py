"""טבלאות אסטרטגיה בסיסית: 6 חפיסות, S17, בלי DAS, עם כניעה מאוחרת.

עמודות הדילר: 2 3 4 5 6 7 8 9 10 A
H משיכה, S עמידה, D הכפלה ואם אי אפשר משיכה, Ds הכפלה ואם אי אפשר עמידה,
P פיצול, R כניעה ואם אי אפשר משיכה.
"""

DEALER_ORDER = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "A")

HARD = {
    5: "HHHHHHHHHH",
    6: "HHHHHHHHHH",
    7: "HHHHHHHHHH",
    8: "HHHHHHHHHH",
    9: "HDDDDHHHHH",
    10: "DDDDDDDDHH",
    11: "DDDDDDDDDH",
    12: "HHSSSHHHHH",
    13: "SSSSSHHHHH",
    14: "SSSSSHHHHH",
    15: "SSSSSHHHRH",
    16: "SSSSSHHRRR",
    17: "SSSSSSSSSS",
    18: "SSSSSSSSSS",
    19: "SSSSSSSSSS",
    20: "SSSSSSSSSS",
    21: "SSSSSSSSSS",
}

SOFT = {
    13: "HHHDDHHHHH",
    14: "HHHDDHHHHH",
    15: "HHDDDHHHHH",
    16: "HHDDDHHHHH",
    17: "HDDDDHHHHH",
    18: "SDsDsDsDsSSHHH",
    19: "SSSSSSSSSS",
    20: "SSSSSSSSSS",
    21: "SSSSSSSSSS",
}

PAIRS = {
    "A": "PPPPPPPPPP",
    "2": "HHPPPPHHHH",
    "3": "HHPPPPHHHH",
    "4": "HHHHHHHHHH",
    "5": "DDDDDDDDHH",
    "6": "HPPPPHHHHH",
    "7": "PPPPPPHHHH",
    "8": "PPPPPPPPPP",
    "9": "PPPPPSPPSS",
    "10": "SSSSSSSSSS",
    "J": "SSSSSSSSSS",
    "Q": "SSSSSSSSSS",
    "K": "SSSSSSSSSS",
}


def dealer_index(rank: str) -> int:
    if rank in ("J", "Q", "K", "10"):
        return DEALER_ORDER.index("10")
    if rank == "A":
        return DEALER_ORDER.index("A")
    return DEALER_ORDER.index(rank)
