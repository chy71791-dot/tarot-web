#!/usr/bin/env python3
"""Daily stock trend reminder agent powered by Claude AI."""

import json
import os
from datetime import datetime

import requests
import yfinance as yf
from anthropic import Anthropic
from anthropic import beta_tool
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
WATCHLIST = [s.strip().upper() for s in os.environ.get("WATCHLIST", "AAPL,MSFT,GOOGL,TSLA,SPY,QQQ,VTI").split(",")]

client = Anthropic()

SYSTEM_PROMPT = """\
You are a professional stock market analyst. Produce a concise daily briefing.

Formatting rules for Telegram Markdown:
- *bold* for stock names and key numbers
- 📈 for gains (>0.5%), 📉 for losses (<-0.5%), ➡️ for flat
- Structure: 1) Market Overview  2) Watchlist Highlights  3) One-line Sentiment
- Keep total length under 3000 characters
- Do NOT use triple backticks or HTML tags\
"""


@beta_tool
def get_market_overview() -> str:
    """Fetch today's performance for major US indices: S&P 500, NASDAQ, Dow Jones, and VIX."""
    indices = {
        "S&P 500": "^GSPC",
        "NASDAQ": "^IXIC",
        "Dow Jones": "^DJI",
        "VIX": "^VIX",
    }
    result = {}
    for name, symbol in indices.items():
        try:
            hist = yf.Ticker(symbol).history(period="2d")
            if len(hist) < 2:
                result[name] = {"note": "insufficient history"}
                continue
            close = float(hist["Close"].iloc[-1])
            prev = float(hist["Close"].iloc[-2])
            result[name] = {
                "value": round(close, 2),
                "change_pct": round((close - prev) / prev * 100, 2),
            }
        except Exception as exc:
            result[name] = {"error": str(exc)}
    return json.dumps(result, indent=2)


@beta_tool
def get_watchlist_data(symbols: str) -> str:
    """Fetch price and 1-day / 5-day performance for specified stock symbols.

    Args:
        symbols: Comma-separated ticker symbols, e.g. "AAPL,MSFT,SPY,QQQ".
    """
    result = {}
    for sym in [s.strip().upper() for s in symbols.split(",") if s.strip()]:
        try:
            hist = yf.Ticker(sym).history(period="5d")
            if hist.empty:
                result[sym] = {"error": "no data returned"}
                continue
            close = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2]) if len(hist) > 1 else close
            week_open = float(hist["Close"].iloc[0])
            result[sym] = {
                "price": round(close, 2),
                "day_change_pct": round((close - prev_close) / prev_close * 100, 2),
                "5day_change_pct": round((close - week_open) / week_open * 100, 2),
            }
        except Exception as exc:
            result[sym] = {"error": str(exc)}
    return json.dumps(result, indent=2)


def send_telegram(text: str) -> None:
    """Send message to Telegram, splitting into chunks if needed."""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    for chunk in [text[i : i + 4000] for i in range(0, len(text), 4000)]:
        r = requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": chunk, "parse_mode": "Markdown"},
            timeout=30,
        )
        r.raise_for_status()


def main() -> None:
    today = datetime.now().strftime("%Y-%m-%d (%A)")
    watchlist_str = ", ".join(WATCHLIST)

    runner = client.beta.messages.tool_runner(
        model="claude-opus-4-7",
        max_tokens=2048,
        tools=[get_market_overview, get_watchlist_data],
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Date: {today}\n"
                    f"My watchlist: {watchlist_str}\n\n"
                    "Please generate my daily stock briefing. "
                    "Call get_market_overview first, then get_watchlist_data for my watchlist."
                ),
            }
        ],
    )

    final_message = None
    for msg in runner:
        final_message = msg

    if final_message is None:
        print("ERROR: Agent returned no response.")
        return

    report = "\n".join(b.text for b in final_message.content if b.type == "text")
    if not report:
        print("ERROR: No text content in final message.")
        return

    print(report)
    print()
    send_telegram(report)
    print("✓ Report sent via Telegram.")


if __name__ == "__main__":
    main()
