"""ממשק שולחן בעברית. הספירה וההמלצה מגיעות מהמודולים, לא מהמסך."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from blackjack_trainer.app import TrainerApp
from blackjack_trainer.core.rules import ACTION_LABELS_HE, OUTCOME_LABELS_HE, RANKS
from blackjack_trainer.manual_entry.parser import ManualEntryError
from blackjack_trainer.round.engine import RoundError
from blackjack_trainer.stats.summary import common_mistakes, history


def _local_time(value: str | None) -> str:
    if not value:
        return "—"
    from datetime import datetime

    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return value
    return parsed.astimezone().strftime("%d/%m/%Y %H:%M")

FONT = ("Noto Sans Hebrew", 12)
FONT_BIG = ("Noto Sans Hebrew", 16, "bold")
BG = "#0f3d2e"
PANEL = "#f4efe4"
INK = "#1c1a16"


class TrainerWindow:
    def __init__(self, app: TrainerApp) -> None:
        self.app = app
        self.root = tk.Tk()
        self.root.title("מאמן בלאקג'ק")
        self.root.geometry("1100x760")
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build()
        self._refresh()

    def run(self) -> None:
        self.root.mainloop()

    def _build(self) -> None:
        self.status = tk.Label(self.root, text="", font=FONT_BIG, bg=BG, fg="white", anchor="e", justify="right")
        self.status.pack(fill="x", padx=16, pady=(12, 4))

        self.count_label = tk.Label(self.root, text="", font=FONT, bg=BG, fg="#f3e6c4", anchor="e", justify="right")
        self.count_label.pack(fill="x", padx=16)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=8)

        table = tk.Frame(body, bg=BG)
        table.pack(side="right", fill="both", expand=True)

        self.dealer_label = tk.Label(table, text="", font=FONT_BIG, bg=BG, fg="white", anchor="e", justify="right")
        self.dealer_label.pack(fill="x", pady=8)
        self.hands_label = tk.Label(table, text="", font=FONT_BIG, bg=BG, fg="white", anchor="e", justify="right")
        self.hands_label.pack(fill="x", pady=8)
        self.advice_label = tk.Label(table, text="", font=FONT, bg=BG, fg="#ffe08a", anchor="e", justify="right")
        self.advice_label.pack(fill="x", pady=4)

        actions = tk.Frame(table, bg=BG)
        actions.pack(fill="x", pady=8)
        self.action_buttons: dict[str, tk.Button] = {}
        for action in ("hit", "stand", "double", "split", "surrender", "insurance", "no_insurance"):
            button = tk.Button(
                actions,
                text=ACTION_LABELS_HE[action],
                font=FONT,
                command=lambda chosen=action: self._act(chosen),
            )
            button.pack(side="right", padx=4)
            self.action_buttons[action] = button

        entry = tk.Frame(table, bg=BG)
        entry.pack(fill="x", pady=8)
        self.rank_var = tk.StringVar()
        self.rank_entry = tk.Entry(entry, textvariable=self.rank_var, font=FONT, width=8, justify="center")
        self.rank_entry.pack(side="right", padx=4)
        self.rank_entry.bind("<Return>", lambda _event: self._submit_rank())
        tk.Button(entry, text="הקלד קלף", font=FONT, command=self._submit_rank).pack(side="right", padx=4)
        ranks = tk.Frame(table, bg=BG)
        ranks.pack(fill="x")
        for rank in RANKS:
            tk.Button(ranks, text=rank, width=3, font=FONT, command=lambda value=rank: self._submit_rank(value)).pack(
                side="right", padx=2, pady=2
            )

        count_row = tk.Frame(table, bg=BG)
        count_row.pack(fill="x", pady=8)
        self.count_var = tk.StringVar()
        tk.Entry(count_row, textvariable=self.count_var, font=FONT, width=8, justify="center").pack(side="right", padx=4)
        tk.Button(count_row, text="בדוק ספירה", font=FONT, command=self._check_count).pack(side="right", padx=4)
        tk.Button(count_row, text="סבב חדש", font=FONT, command=self._new_round).pack(side="right", padx=4)
        tk.Button(count_row, text="סיום סשן", font=FONT, command=self._end_session).pack(side="right", padx=4)
        tk.Button(count_row, text="סטטיסטיקה", font=FONT, command=self._show_stats).pack(side="right", padx=4)

        side = tk.Frame(body, bg=PANEL, width=280)
        side.pack(side="left", fill="y", padx=(0, 12))
        tk.Label(side, text="קלפים שיצאו", font=FONT_BIG, bg=PANEL, fg=INK, anchor="e").pack(fill="x", padx=8, pady=8)
        self.dealt = ttk.Treeview(side, columns=("dealt", "left"), show="tree headings", height=13)
        self.dealt.heading("#0", text="דרגה")
        self.dealt.heading("dealt", text="יצאו")
        self.dealt.heading("left", text="נשארו")
        self.dealt.column("#0", width=70, anchor="center")
        self.dealt.column("dealt", width=70, anchor="center")
        self.dealt.column("left", width=70, anchor="center")
        self.dealt.pack(padx=8, pady=4)

        setup = tk.LabelFrame(self.root, text="סשן", font=FONT, bg=BG, fg="white", labelanchor="ne")
        setup.pack(fill="x", padx=16, pady=(0, 12))
        self.mode_var = tk.StringVar(value="simulation")
        tk.Radiobutton(
            setup, text="סימולציה מלאה", variable=self.mode_var, value="simulation", font=FONT, bg=BG, fg="white", selectcolor=BG
        ).pack(side="right", padx=8)
        tk.Radiobutton(
            setup, text="הקלדה ידנית", variable=self.mode_var, value="manual", font=FONT, bg=BG, fg="white", selectcolor=BG
        ).pack(side="right", padx=8)
        self.advice_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            setup,
            text="הצג המלצה לפני הבחירה",
            variable=self.advice_var,
            font=FONT,
            bg=BG,
            fg="white",
            selectcolor=BG,
        ).pack(side="right", padx=8)
        tk.Button(setup, text="סשן חדש", font=FONT, command=self._start_session).pack(side="right", padx=8, pady=6)
        tk.Button(setup, text="המשך סשן", font=FONT, command=self._continue_session).pack(side="right", padx=8, pady=6)

        self.error = tk.Label(self.root, text="", font=FONT, bg=BG, fg="#ffd0d0", anchor="e", justify="right")
        self.error.pack(fill="x", padx=16, pady=(0, 8))

    def _start_session(self) -> None:
        self.app.start_session(self.mode_var.get(), self.advice_var.get())
        self.app.start_round()
        self.error.config(text="")
        self._refresh()

    def _continue_session(self) -> None:
        if not self.app.continue_session():
            self.error.config(text="אין סשן פתוח להמשך")
            return
        self.mode_var.set(self.app.entry_mode)
        self.advice_var.set(self.app.show_advice_before_choice)
        self.app.start_round()
        self.error.config(text="")
        self._refresh()

    def _new_round(self) -> None:
        try:
            self.app.start_round()
            self.error.config(text="")
        except RoundError as exc:
            self.error.config(text=str(exc))
        self._refresh()

    def _act(self, action: str) -> None:
        try:
            self.app.submit_action(action)
            self.error.config(text="")
        except RoundError as exc:
            self.error.config(text=str(exc))
        self._refresh()

    def _submit_rank(self, rank: str | None = None) -> None:
        raw = rank if rank is not None else self.rank_var.get()
        try:
            self.app.submit_typed(raw)
            self.rank_var.set("")
            self.error.config(text="")
        except (ManualEntryError, RoundError) as exc:
            self.error.config(text=str(exc))
        self._refresh()

    def _check_count(self) -> None:
        try:
            message = self.app.submit_count_guess(self.count_var.get())
            self.error.config(text=message)
        except RoundError as exc:
            self.error.config(text=str(exc))
        self._refresh()

    def _end_session(self) -> None:
        self.app.end_session()
        self.error.config(text="הסשן נשמר")
        self._refresh()

    def _show_stats(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("סטטיסטיקה")
        window.geometry("820x520")
        window.configure(bg=PANEL)
        frame = tk.Frame(window, bg=PANEL)
        frame.pack(fill="both", expand=True)

        def add(line: str, big: bool = False) -> None:
            tk.Label(
                frame,
                text=line,
                font=FONT_BIG if big else FONT,
                bg=PANEL,
                fg=INK,
                anchor="e",
                justify="right",
            ).pack(fill="x", padx=16, pady=3)

        add("סטטיסטיקה לאורך זמן", big=True)
        rows = history(self.app.store)
        if not rows:
            add("אין סשנים שמורים")
        for row in rows:
            percent = "אין החלטות" if row["match_percent"] is None else f"{row['match_percent']}%"
            add(
                f"סשן {row['id']}  ·  סבבים {row['rounds_played'] or 0}  ·  "
                f"התאמה {percent}  ·  ניצחונות {row['wins'] or 0}  ·  "
                f"הפסדים {row['losses'] or 0}  ·  תיקו {row['pushes'] or 0}"
            )
            add(f"התחלה: {_local_time(row['started_at'])}")
        add("טעויות נפוצות", big=True)
        mistakes = common_mistakes(self.app.store)
        if not mistakes:
            add("אין טעויות שמורות")
        for row in mistakes[:8]:
            add(f"{row['hand_kind']} מול {row['dealer_upcard']}: {row['misses']}")

    def _refresh(self) -> None:
        snap = self.app.snapshot()
        mode = "סימולציה" if snap["entry_mode"] == "simulation" else "הקלדה ידנית"
        self.status.config(text=f"{snap['message']}  |  {mode}")
        self.count_label.config(
            text=(
                f"ספירה רצה: {snap['running_count']}    "
                f"ספירה אמיתית: {snap['true_count']}    "
                f"קלפים שנשארו: {snap['cards_remaining']}"
            )
        )
        dealer = " ".join(snap["dealer"]) if snap["dealer"] else "—"
        self.dealer_label.config(text=f"דילר: {dealer}")
        hand_lines = []
        for index, hand in enumerate(snap["hands"], start=1):
            cards = " ".join(hand["cards"]) if hand["cards"] else "—"
            total = "" if hand["total"] is None else f"  סכום {hand['total']}"
            outcome = ""
            if hand["outcome"]:
                outcome = f"  {OUTCOME_LABELS_HE.get(hand['outcome'], hand['outcome'])}"
            mark = " ◀" if hand["active"] else ""
            hand_lines.append(f"יד {index}: {cards}{total}{outcome}{mark}")
        self.hands_label.config(text="\n".join(hand_lines) if hand_lines else "שחקן: —")
        if snap["advice"]:
            label = ACTION_LABELS_HE.get(snap["advice"], snap["advice"])
            advice_text = f"המלצה: {label}"
        elif snap["choice_note"]:
            advice_text = snap["choice_note"]
        else:
            advice_text = ""
        self.advice_label.config(text=advice_text)

        legal = set(snap["legal_actions"])
        for action, button in self.action_buttons.items():
            button.config(state="normal" if action in legal else "disabled")

        for item in self.dealt.get_children():
            self.dealt.delete(item)
        for row in snap["dealt_table"]:
            self.dealt.insert("", "end", text=row["rank"], values=(row["dealt"], row["remaining"]))

    def _on_close(self) -> None:
        self.app.close()
        self.root.destroy()
