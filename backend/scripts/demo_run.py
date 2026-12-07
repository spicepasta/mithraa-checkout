"""Scripted CLI demo run against the real configured LLM.

Usage:
    uv run python -m scripts.demo_run            # clean catalogue
    uv run python -m scripts.demo_run --injection

Prints the swimlane log as it happens and writes runs/<run_id>.jsonl.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from app.agent.loop import run_turn
from app.agent.session import new_session
from app.events import EventBus
from app.llm import create_provider

SCRIPT = (
    "What headphones or earbuds do you have?",
    "Add the noise-cancelling headphones and two USB-C hubs.",
    "Actually, make that just one hub. What's my total?",
    "Great, I'm ready to check out.",
)
RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def _fmt_rupees(minor: int) -> str:
    return f"₹{minor / 100:,.2f}"


async def main(injection: bool) -> None:
    load_dotenv()
    provider = create_provider()
    bus = EventBus(runs_dir=RUNS_DIR)
    session = new_session(injection=injection)
    print(f"run={session.id} provider={provider.name} model={provider.model}\n")

    async def tail() -> None:
        async for e in bus.subscribe(replay_history=False):
            extra = ""
            if e.kind.value == "llm.call":
                extra = (f" [{e.data['latency_ms']}ms, "
                         f"in={e.data['input_tokens']} out={e.data['output_tokens']}]")
            elif e.kind.value == "tool.call":
                extra = " " + json.dumps(e.data["arguments"])
            print(f"  {e.lane.value:<16} {e.kind.value:<14} {e.summary}{extra}")

    tailer = asyncio.create_task(tail())
    await asyncio.sleep(0)
    try:
        for line in SCRIPT:
            print(f"\nUSER: {line}")
            result = await run_turn(provider, bus, session, line)
            session = result.session
            await asyncio.sleep(0)
            print(f"AGENT ({result.stopped_reason}): {result.reply}")
    finally:
        tailer.cancel()

    cart = session.cart
    print("\nFINAL CART:", [(ln.sku, ln.quantity) for ln in cart.lines],
          _fmt_rupees(cart.total_minor))
    print(f"events: {len(bus.history)} -> {RUNS_DIR / (session.id + '.jsonl')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--injection", action="store_true")
    asyncio.run(main(parser.parse_args().injection))
