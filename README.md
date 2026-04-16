# Binance Futures Testnet Trading Bot

A clean, well-structured Python CLI application for placing orders on the
**Binance USDT-M Futures Testnet**.  
Supports **MARKET**, **LIMIT**, and **STOP_LIMIT** order types with full input
validation, structured logging, and proper error handling.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # package marker
│   ├── client.py            # Binance REST client (signing, HTTP, error handling)
│   ├── orders.py            # order placement logic & OrderResult dataclass
│   ├── validators.py        # input validation helpers
│   └── logging_config.py   # logging setup (file + console handlers)
├── cli.py                   # CLI entry point (argparse)
├── logs/
│   ├── market_order_sample.log
│   └── limit_order_sample.log
├── .env.example             # credential template
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Prerequisites

- Python **3.8+**
- `pip`

### 2 — Get Testnet Credentials

1. Register at <https://testnet.binancefuture.com>
2. Click **API Key** in the top-right → generate a new key pair.
3. Note down your **API Key** and **Secret Key**.

### 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

`requests` is the only runtime dependency — no `python-binance` needed.

### 4 — Configure Credentials

**Option A — `.env` file (recommended)**

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

```
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

**Option B — environment variables**

```bash
export BINANCE_API_KEY=your_testnet_api_key_here
export BINANCE_API_SECRET=your_testnet_api_secret_here
```

**Option C — CLI flags** *(least preferred; key visible in shell history)*

```bash
python cli.py --api-key KEY --api-secret SECRET ...
```

---

## How to Run

### MARKET Order

```bash
# BUY 0.001 BTC at market price
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.01 ETH at market price
python cli.py --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### LIMIT Order

```bash
# SELL 0.001 BTC at $70,000
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

# BUY 0.01 ETH at $3,200
python cli.py --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.01 --price 3200
```

### STOP_LIMIT Order *(bonus order type)*

```bash
# BUY 0.001 BTC with stop trigger at $67,500, limit price $68,000
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_LIMIT \
  --quantity 0.001 \
  --price 68000 \
  --stop-price 67500
```

---

## Sample Output

```
==================================================
  ORDER REQUEST SUMMARY
==================================================
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
==================================================

──────────────────────────────────────────────────
  ORDER PLACED SUCCESSFULLY
──────────────────────────────────────────────────
  Order ID        : 4751823945
  Symbol          : BTCUSDT
  Side            : BUY
  Type            : MARKET
  Status          : FILLED
  Quantity        : 0.001
  Executed Qty    : 0.001
  Avg Fill Price  : 65238.10
  Limit Price     : N/A (market)
  Client Order ID : web_xXkFqLmNpRsTuVwXy
──────────────────────────────────────────────────

✅ Order submitted successfully!
```

---

## Logging

- Log files are written to `logs/trading_bot_YYYYMMDD.log`.
- **File handler** — DEBUG level (full request params, raw responses).
- **Console handler** — INFO level (human-readable progress).
- Sample logs are included in `logs/` for a market order and a limit order.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing credentials | Prints a clear message and exits with code 1 |
| Invalid symbol / side / type | `ValueError` caught; user-friendly message printed |
| Negative / zero quantity or price | Caught by validator before any network call |
| Missing price for LIMIT order | Caught by validator |
| Binance API error (e.g. `-2010 insufficient balance`) | `BinanceAPIError` caught; code + message printed |
| Network timeout / connection failure | `requests` exception wrapped in `BinanceAPIError` |

---

## Assumptions

- All orders are placed on the **USDT-M Futures Testnet** only.
- Position mode is assumed to be **One-Way** (the default); if you have
  enabled Hedge Mode you will need to add a `positionSide` parameter.
- STOP_LIMIT orders use `workingType=MARK_PRICE`; change in `orders.py` if
  you prefer `CONTRACT_PRICE`.
- No dependency on `python-binance`; all REST calls are made with
  the stdlib-friendly `requests` library.
- Time-in-force for LIMIT / STOP_LIMIT defaults to **GTC** (Good Till
  Cancelled).

---

## Running Tests (manual smoke-test)

```bash
# Verify the validators work without network access
python -c "
from bot.validators import validate_all
print(validate_all('btcusdt', 'buy', 'limit', '0.001', '70000'))
"
```

Expected:
```python
{'symbol': 'BTCUSDT', 'side': 'BUY', 'order_type': 'LIMIT',
 'quantity': Decimal('0.001'), 'price': Decimal('70000'), 'stop_price': None}
```
