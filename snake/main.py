"""Entry point for Neon Snake: Overdrive."""

from snake.app import SnakeApp


def main() -> None:
    app = SnakeApp()
    app.run()


if __name__ == "__main__":
    main()
