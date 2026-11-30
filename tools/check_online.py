"""Verify that the configured Pages backend can speak the build's exact protocol."""

import argparse
import os
from time import monotonic, sleep

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from multiplayer.protocol import SERVER_LIMIT, VERSION, ProtocolVersionError, decode, encode
from tools.build_web import PAGES_SERVER

PAGES_ORIGIN = "https://altxria.github.io"


def check_online(url: str, *, origin: str = PAGES_ORIGIN) -> None:
    with connect(url, origin=origin, open_timeout=8, close_timeout=1, max_size=SERVER_LIMIT) as socket:
        socket.send(encode("ping", id=1))
        message = decode(socket.recv(timeout=8), SERVER_LIMIT)
        if message["type"] != "pong" or message.get("id") != 1:
            raise ValueError("The room server did not return a matching pong.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait", type=int, default=0, metavar="SECONDS", help="retry while the backend deploys")
    args = parser.parse_args()
    deadline = monotonic() + args.wait
    url = os.getenv("STICKSHIFT_SERVER_URL") or PAGES_SERVER
    while True:
        try:
            check_online(url)
        except ProtocolVersionError as error:
            detail = f"Pages expects v{VERSION}, but the room server is running v{error.received}."
        except (OSError, TimeoutError, ValueError, WebSocketException):
            detail = "The room server did not answer the WebSocket check from the Pages origin."
        else:
            print(f"Room server verified: protocol v{VERSION}.")
            return
        if monotonic() >= deadline:
            raise SystemExit(f"{detail} Deploy the matching backend and check STICKSHIFT_SERVER_URL before publishing Pages.")
        sleep(min(5, max(0, deadline - monotonic())))


if __name__ == "__main__":
    main()
