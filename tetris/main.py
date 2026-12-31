"""Entry point for Chrono-Tetris."""

from tetris.app import ChronoTetrisApp


def main() -> None:
    app = ChronoTetrisApp()
    app.run()


if __name__ == "__main__":
    main()
