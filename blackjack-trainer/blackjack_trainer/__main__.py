from blackjack_trainer.app import TrainerApp
from blackjack_trainer.ui.window import TrainerWindow


def main() -> None:
    app = TrainerApp()
    TrainerWindow(app).run()


if __name__ == "__main__":
    main()
