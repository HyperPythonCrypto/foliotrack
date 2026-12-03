# Reusable filtering and sorting helpers for Ledger trades and FIFO Realized P&L rows
from datetime import datetime


def _parse_date(date_str: str):
    try:
        return datetime.strptime(str(date_str).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def filter_ledger_trades(
    trades: list,
    ticker_query: str = "",
    trade_mode: str = "All",
    side: str = "All",
    broker: str = "All",
    date_from: str = "",
    date_to: str = "",
) -> list:
    """
    Filters rows returned by fetch_all_trades():
    (id, date, ticker, trade_mode, buy_or_sell, quantity, price, broker, taxes)
    """
    q_ticker = str(ticker_query).strip().upper()
    q_mode = str(trade_mode).strip().upper()
    q_side = str(side).strip().upper()
    q_broker = str(broker).strip().upper()
    d_from = _parse_date(date_from) if str(date_from).strip() else None
    d_to = _parse_date(date_to) if str(date_to).strip() else None

    filtered = []
    for row in trades:
        (
            _tid,
            t_date,
            t_ticker,
            t_mode,
            t_side,
            _qty,
            _price,
            t_broker,
            _taxes,
        ) = row

        if q_ticker and q_ticker not in str(t_ticker).strip().upper():
            continue
        if q_mode and q_mode != "ALL" and str(t_mode).strip().upper() != q_mode:
            continue
        if q_side and q_side != "ALL" and str(t_side).strip().upper() != q_side:
            continue
        if q_broker and q_broker != "ALL" and str(t_broker).strip().upper() != q_broker:
            continue

        parsed_row_date = _parse_date(t_date)
        if d_from and (parsed_row_date is None or parsed_row_date < d_from):
            continue
        if d_to and (parsed_row_date is None or parsed_row_date > d_to):
            continue

        filtered.append(row)

    return filtered


def filter_fifo_trades(
    realized_trades: list,
    ticker_query: str = "",
    pnl_filter: str = "All",
    date_from: str = "",
    date_to: str = "",
) -> list:
    """
    Filters FIFO realized match dictionaries returned by calculate_fifo_pnl().
    Supports ticker substring search, Profit/Loss filter, and sell_date range.
    """
    q_ticker = str(ticker_query).strip().upper()
    q_pnl = str(pnl_filter).strip().upper()
    d_from = _parse_date(date_from) if str(date_from).strip() else None
    d_to = _parse_date(date_to) if str(date_to).strip() else None

    filtered = []
    for item in realized_trades:
        if q_ticker and q_ticker not in str(item.get("ticker", "")).strip().upper():
            continue

        pnl_val = float(item.get("realized_pnl", 0.0))
        if q_pnl == "PROFIT" and pnl_val < 0:
            continue
        if q_pnl == "LOSS" and pnl_val >= 0:
            continue

        sell_date_str = item.get("sell_date", "")
        parsed_sell_date = _parse_date(sell_date_str) if sell_date_str else None
        if d_from and (parsed_sell_date is None or parsed_sell_date < d_from):
            continue
        if d_to and (parsed_sell_date is None or parsed_sell_date > d_to):
            continue

        filtered.append(item)

    return filtered
