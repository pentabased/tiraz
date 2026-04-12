"""
tiraz daemon entry point

run with: python -m tiraz.daemon
or: just run
"""

import logging
import sys

from tiraz.server import run_server


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    certfile = "certs/cert.pem"
    keyfile = "certs/key.pem"
    host = "localhost"
    port = 4433

    print(f"tiraz starting on https://{host}:{port}")
    print("  wheel endpoint: /wheel")
    print("  press ctrl-c to stop")

    try:
        run_server(
            certfile=certfile,
            keyfile=keyfile,
            host=host,
            port=port,
        )
    except KeyboardInterrupt:
        print("\ntiraz stopped")
        sys.exit(0)


if __name__ == "__main__":
    main()
