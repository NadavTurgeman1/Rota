"""סבב אחד בשולחן המדומה. בלי מסך ובלי מסד נתונים."""

from __future__ import annotations

from dataclasses import dataclass, field

from blackjack_trainer.core.cards import Card
from blackjack_trainer.core.hand import hand_kind, hand_value, is_blackjack, is_bust, is_pair
from blackjack_trainer.core.rules import DEFAULT_RULES, TableRules
from blackjack_trainer.counting.hilo import HiLoCounter
from blackjack_trainer.manual_entry.parser import ManualEntryError, accept_typed_card
from blackjack_trainer.shoe.shoe import Shoe, ShoeError
from blackjack_trainer.strategy.advice import recommend, recommend_insurance

DEAL_ORDER = ("player", "dealer_up", "player", "dealer_hole")

RECIPIENT_HE = {
    "player": "הקלף הראשון של השחקן",
    "dealer_up": "הקלף הפתוח של הדילר",
    "dealer_hole": "קלף החור של הדילר",
    "player_hit": "משיכה של השחקן",
    "dealer_hit": "משיכה של הדילר",
}


@dataclass
class HandState:
    cards: list[Card] = field(default_factory=list)
    from_split: bool = False
    bet_units: int = 1
    stood: bool = False
    doubled: bool = False
    surrendered: bool = False
    finished: bool = False
    outcome: str | None = None
    split_aces: bool = False

    @property
    def total(self) -> int:
        return hand_value(self.cards)[0]


@dataclass
class CardEvent:
    rank: str
    suit: str | None
    source: str
    recipient: str
    revealed: bool
    running_count_after: int | None
    hand_index: int | None
    sequence_in_shoe: int


@dataclass
class Decision:
    hand_index: int
    decision_index: int
    player_total: int
    hand_kind: str
    dealer_upcard: str
    recommended_action: str
    chosen_action: str
    matched_strategy: bool
    running_count_before: int


class RoundError(ValueError):
    pass


class RoundEngine:
    def __init__(
        self,
        shoe: Shoe,
        counter: HiLoCounter,
        *,
        entry_mode: str,
        rules: TableRules = DEFAULT_RULES,
    ) -> None:
        if entry_mode not in ("simulation", "manual"):
            raise RoundError("מצב כניסה לא מוכר")
        self.shoe = shoe
        self.counter = counter
        self.entry_mode = entry_mode
        self.rules = rules
        self.phase = "idle"
        self.hands: list[HandState] = []
        self.active_hand = 0
        self.dealer: list[Card] = []
        self.hole_revealed = False
        self.events: list[CardEvent] = []
        self.decisions: list[Decision] = []
        self.insurance_taken: bool | None = None
        self.message = ""
        self._deal_step = 0
        self._pending_recipient: str | None = None
        self._decision_index = 0

    def start(self) -> None:
        if self.phase not in ("idle", "complete"):
            raise RoundError("הסבב הקודם עדיין פתוח")
        self.phase = "dealing"
        self.hands = [HandState()]
        self.active_hand = 0
        self.dealer = []
        self.hole_revealed = False
        self.events = []
        self.decisions = []
        self.insurance_taken = None
        self._deal_step = 0
        self._pending_recipient = None
        self._decision_index = 0
        self.message = ""
        if self.entry_mode == "simulation":
            while self.phase == "dealing":
                self._take_card(self.shoe.deal(), "dealt", DEAL_ORDER[self._deal_step])
        else:
            self._pending_recipient = DEAL_ORDER[0]
            self.message = f"הקלד את {RECIPIENT_HE[self._pending_recipient]}"

    def submit_typed(self, raw: str) -> None:
        if self.entry_mode != "manual":
            raise RoundError("במצב סימולציה הקלפים מחולקים מהנעל")
        if self.phase not in ("dealing", "awaiting_card"):
            raise RoundError("עכשיו לא ממתינים לקלף")
        recipient = self._pending_recipient
        if recipient is None:
            raise RoundError("אין יעד לקלף")
        try:
            card = accept_typed_card(raw, self.shoe)
        except ManualEntryError:
            raise
        except ShoeError as exc:
            raise ManualEntryError(str(exc)) from exc
        self._take_card(card, "typed", recipient)

    def submit_action(self, action: str) -> None:
        if self.phase == "insurance":
            self._resolve_insurance(action)
            return
        if self.phase != "player":
            raise RoundError("עכשיו אין החלטת שחקן")
        legal = self.legal_actions()
        if action not in legal:
            raise RoundError("הפעולה לא חוקית עכשיו")
        hand = self.hands[self.active_hand]
        advice = self.current_advice()
        total, _ = hand_value(hand.cards)
        self.decisions.append(
            Decision(
                hand_index=self.active_hand,
                decision_index=self._decision_index,
                player_total=total,
                hand_kind=hand_kind(hand.cards),
                dealer_upcard=self.dealer[0].rank,
                recommended_action=advice or "",
                chosen_action=action,
                matched_strategy=action == advice,
                running_count_before=self.counter.running,
            )
        )
        self._decision_index += 1
        if action == "stand":
            hand.stood = True
            hand.finished = True
            self._advance_hand()
        elif action == "surrender":
            hand.surrendered = True
            hand.finished = True
            hand.outcome = "surrender"
            self._advance_hand()
        elif action == "hit":
            self._request_card("player_hit")
        elif action == "double":
            hand.doubled = True
            hand.bet_units = 2
            self._request_card("player_hit")
        elif action == "split":
            self._split()

    def legal_actions(self) -> list[str]:
        if self.phase == "insurance":
            return ["insurance", "no_insurance"]
        if self.phase != "player":
            return []
        hand = self.hands[self.active_hand]
        actions = ["hit", "stand"]
        first_decision = len(hand.cards) == 2 and not hand.from_split
        if first_decision:
            actions.append("double")
        if (
            first_decision
            and is_pair(hand.cards)
            and len(self.hands) == 1
        ):
            actions.append("split")
        if (
            self.rules.late_surrender
            and first_decision
            and not hand.from_split
        ):
            actions.append("surrender")
        return actions

    def current_advice(self) -> str | None:
        if self.phase == "insurance":
            return recommend_insurance()
        if self.phase != "player":
            return None
        hand = self.hands[self.active_hand]
        legal = self.legal_actions()
        return recommend(
            hand.cards,
            self.dealer[0].rank,
            can_double="double" in legal,
            can_split="split" in legal,
            can_surrender="surrender" in legal,
        )

    def dealer_visible(self) -> list[str]:
        if not self.dealer:
            return []
        shown = [self.dealer[0].label()]
        if len(self.dealer) > 1:
            if self.hole_revealed:
                shown.extend(card.label() for card in self.dealer[1:])
            else:
                shown.append("סגור")
        return shown

    def _take_card(self, card: Card, source: str, recipient: str) -> None:
        hand_index = None
        revealed = recipient != "dealer_hole"
        if recipient == "player":
            self.hands[0].cards.append(card)
            hand_index = 0
        elif recipient == "dealer_up":
            self.dealer.append(card)
        elif recipient == "dealer_hole":
            self.dealer.append(card)
            revealed = False
        elif recipient == "player_hit":
            self.hands[self.active_hand].cards.append(card)
            hand_index = self.active_hand
        elif recipient == "dealer_hit":
            self.dealer.append(card)
        else:
            raise RoundError("יעד קלף לא מוכר")

        count_after = None
        if revealed:
            count_after = self.counter.observe(card.rank)
        self.events.append(
            CardEvent(
                rank=card.rank,
                suit=card.suit,
                source=source,
                recipient=recipient,
                revealed=revealed,
                running_count_after=count_after,
                hand_index=hand_index,
                sequence_in_shoe=self.shoe.cards_dealt,
            )
        )
        self._after_card(recipient)

    def _after_card(self, recipient: str) -> None:
        if self.phase == "dealing":
            self._deal_step += 1
            if self._deal_step < len(DEAL_ORDER):
                if self.entry_mode == "manual":
                    self._pending_recipient = DEAL_ORDER[self._deal_step]
                    self.message = f"הקלד את {RECIPIENT_HE[self._pending_recipient]}"
                return
            self._pending_recipient = None
            self._after_initial_deal()
            return

        if recipient == "player_hit":
            hand = self.hands[self.active_hand]
            if hand.doubled or is_bust(hand.cards) or hand.total == 21 or hand.split_aces:
                hand.finished = True
                if is_bust(hand.cards):
                    hand.outcome = "loss"
                self._advance_hand()
            else:
                self.phase = "player"
                self._pending_recipient = None
                self.message = "בחר פעולה"
            return

        if recipient == "dealer_hit":
            self._continue_dealer()

    def _after_initial_deal(self) -> None:
        if self.dealer[0].rank == "A":
            self.phase = "insurance"
            self.message = "הדילר מראה אס. ביטוח?"
            return
        self._after_insurance()

    def _resolve_insurance(self, action: str) -> None:
        if action not in ("insurance", "no_insurance"):
            raise RoundError("צריך לבחור ביטוח או בלי ביטוח")
        advice = recommend_insurance()
        self.decisions.append(
            Decision(
                hand_index=0,
                decision_index=self._decision_index,
                player_total=hand_value(self.hands[0].cards)[0],
                hand_kind=hand_kind(self.hands[0].cards),
                dealer_upcard=self.dealer[0].rank,
                recommended_action=advice,
                chosen_action=action,
                matched_strategy=action == advice,
                running_count_before=self.counter.running,
            )
        )
        self._decision_index += 1
        self.insurance_taken = action == "insurance"
        self._after_insurance()

    def _after_insurance(self) -> None:
        dealer_up = self.dealer[0]
        player_bj = is_blackjack(self.hands[0].cards)
        peeked = dealer_up.rank == "A" or dealer_up.is_ten_value
        dealer_bj = peeked and is_blackjack(self.dealer)
        if dealer_bj or player_bj:
            self._reveal_hole()
            self._settle()
            return
        if self.hands[0].total == 21:
            self.hands[0].finished = True
            self.hands[0].stood = True
            self._start_dealer()
            return
        self.phase = "player"
        self.message = "בחר פעולה"

    def _request_card(self, recipient: str) -> None:
        if self.entry_mode == "simulation":
            self.phase = "awaiting_card"
            self._take_card(self.shoe.deal(), "dealt", recipient)
            return
        self.phase = "awaiting_card"
        self._pending_recipient = recipient
        self.message = f"הקלד את {RECIPIENT_HE[recipient]}"

    def _split(self) -> None:
        original = self.hands[0]
        first, second = original.cards
        aces = first.rank == "A"
        self.hands = [
            HandState(cards=[first], from_split=True, split_aces=aces),
            HandState(cards=[second], from_split=True, split_aces=aces),
        ]
        self.active_hand = 0
        self._request_card("player_hit")

    def _advance_hand(self) -> None:
        # אחרי פיצול אסים, היד השנייה מקבלת קלף אחד ואז נעצרת.
        next_index = self.active_hand + 1
        if next_index < len(self.hands):
            self.active_hand = next_index
            hand = self.hands[self.active_hand]
            if len(hand.cards) == 1:
                self._request_card("player_hit")
                return
            self.phase = "player"
            self.message = "בחר פעולה"
            return
        self._start_dealer()

    def _start_dealer(self) -> None:
        self._reveal_hole()
        live = [
            hand
            for hand in self.hands
            if not hand.surrendered and not is_bust(hand.cards)
        ]
        if not live:
            self._settle()
            return
        self._continue_dealer()

    def _continue_dealer(self) -> None:
        while self._dealer_should_hit():
            if self.entry_mode == "manual":
                self.phase = "awaiting_card"
                self._pending_recipient = "dealer_hit"
                self.message = f"הקלד את {RECIPIENT_HE['dealer_hit']}"
                return
            self._take_card(self.shoe.deal(), "dealt", "dealer_hit")
            # _take_card קורא שוב ל־_continue_dealer. יוצאים כדי לא לכפול.
            return
        self._settle()

    def _dealer_should_hit(self) -> bool:
        total, soft = hand_value(self.dealer)
        if total < 17:
            return True
        if total == 17 and soft and self.rules.dealer_hits_soft_17:
            return True
        return False

    def _reveal_hole(self) -> None:
        if self.hole_revealed or len(self.dealer) < 2:
            return
        self.hole_revealed = True
        hole = self.dealer[1]
        count_after = self.counter.observe(hole.rank)
        for event in self.events:
            if event.recipient == "dealer_hole" and not event.revealed:
                event.revealed = True
                event.running_count_after = count_after
                break

    def _settle(self) -> None:
        dealer_total, _ = hand_value(self.dealer)
        dealer_bj = is_blackjack(self.dealer)
        dealer_bust = dealer_total > 21
        for hand in self.hands:
            if hand.surrendered:
                hand.outcome = "surrender"
                hand.finished = True
                continue
            if is_bust(hand.cards):
                hand.outcome = "loss"
                hand.finished = True
                continue
            player_bj = is_blackjack(hand.cards, hand.from_split)
            if player_bj and dealer_bj:
                hand.outcome = "push"
            elif player_bj:
                hand.outcome = "blackjack"
            elif dealer_bj:
                hand.outcome = "loss"
            elif dealer_bust or hand.total > dealer_total:
                hand.outcome = "win"
            elif hand.total < dealer_total:
                hand.outcome = "loss"
            else:
                hand.outcome = "push"
            hand.finished = True
        self.phase = "complete"
        self._pending_recipient = None
        self.message = "הסבב הסתיים"

    @property
    def pending_recipient(self) -> str | None:
        return self._pending_recipient
