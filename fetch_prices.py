"""Fetch non-crypto prices and save them to prices.json (run by GitHub Actions)."""
import json
import os
import time
import urllib.parse
import urllib.request

# name shown in the app -> Yahoo Finance symbol
MARKETS = {
    "Nasdaq": "^IXIC",
    "S&P 500": "^GSPC",
    "Gold": "GC=F",
    "EUR/USD": "EURUSD=X",
}

OUT = "prices.json"
KEEP = 400  # max recent candles saved per market
KEEP_DAYS = 1000  # max finished daily closes saved per market


def fetch(symbol, interval="15m", span="5d"):
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(symbol)
        + "?interval=" + interval + "&range=" + span
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    res = data["chart"]["result"][0]
    times = res["timestamp"]
    closes = res["indicators"]["quote"][0]["close"]
    candles = [[t, round(c, 5)] for t, c in zip(times, closes) if c is not None]
    if interval != "1d":
        return candles[-KEEP:]
    # drop today's bar: the day is not finished, so it is not a real close yet
    offset = res.get("meta", {}).get("gmtoffset", 0)
    today = (int(time.time()) + offset) // 86400
    return [c for c in candles if (c[0] + offset) // 86400 < today][-KEEP_DAYS:]


def main():
    old = {}
    if os.path.exists(OUT):
        try:
            with open(OUT) as f:
                old = json.load(f).get("markets", {})
        except Exception:
            old = {}

    markets = {}
    for name, symbol in MARKETS.items():
        try:
            candles = fetch(symbol)
            if not candles:
                raise ValueError("no data")
            markets[name] = {
                "symbol": symbol,
                "last": candles[-1][1],
                "candles": candles,
                "ok": True,
            }
            print("OK  ", name, candles[-1][1])
        except Exception as e:
            print("FAIL", name, e)
            if name in old:
                markets[name] = dict(old[name], ok=False)  # keep old data
        time.sleep(1)

        # daily history, used by the bot's average strategies
        if name not in markets:
            continue
        try:
            daily = fetch(symbol, "1d", "5y")
            if not daily:
                raise ValueError("no data")
            markets[name]["daily"] = daily
            print("OK  ", name, "daily closes:", len(daily))
        except Exception as e:
            print("FAIL", name, "daily", e)
            if "daily" in old.get(name, {}):
                markets[name]["daily"] = old[name]["daily"]
        time.sleep(1)

    with open(OUT, "w") as f:
        json.dump(
            {"updated": int(time.time()), "markets": markets},
            f,
            separators=(",", ":"),
        )


if __name__ == "__main__":
    main()
