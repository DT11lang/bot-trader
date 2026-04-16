#!/usr/bin/env python3
"""
Trading Bot CLI — Binance Futures Testnet (USDT-M)

Usage examples:
  # Market BUY
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  # Limit SELL
  python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

  # Stop-Limit BUY (bonus order type)
  python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT \\
                --quantity 0.001 --price 68000 --stop-price 67500

  # Override API credentials inline (not recommended — prefer .env)
  python cli.py --api-key <KEY> --api-secret <SECRET> --symbol ETHUSDT \\
                --side BUY --type MARKET --quantity 0.01
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from pathlib import Path

# Allow running from project root without install
sys.path.insert(0, str(Path(__file__).parent))

from bot.client import BinanceFuturesClient, BinanceAPIError
from bot.logging_config import setup_logging, get_logger
from bot.orders import dispatch_order
from bot.validators import validate_all


# ---------------------------------------------------------------------------
# Bootstrap logging before anything else
# ---------------------------------------------------------------------------
setup_logging(log_dir="logs", log_level="DEBUG")
logger = get_logger("cli")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_env_credentials() -> tuple[str, str]:
    """Try to load API key/secret from environment variables or .env file."""
    # Support a simple .env file (no dependency on python-dotenv)
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

    api_key = os.environ.get("BINANCE_API_KEY", "")
    api_secret = os.environ.get("BINANCE_API_SECRET", "")
    return api_key, api_secret


def _print_request_summary(params: dict) -> None:
    """Pretty-print the order request before sending."""
    print("\n" + "=" * 50)
    print("  ORDER REQUEST SUMMARY")
    print("=" * 50)
    print(f"  Symbol     : {params['symbol']}")
    print(f"  Side       : {params['side']}")
    print(f"  Type       : {params['order_type']}")
    print(f"  Quantity   : {params['quantity']}")
    if params.get("price"):
        print(f"  Price      : {params['price']}")
    if params.get("stop_price"):
        print(f"  Stop Price : {params['stop_price']}")
    print("=" * 50)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent("""\
            Binance Futures Testnet Trading Bot
            ─────────────────────────────────────────
            Place MARKET, LIMIT, or STOP_LIMIT orders on USDT-M Futures Testnet.

            API credentials are read from:
              1. --api-key / --api-secret CLI flags (highest priority)
              2. BINANCE_API_KEY / BINANCE_API_SECRET environment variables
              3. A .env file in the current directory
        """),
        epilog=textwrap.dedent("""\
            Examples:
              python cli.py --symbol BTCUSDT --side BUY  --type MARKET     --quantity 0.001
              python cli.py --symbol BTCUSDT --side SELL --type LIMIT       --quantity 0.001 --price 70000
              python cli.py --symbol BTCUSDT --side BUY  --type STOP_LIMIT  --quantity 0.001 --price 68000 --stop-price 67500
        """),
    )

    # Credentials (optional — fall back to env vars)
    creds = parser.add_argument_group("API credentials (optional if set via .env / env vars)")
    creds.add_argument("--api-key",    metavar="KEY",    help="Binance API key")
    creds.add_argument("--api-secret", metavar="SECRET", help="Binance API secret")

    # Order parameters
    order = parser.add_argument_group("Order parameters (required)")
    order.add_argument("--symbol",     required=True,  metavar="SYM",  help="Trading pair, e.g. BTCUSDT")
    order.add_argument("--side",       required=True,  metavar="SIDE", help="BUY or SELL")
    order.add_argument("--type",       required=True,  metavar="TYPE", dest="order_type",
                       help="MARKET | LIMIT | STOP_LIMIT")
    order.add_argument("--quantity",   required=True,  metavar="QTY",  help="Order quantity")
    order.add_argument("--price",      metavar="PRICE",                help="Limit price (required for LIMIT / STOP_LIMIT)")
    order.add_argument("--stop-price", metavar="STOP",  dest="stop_price",
                       help="Stop trigger price (required for STOP_LIMIT)")

    return parser


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    # ── Credentials ──────────────────────────────────────────────────────────
    env_key, env_secret = _load_env_credentials()
    api_key    = args.api_key    or env_key
    api_secret = args.api_secret or env_secret

    if not api_key or not api_secret:
        print(
            "\n[ERROR] API credentials not found.\n"
            "Provide them via --api-key / --api-secret flags,\n"
            "or set BINANCE_API_KEY and BINANCE_API_SECRET in your environment / .env file.\n"
        )
        logger.error("Missing API credentials — aborting.")
        return 1

    # ── Input validation ──────────────────────────────────────────────────────
    try:
        validated = validate_all(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        print(f"\n[VALIDATION ERROR] {exc}\n")
        logger.warning("Validation failed: %s", exc)
        return 1

    _print_request_summary(validated)

    # ── Create client ─────────────────────────────────────────────────────────
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except ValueError as exc:
        print(f"\n[CONFIG ERROR] {exc}\n")
        logger.error("Client initialisation failed: %s", exc)
        return 1

    # ── Place order ───────────────────────────────────────────────────────────
    logger.info(
        "Dispatching order — symbol=%s side=%s type=%s qty=%s",
        validated["symbol"], validated["side"],
        validated["order_type"], validated["quantity"],
    )
    try:
        result = dispatch_order(
            client=client,
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["order_type"],
            quantity=validated["quantity"],
            price=validated.get("price"),
            stop_price=validated.get("stop_price"),
        )
    except BinanceAPIError as exc:
        print(f"\n[API ERROR] {exc}\n")
        logger.error("API error: %s", exc)
        return 1
    except ValueError as exc:
        print(f"\n[ORDER ERROR] {exc}\n")
        logger.error("Order error: %s", exc)
        return 1
    except Exception as exc:
        print(f"\n[UNEXPECTED ERROR] {exc}\n")
        logger.exception("Unexpected error placing order")
        return 1

    # ── Output result ─────────────────────────────────────────────────────────
    print(result.display())
    print("\n✅ Order submitted successfully!\n")
    logger.info("CLI completed successfully — orderId=%s", result.order_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
