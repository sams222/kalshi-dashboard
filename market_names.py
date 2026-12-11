"""Readable names for the Kalshi series codes in our results.

Kalshi's codes (KXBTC15M, KXHIGHMIA, ...) are what the exchange uses internally.
Every chart and table in the dashboard shows the readable name; the code is kept
alongside it so anyone can look the market up on kalshi.com.
"""

# (readable name, group). Groups drive colours and filters in the dashboard.
NAMES: dict[str, tuple[str, str]] = {
    # Crypto, 15-minute up/down markets
    "KXBTC15M": ("Bitcoin up or down, 15 min", "Crypto, 15-minute"),
    "KXETH15M": ("Ethereum up or down, 15 min", "Crypto, 15-minute"),
    "KXSOL15M": ("Solana up or down, 15 min", "Crypto, 15-minute"),
    "KXXRP15M": ("XRP up or down, 15 min", "Crypto, 15-minute"),
    "KXDOGE15M": ("Dogecoin up or down, 15 min", "Crypto, 15-minute"),
    "KXBNB15M": ("BNB up or down, 15 min", "Crypto, 15-minute"),
    "KXHYPE15M": ("Hyperliquid up or down, 15 min", "Crypto, 15-minute"),
    "KXNEAR15M": ("NEAR up or down, 15 min", "Crypto, 15-minute"),
    "KXZEC15M": ("Zcash up or down, 15 min", "Crypto, 15-minute"),
    "KXCRYPTOLEAD15M": ("Crypto leader, 15 min", "Crypto, 15-minute"),
    # Commodities and currencies
    "KXGOLD15M": ("Gold up or down, 15 min", "Commodities and FX"),
    "KXSILVER15M": ("Silver up or down, 15 min", "Commodities and FX"),
    "KXPLATINUM15M": ("Platinum up or down, 15 min", "Commodities and FX"),
    "KXPALLADIUM15M": ("Palladium up or down, 15 min", "Commodities and FX"),
    "KXCOPPER15M": ("Copper up or down, 15 min", "Commodities and FX"),
    "KXWTI15M": ("WTI crude oil up or down, 15 min", "Commodities and FX"),
    "KXBRENT15M": ("Brent crude oil up or down, 15 min", "Commodities and FX"),
    "KXNATGAS15M": ("Natural gas up or down, 15 min", "Commodities and FX"),
    "KXUSDJPY15M": ("US dollar / yen up or down, 15 min", "Commodities and FX"),
    "KXGOLDH": ("Gold price, hourly", "Commodities and FX"),
    "KXBRENTD": ("Brent crude oil price, daily", "Commodities and FX"),
    # Weather
    "KXHIGHNY": ("New York City daily high temperature", "Weather"),
    "KXHIGHCHI": ("Chicago daily high temperature", "Weather"),
    "KXHIGHMIA": ("Miami daily high temperature", "Weather"),
    "KXHIGHLAX": ("Los Angeles daily high temperature", "Weather"),
    "KXHIGHAUS": ("Austin daily high temperature", "Weather"),
    "KXHIGHDEN": ("Denver daily high temperature", "Weather"),
    "KXHIGHTATL": ("Atlanta daily high temperature", "Weather"),
    "KXHIGHTSEA": ("Seattle daily high temperature", "Weather"),
    "KXHIGHTPHX": ("Phoenix daily high temperature", "Weather"),
    "KXHIGHTHOU": ("Houston daily high temperature", "Weather"),
    "KXHIGHTLV": ("Las Vegas daily high temperature", "Weather"),
    "KXHIGHTNOLA": ("New Orleans daily high temperature", "Weather"),
    "KXTEMPNYCHS": ("New York City temperature, hourly", "Weather"),
    "KXTEMPCHIHS": ("Chicago temperature, hourly", "Weather"),
    "KXTEMPMIAH": ("Miami temperature, hourly", "Weather"),
    "KXTEMPLAXHS": ("Los Angeles temperature, hourly", "Weather"),
    "KXRAIN": ("Where will it rain today", "Weather"),
    "KXGTEMP": ("Hottest year on record", "Weather"),
    # Long-dated crypto questions
    "KXBTCY": ("Bitcoin price at the end of 2026", "Crypto, long-dated"),
    "KXBTC2026200": ("Bitcoin above $200k by 2027", "Crypto, long-dated"),
    "KXBTC50VS100": ("Bitcoin: $50k before $100k", "Crypto, long-dated"),
    "KXBTCMAX150": ("When will Bitcoin hit $150k", "Crypto, long-dated"),
    "KXBTCMINMON": ("How low will Bitcoin get this month", "Crypto, long-dated"),
    "KXSOL26500": ("Solana above $500 at the end of 2026", "Crypto, long-dated"),
    "KXSATOSHIBTCYEAR": ("Will Satoshi move any Bitcoin", "Crypto, long-dated"),
    "KXHIGHPHIL": ("Philadelphia daily high temperature", "Weather"),
    "KXHIGHTDAL": ("Dallas daily high temperature", "Weather"),
    "KXHIGHTMIN": ("Minneapolis daily high temperature", "Weather"),
    "KXHIGHTOKC": ("Oklahoma City daily high temperature", "Weather"),
    "KXHIGHTSATX": ("San Antonio daily high temperature", "Weather"),
    "KXHIGHTSFO": ("San Francisco daily high temperature", "Weather"),
    "KXLOWTAUS": ("Austin daily low temperature", "Weather"),
    "KXLOWTCHI": ("Chicago daily low temperature", "Weather"),
    "KXLOWTDEN": ("Denver daily low temperature", "Weather"),
    "KXLOWTEWR": ("Newark daily low temperature", "Weather"),
    "KXLOWTMIA": ("Miami daily low temperature", "Weather"),
    "KXLOWTNYC": ("New York City daily low temperature", "Weather"),
    "KXLOWTOKC": ("Oklahoma City daily low temperature", "Weather"),
    "KXLOWTPHIL": ("Philadelphia daily low temperature", "Weather"),
    "KXLOWTPHX": ("Phoenix daily low temperature", "Weather"),
    "KXRAINWKND": ("Rain this weekend", "Weather"),
    "KXBIGGESTQUAKE": ("Biggest earthquake", "Weather"),
    "KXSILVERH": ("Silver price, hourly", "Commodities and FX"),
    "KXNATGASD": ("Natural gas price, daily", "Commodities and FX"),
    "KXWTIW": ("WTI crude oil price, weekly", "Commodities and FX"),
    "KXTRUMPSAY": ("What will Trump say", "Politics and companies"),
    "KXWORLDNEWSMENTION": ("World news mentions", "Politics and companies"),
    # Politics and companies
    "KXTRUMPAPPROVE": ("Trump approval rating", "Politics and companies"),
    "KXIPOANTHROPIC": ("Anthropic IPO", "Politics and companies"),
}

ALL = "ALL_SERIES"


def name(code: str) -> str:
    if code == ALL:
        return "All markets"
    return NAMES.get(code, (code, "Other"))[0]


def group(code: str) -> str:
    if code == ALL:
        return "All markets"
    return NAMES.get(code, (code, "Other"))[1]
