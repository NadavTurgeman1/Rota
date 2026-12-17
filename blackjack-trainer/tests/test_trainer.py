import tempfile
import unittest
from pathlib import Path

from blackjack_trainer.app import TrainerApp
from blackjack_trainer.core.cards import Card
from blackjack_trainer.core.hand import hand_value, is_blackjack, is_pair
from blackjack_trainer.counting.hilo import HiLoCounter
from blackjack_trainer.manual_entry.parser import ManualEntryError, normalize_rank
from blackjack_trainer.round.engine import RoundEngine
from blackjack_trainer.shoe.shoe import Shoe, ShoeError
from blackjack_trainer.stats.summary import history, summarize_session
from blackjack_trainer.storage.db import Store
from blackjack_trainer.strategy.advice import recommend


class HandTests(unittest.TestCase):
    def test_soft_and_hard_hands(self):
        soft, is_soft = hand_value([Card("A"), Card("6")])
        self.assertEqual((soft, is_soft), (17, True))
        hard, is_soft = hand_value([Card("A"), Card("6"), Card("10")])
        self.assertEqual((hard, is_soft), (17, False))
        self.assertTrue(is_blackjack([Card("A"), Card("K")]))
        self.assertFalse(is_blackjack([Card("A"), Card("K")], from_split=True))
        self.assertTrue(is_pair([Card("8"), Card("8")]))


class ShoeTests(unittest.TestCase):
    def test_six_decks_and_cut_card(self):
        shoe = Shoe(seed=1)
        self.assertEqual(shoe.rules.shoe_size, 312)
        self.assertEqual(shoe.cards_remaining, 312)
        for _ in range(shoe.rules.cut_card_at):
            shoe.deal()
        self.assertTrue(shoe.needs_shuffle())
        self.assertEqual(shoe.cards_dealt, 234)

    def test_typed_rank_runs_out(self):
        shoe = Shoe(seed=2)
        for _ in range(24):
            shoe.accept_typed("A")
        with self.assertRaises(ShoeError):
            shoe.accept_typed("A")
        self.assertEqual(shoe.remaining_by_rank("A"), 0)
        self.assertEqual(shoe.cards_dealt, 24)


class CountTests(unittest.TestCase):
    def test_hilo_and_reset(self):
        counter = HiLoCounter()
        for rank in ("2", "5", "10", "A", "7"):
            counter.observe(rank)
        self.assertEqual(counter.running, 0)
        counter.observe("6")
        self.assertEqual(counter.running, 1)
        counter.reset()
        self.assertEqual(counter.running, 0)

    def test_hole_card_counts_only_when_revealed(self):
        shoe = Shoe(seed=3)
        counter = HiLoCounter()
        engine = RoundEngine(shoe, counter, entry_mode="manual")
        engine.start()
        engine.submit_typed("2")
        engine.submit_typed("3")
        engine.submit_typed("4")
        before_hole = counter.running
        engine.submit_typed("K")
        self.assertEqual(counter.running, before_hole)
        self.assertFalse(engine.hole_revealed)
        # 2+3+4 = 9, מול 3. ממשיכים עד שהחור נחשף.
        while engine.phase == "player":
            engine.submit_action("stand" if "stand" in engine.legal_actions() else engine.legal_actions()[0])
        self.assertTrue(engine.hole_revealed)
        self.assertEqual(counter.running, before_hole - 1)


class StrategyTests(unittest.TestCase):
    def test_known_hands(self):
        self.assertEqual(
            recommend([Card("10"), Card("6")], "10", can_double=True, can_split=False, can_surrender=True),
            "surrender",
        )
        self.assertEqual(
            recommend([Card("10"), Card("6")], "10", can_double=False, can_split=False, can_surrender=False),
            "hit",
        )
        self.assertEqual(
            recommend([Card("A"), Card("7")], "9", can_double=True, can_split=False, can_surrender=True),
            "hit",
        )
        self.assertEqual(
            recommend([Card("8"), Card("8")], "10", can_double=True, can_split=True, can_surrender=True),
            "split",
        )
        self.assertEqual(
            recommend([Card("5"), Card("6")], "A", can_double=True, can_split=False, can_surrender=True),
            "hit",
        )
        self.assertEqual(
            recommend([Card("6"), Card("5")], "6", can_double=True, can_split=False, can_surrender=True),
            "double",
        )
        self.assertEqual(
            recommend([Card("6"), Card("5")], "6", can_double=False, can_split=False, can_surrender=False),
            "hit",
        )


class ManualEntryTests(unittest.TestCase):
    def test_normalize_and_reject(self):
        self.assertEqual(normalize_rank("a"), "A")
        self.assertEqual(normalize_rank("1"), "A")
        self.assertEqual(normalize_rank("t"), "10")
        with self.assertRaises(ManualEntryError):
            normalize_rank("11")

    def test_manual_round_rejects_bad_card_and_plays(self):
        shoe = Shoe(seed=4)
        counter = HiLoCounter()
        engine = RoundEngine(shoe, counter, entry_mode="manual")
        engine.start()
        with self.assertRaises(ManualEntryError):
            engine.submit_typed("Z")
        self.assertEqual(engine.phase, "dealing")
        for rank in ("10", "6", "9", "8"):
            engine.submit_typed(rank)
        self.assertEqual(engine.phase, "player")
        self.assertEqual(engine.current_advice(), "stand")
        engine.submit_action("stand")
        while engine.phase == "awaiting_card":
            engine.submit_typed("10")
        self.assertEqual(engine.phase, "complete")
        self.assertIn(engine.hands[0].outcome, ("win", "loss", "push"))


class ScriptedRoundTests(unittest.TestCase):
    def _engine(self, ranks):
        shoe = Shoe(seed=1)
        shoe.deal = _dealer(shoe, ranks)  # type: ignore[method-assign]
        counter = HiLoCounter()
        engine = RoundEngine(shoe, counter, entry_mode="simulation")
        engine.start()
        return engine, counter

    def test_blackjack_surrender_and_split(self):
        engine, counter = self._engine(["A", "9", "K", "7"])
        self.assertEqual(engine.phase, "complete")
        self.assertEqual(engine.hands[0].outcome, "blackjack")
        self.assertTrue(engine.hole_revealed)
        self.assertEqual(counter.running, -2)

        engine, _ = self._engine(["10", "10", "6", "7"])
        self.assertEqual(engine.current_advice(), "surrender")
        engine.submit_action("surrender")
        self.assertEqual(engine.hands[0].outcome, "surrender")

        engine, _ = self._engine(["8", "6", "8", "10", "3", "2", "K"])
        engine.submit_action("split")
        engine.submit_action("stand")
        engine.submit_action("stand")
        self.assertEqual(engine.phase, "complete")
        self.assertEqual(len(engine.hands), 2)
        self.assertEqual(engine.dealer_visible()[1:], ["10", "K"])


def _dealer(shoe, ranks):
    queue = list(ranks)

    def deal():
        rank = queue.pop(0)
        shoe._mark_dealt(rank)
        from blackjack_trainer.core.cards import Card

        return Card(rank)

    return deal


class PersistenceTests(unittest.TestCase):
    def test_stats_survive_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trainer.sqlite"
            app = TrainerApp(path, seed=7)
            app.start_session("simulation", True)
            app.start_round()
            guard = 0
            while app.engine and app.engine.phase != "complete" and guard < 20:
                actions = app.engine.legal_actions()
                if "stand" in actions and app.engine.hands[app.engine.active_hand].total >= 17:
                    app.submit_action("stand")
                elif actions:
                    app.submit_action(actions[0] if "hit" in actions and app.engine.hands[0].total < 17 else "stand")
                guard += 1
            self.assertEqual(app.engine.phase, "complete")
            app.submit_count_guess(str(app.counter.running))
            session_id = app.session_id
            app.end_session()
            app.close()

            store = Store(path)
            stats = summarize_session(store, session_id)
            self.assertEqual(stats["rounds_played"], 1)
            self.assertGreaterEqual(stats["decisions_count"], 1)
            self.assertEqual(stats["count_checks"], 1)
            self.assertEqual(stats["count_matches"], 1)
            rows = history(store)
            self.assertEqual(len(rows), 1)
            store.close()


class BoundaryTests(unittest.TestCase):
    def test_no_image_input_paths(self):
        root = Path(__file__).resolve().parents[1] / "blackjack_trainer"
        banned = ("screenshot", "camera", "ocr", "cv2", "pytesseract", "videocapture")
        for path in root.rglob("*.py"):
            text = path.read_text(encoding="utf-8").lower()
            for word in banned:
                self.assertNotIn(word, text, f"{path} contains {word}")


if __name__ == "__main__":
    unittest.main()
