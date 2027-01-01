"""Entry point for Astro-Drift."""

from astro_drift.app import AstroDriftApp


def main() -> None:
    app = AstroDriftApp()
    app.run()


if __name__ == "__main__":
    main()
