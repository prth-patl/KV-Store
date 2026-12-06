"""Entry point for the persistent key-value store CLI."""

import sys


def main() -> None:
    """Read commands from STDIN and write responses to STDOUT."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue

        if line.upper() == "EXIT":
            break

        # Placeholder until we wire up CommandHandler
        print("ERR unknown command", flush=True)


if __name__ == "__main__":
    main()
