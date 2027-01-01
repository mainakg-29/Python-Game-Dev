"""Entry point for Crypt Delver."""

from dungeon.app import CryptDelverApp


def main() -> None:
    app = CryptDelverApp()
    app.run()


if __name__ == "__main__":
    main()
