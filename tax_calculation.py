# Statutory charges and brokerage calculation with detailed line-item breakdown


def calculate_tax_breakdown(
    trade_mode: str,
    buy_or_sell: str,
    quantity: int,
    price: float,
    broker: str = "Zerodha",
    broker_profiles: dict | None = None,
) -> dict:
    """
    Returns an itemized breakdown dictionary of all statutory charges and total tax.
    """
    mode = str(trade_mode).strip().upper()
    side = str(buy_or_sell).strip().upper()
    profiles = broker_profiles or {}
    rates = profiles.get(broker) or profiles.get("Zerodha") or {}

    turnover = float(quantity) * float(price)

    deliv_brok_rate = float(rates.get("delivery_brokerage_rate", 0.0))
    intra_brok_rate = float(rates.get("intraday_brokerage_rate", 0.0003))
    intra_brok_cap = float(rates.get("intraday_brokerage_cap", 20.0))
    deliv_stt_rate = float(rates.get("delivery_stt_rate", 0.001))
    intra_sell_stt_rate = float(rates.get("intraday_sell_stt_rate", 0.00025))
    deliv_buy_stamp_rate = float(rates.get("delivery_buy_stamp_rate", 0.00015))
    intra_buy_stamp_rate = float(rates.get("intraday_buy_stamp_rate", 0.00003))
    exch_rate = float(rates.get("exchange_txn_rate", 0.0000307))
    sebi_rate = float(rates.get("sebi_rate", 0.0000001))
    gst_rate = float(rates.get("gst_rate", 0.18))

    if mode == "DELIVERY":
        brokerage = turnover * deliv_brok_rate
        stt = turnover * deliv_stt_rate if side in ("BUY", "SELL") else 0.0
        stamp = turnover * deliv_buy_stamp_rate if side == "BUY" else 0.0
    else:
        brokerage = turnover * intra_brok_rate
        if intra_brok_cap > 0:
            brokerage = min(brokerage, intra_brok_cap)
        stt = turnover * intra_sell_stt_rate if side == "SELL" else 0.0
        stamp = turnover * intra_buy_stamp_rate if side == "BUY" else 0.0

    exch_txn = turnover * exch_rate
    sebi = turnover * sebi_rate
    gst = (brokerage + exch_txn + sebi) * gst_rate
    total = round(brokerage + stt + stamp + exch_txn + sebi + gst, 2)

    return {
        "turnover": round(turnover, 2),
        "brokerage": round(brokerage, 2),
        "stt": round(stt, 2),
        "stamp_duty": round(stamp, 2),
        "exchange_txn": round(exch_txn, 2),
        "sebi_charges": round(sebi, 2),
        "gst": round(gst, 2),
        "total": total,
    }


def calculate_taxes(
    trade_mode: str,
    buy_or_sell: str,
    quantity: int,
    price: float,
    broker: str = "Zerodha",
    broker_profiles: dict | None = None,
) -> float:
    return calculate_tax_breakdown(
        trade_mode=trade_mode,
        buy_or_sell=buy_or_sell,
        quantity=quantity,
        price=price,
        broker=broker,
        broker_profiles=broker_profiles,
    )["total"]
