import sqlite3 as sql
from config import DB_PATH


def init_db():
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS stocks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    trade_mode TEXT NOT NULL,
                    buy_or_sell TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    price REAL NOT NULL,
                    broker TEXT NOT NULL DEFAULT 'Zerodha',
                    taxes REAL NOT NULL
                );
            """)
            conn.commit()
            print("Database initialized successfully.")
    except sql.Error as e:
        print(f"Database error during initialization: {e}")


def save_trade_to_db(
    date: str,
    ticker: str,
    trade_mode: str,
    buy_or_sell: str,
    quantity: int,
    price: float,
    broker: str,
    taxes: float,
):
    clean_date = str(date).strip()
    clean_ticker = str(ticker).strip().upper()
    clean_mode = str(trade_mode).strip().capitalize()
    clean_side = str(buy_or_sell).strip().capitalize()
    clean_broker = str(broker).strip() or "Zerodha"

    with sql.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        if clean_mode == "Intraday":
            cursor.execute(
                """
                SELECT id, quantity, price, taxes FROM stocks
                WHERE date = ?
                  AND UPPER(TRIM(ticker)) = ?
                  AND UPPER(TRIM(trade_mode)) = 'INTRADAY'
                  AND UPPER(TRIM(buy_or_sell)) = ?
                  AND UPPER(TRIM(broker)) = ?
                """,
                (clean_date, clean_ticker, clean_side.upper(), clean_broker.upper()),
            )
            existing_trade = cursor.fetchone()
            if existing_trade:
                row_id, old_qty, old_price, old_taxes = existing_trade
                new_qty = old_qty + quantity
                new_price = ((old_qty * old_price) + (quantity * price)) / new_qty
                new_taxes = old_taxes + taxes

                cursor.execute(
                    """
                    UPDATE stocks
                    SET quantity = ?, price = ?, taxes = ?
                    WHERE id = ?
                    """,
                    (new_qty, new_price, new_taxes, row_id),
                )
                conn.commit()
                return

        cursor.execute(
            """
            INSERT INTO stocks (date, ticker, trade_mode, buy_or_sell, quantity, price, broker, taxes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_date,
                clean_ticker,
                clean_mode,
                clean_side,
                quantity,
                price,
                clean_broker,
                taxes,
            ),
        )
        conn.commit()


def fetch_all_trades():
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM stocks ORDER BY date ASC, id ASC")
            return cursor.fetchall()
    except sql.Error as e:
        print(f"Database error while reading - {e}")
        return []


def get_available_quantity(
    ticker: str, trade_mode: str = "Delivery", up_to_date: str | None = None
) -> int:
    """
    Returns net available shares for `ticker` and `trade_mode`.
    When `up_to_date` is provided (YYYY-MM-DD), only trades with date <= up_to_date are counted.
    """
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            if up_to_date:
                cursor.execute(
                    """
                    SELECT buy_or_sell, SUM(quantity)
                    FROM stocks
                    WHERE UPPER(TRIM(ticker)) = UPPER(TRIM(?))
                      AND UPPER(TRIM(trade_mode)) = UPPER(TRIM(?))
                      AND date <= ?
                    GROUP BY buy_or_sell
                    """,
                    (ticker, trade_mode, up_to_date.strip()),
                )
            else:
                cursor.execute(
                    """
                    SELECT buy_or_sell, SUM(quantity)
                    FROM stocks
                    WHERE UPPER(TRIM(ticker)) = UPPER(TRIM(?))
                      AND UPPER(TRIM(trade_mode)) = UPPER(TRIM(?))
                    GROUP BY buy_or_sell
                    """,
                    (ticker, trade_mode),
                )
            rows = cursor.fetchall()

        total_holding = 0
        for buy_or_sell, qty in rows:
            side = str(buy_or_sell).strip().capitalize()
            if side == "Buy":
                total_holding += int(qty)
            elif side == "Sell":
                total_holding -= int(qty)
        return total_holding
    except sql.Error as e:
        print(f"Database error while fetching quantity - {e}")
        return -1


def validate_chronological_sell(
    ticker: str, sell_date: str, sell_qty: int, trade_mode: str = "Delivery"
) -> tuple[bool, str]:
    """
    Simulates chronological buy/sell queue for `ticker` and `trade_mode` including
    the proposed `(sell_date, sell_qty)` sell to ensure:
    1) Enough shares were bought on or before `sell_date` to cover `sell_qty`.
    2) Adding this sell on `sell_date` does not cause any later existing sell to go negative.
    """
    clean_ticker = str(ticker).strip().upper()
    clean_date = str(sell_date).strip()
    clean_mode = str(trade_mode).strip().upper()

    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT date, buy_or_sell, quantity, id
                FROM stocks
                WHERE UPPER(TRIM(ticker)) = ?
                  AND UPPER(TRIM(trade_mode)) = ?
                ORDER BY date ASC, id ASC
                """,
                (clean_ticker, clean_mode),
            )
            rows = cursor.fetchall()
    except sql.Error as e:
        return False, f"Database error during chronological check: {e}"

    events = []
    for r_date, r_side, r_qty, r_id in rows:
        side_norm = str(r_side).strip().capitalize()
        priority = 0 if side_norm == "Buy" else 1
        events.append((str(r_date).strip(), priority, int(r_id), side_norm, int(r_qty)))

    events.append((clean_date, 1, 10**12, "Sell", int(sell_qty)))
    events.sort(key=lambda x: (x[0], x[1], x[2]))

    running_qty = 0
    for ev_date, _prio, _eid, side_norm, qty in events:
        if side_norm == "Buy":
            running_qty += qty
        else:
            if running_qty < qty:
                if ev_date == clean_date:
                    return (
                        False,
                        f"Chronological Error: Only {max(running_qty, 0)} {trade_mode} shares of {clean_ticker} available on or before {clean_date} (tried to sell {sell_qty}).",
                    )
                return (
                    False,
                    f"Chronological Error: Selling {sell_qty} on {clean_date} would leave insufficient shares for an existing sell on {ev_date}.",
                )
            running_qty -= qty

    return True, ""


def validate_delete_trade(trade_id: int) -> tuple[bool, str]:
    """
    Checks whether deleting a Delivery Buy trade would break chronological
    share coverage for subsequent Delivery Sells of the same ticker.
    """
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT ticker, trade_mode, buy_or_sell FROM stocks WHERE id = ?",
                (trade_id,),
            )
            target = cursor.fetchone()
            if not target:
                return True, ""

            t_ticker, t_mode, t_side = target
            if (
                str(t_mode).strip().upper() != "DELIVERY"
                or str(t_side).strip().capitalize() != "Buy"
            ):
                return True, ""

            cursor.execute(
                """
                SELECT id, date, buy_or_sell, quantity
                FROM stocks
                WHERE UPPER(TRIM(ticker)) = UPPER(TRIM(?))
                  AND UPPER(TRIM(trade_mode)) = 'DELIVERY'
                  AND id != ?
                ORDER BY date ASC, id ASC
                """,
                (t_ticker, trade_id),
            )
            remaining = cursor.fetchall()
    except sql.Error as e:
        return False, f"Database error during delete check: {e}"

    running_qty = 0
    for _rid, r_date, r_side, r_qty in remaining:
        if str(r_side).strip().capitalize() == "Buy":
            running_qty += int(r_qty)
        else:
            if running_qty < int(r_qty):
                return (
                    False,
                    f"Cannot delete Buy #{trade_id}: a Delivery sell of {t_ticker} on {r_date} depends on those shares.",
                )
            running_qty -= int(r_qty)

    return True, ""


def delete_trade(trade_id: int):
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM stocks WHERE id = ?", (trade_id,))
            conn.commit()
    except sql.Error as e:
        print(f"Database error while deleting trade - {e}")


def calculate_fifo_pnl(ticker=None):
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            if ticker:
                cursor.execute(
                    """
                    SELECT id, date, ticker, trade_mode, buy_or_sell, quantity, price
                    FROM stocks
                    WHERE UPPER(TRIM(ticker)) = UPPER(TRIM(?))
                      AND UPPER(TRIM(trade_mode)) = 'DELIVERY'
                    ORDER BY date ASC, id ASC
                    """,
                    (ticker,),
                )
            else:
                cursor.execute(
                    """
                    SELECT id, date, ticker, trade_mode, buy_or_sell, quantity, price
                    FROM stocks
                    WHERE UPPER(TRIM(trade_mode)) = 'DELIVERY'
                    ORDER BY date ASC, id ASC
                    """
                )
            trades = cursor.fetchall()
    except sql.Error as e:
        print(f"Database error during FIFO calculation - {e}")
        return []

    open_buys = {}
    realized_trades = []

    for trade in trades:
        trade_id, trade_date, trade_ticker, mode, buy_or_sell, qty, price = trade
        key = (str(trade_ticker).strip().upper(), str(mode).strip().capitalize())
        open_buys.setdefault(key, [])
        action = str(buy_or_sell).strip().capitalize()

        if action == "Buy":
            open_buys[key].append(
                {
                    "id": trade_id,
                    "date": str(trade_date).strip(),
                    "qty": int(qty),
                    "price": float(price),
                }
            )
        elif action == "Sell":
            sell_remaining_qty = int(qty)
            while sell_remaining_qty > 0 and open_buys[key]:
                oldest_buy = open_buys[key][0]
                matched_qty = min(oldest_buy["qty"], sell_remaining_qty)

                realized_trades.append(
                    {
                        "ticker": trade_ticker,
                        "trade_mode": mode,
                        "buy_id": oldest_buy["id"],
                        "sell_id": trade_id,
                        "buy_date": oldest_buy["date"],
                        "sell_date": str(trade_date).strip(),
                        "matched_qty": matched_qty,
                        "buy_price": oldest_buy["price"],
                        "sell_price": float(price),
                        "realized_pnl": (float(price) - oldest_buy["price"]) * matched_qty,
                    }
                )

                oldest_buy["qty"] -= matched_qty
                sell_remaining_qty -= matched_qty
                if oldest_buy["qty"] == 0:
                    open_buys[key].pop(0)

    return realized_trades


def calculate_intraday_summary():
    """
    Matches intraday buys and sells chronologically within each (date, ticker)
    using FIFO lots so multiple fills at different prices stay accurate.
    """
    intraday_profit: float = 0.0
    intraday_loss: float = 0.0
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT date, ticker, buy_or_sell, quantity, price
                FROM stocks
                WHERE UPPER(TRIM(trade_mode)) = 'INTRADAY'
                ORDER BY date ASC, id ASC
            """)
            rows = cursor.fetchall()
    except sql.Error as e:
        print(f"Database error during Intraday P&L calculation - {e}")
        return {"profit": 0.0, "loss": 0.0}

    day_queues = {}
    for trade_date, ticker, action, qty, price in rows:
        key = (str(trade_date).strip(), str(ticker).strip().upper())
        day_queues.setdefault(key, {"buys": [], "sells": []})
        side = str(action).strip().capitalize()
        lot = {"qty": int(qty), "price": float(price)}

        if side == "Buy":
            day_queues[key]["buys"].append(lot)
        elif side == "Sell":
            day_queues[key]["sells"].append(lot)

    for q in day_queues.values():
        buys = q["buys"]
        sells = q["sells"]
        b_idx = 0
        s_idx = 0

        while b_idx < len(buys) and s_idx < len(sells):
            buy_lot = buys[b_idx]
            sell_lot = sells[s_idx]
            matched_qty = min(buy_lot["qty"], sell_lot["qty"])
            if matched_qty > 0:
                realized = (sell_lot["price"] - buy_lot["price"]) * matched_qty
                if realized >= 0:
                    intraday_profit += realized
                else:
                    intraday_loss += realized

            buy_lot["qty"] -= matched_qty
            sell_lot["qty"] -= matched_qty
            if buy_lot["qty"] == 0:
                b_idx += 1
            if sell_lot["qty"] == 0:
                s_idx += 1

    return {"profit": intraday_profit, "loss": intraday_loss}


def get_total_taxes_paid() -> float:
    try:
        with sql.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(SUM(taxes), 0.0) FROM stocks")
            row = cursor.fetchone()[0]
            return float(row) if row else 0.0
    except sql.Error as e:
        print(f"Database error while fetching total taxes - {e}")
        return 0.0
