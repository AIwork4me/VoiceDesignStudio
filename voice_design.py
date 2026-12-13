"""Start the loopback service or open it in the default browser."""

import argparse

from studio.server import launch, startup

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the default browser and start the service if needed",
    )
    if parser.parse_args().open:
        if not launch():
            raise SystemExit("Unable to open the default browser")
    else:
        startup()
