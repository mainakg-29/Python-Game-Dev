"""Entry point for Gravity Flip Runner."""

from gravity_runner.app import GravityRunnerApp


def main() -> None:
    app = GravityRunnerApp()
    app.run()


if __name__ == "__main__":
    main()
