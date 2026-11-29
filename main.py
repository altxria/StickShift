"""Launch the StickShift Battlefield stock match."""

import argparse
import asyncio

from core.browser import IS_BROWSER, bridge
from core.game import Game


async def main() -> None:
    if IS_BROWSER:
        try:
            await Game().run_async()
        except Exception:
            import traceback

            bridge().failed(traceback.format_exc())
            raise
        return
    parser = argparse.ArgumentParser(description="StickShift")
    parser.add_argument("--frames", type=int, help="exit after this many rendered frames (smoke test)")
    args = parser.parse_args()
    if args.frames is not None and args.frames < 1:
        parser.error("--frames must be at least 1")
    await Game().run_async(frame_limit=args.frames)


if __name__ == "__main__":
    asyncio.run(main())
