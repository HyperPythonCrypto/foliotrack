import csv
import json
import sqlite3 as sql
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk

from config import (
    BODY_SIZE,
    BUTTON_HEIGHT,
    ELEMENT_HEIGHT,
    ELEMENT_WIDTH,
    FONT_FAMILY,
    INPUT_FRAME_WIDTH,
    STATUS_WRAP_LENGTH,
    TITLE_SIZE,
)
from database import (
    delete_trade,
    fetch_all_trades,
    get_available_quantity,
    save_trade_to_db,
    validate_chronological_sell,
    validate_delete_trade,
)
from filter_logic import filter_ledger_trades
from tax_calculation import calculate_tax_breakdown
from tax_settings import DEFAULT_BROKER_CONFIGS


def create_ledger_tab(
    parent_frame, master_refresh_callback, get_broker_profiles=None
):
    """
    Creates the Active Ledger tab with:
    - Left: Trade Entry Form + Live Itemized Tax Breakdown card
    - Right: Filter Bar + CSV/JSON Export + Scrollable Trade History Ledger
    """
    parent_frame.columnconfigure(0, weight=0)
    parent_frame.columnconfigure(1, weight=1)
    parent_frame.rowconfigure(0, weight=1)

    TITLE_FONT = ctk.CTkFont(family=FONT_FAMILY, size=TITLE_SIZE, weight="bold")
    BODY_FONT = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="normal")
    BUTTON_FONT = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="bold")
    SMALL_FONT = ctk.CTkFont(family=FONT_FAMILY, size=12, weight="normal")
    SMALL_BOLD = ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold")
    STATUS_FONT = ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold")

    def _profiles():
        return (
            get_broker_profiles()
            if callable(get_broker_profiles)
            else {k: dict(v) for k, v in DEFAULT_BROKER_CONFIGS.items()}
        )

    # Left Panel (Scrollable so Tax Breakdown + Form always fit cleanly)
    input_frame = ctk.CTkScrollableFrame(parent_frame, width=INPUT_FRAME_WIDTH)
    input_frame.grid(row=0, column=0, padx=15, pady=10, sticky="nsew")
    input_frame.columnconfigure(0, weight=1)

    form_title = ctk.CTkLabel(input_frame, text="Log New Trade", font=TITLE_FONT)
    form_title.grid(row=0, column=0, padx=12, pady=(8, 4))

    ticker = ctk.CTkEntry(
        input_frame,
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        placeholder_text="Ticker",
        border_color="#000000",
        border_width=2,
        font=BODY_FONT,
    )
    ticker.grid(row=1, column=0, padx=12, pady=3, sticky="ew")

    date = ctk.CTkEntry(
        input_frame,
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        placeholder_text="YYYY-MM-DD",
        border_color="#000000",
        border_width=2,
        font=BODY_FONT,
    )
    date.grid(row=2, column=0, padx=12, pady=3, sticky="ew")
    date.insert(0, datetime.now().strftime("%Y-%m-%d"))

    trade_mode = ctk.CTkOptionMenu(
        input_frame,
        values=["Intraday", "Delivery"],
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        font=BODY_FONT,
    )
    trade_mode.grid(row=3, column=0, padx=12, pady=3, sticky="ew")
    trade_mode.set("Intraday")

    buy_or_sell = ctk.CTkOptionMenu(
        input_frame,
        values=["Buy", "Sell"],
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        font=BODY_FONT,
    )
    buy_or_sell.grid(row=4, column=0, padx=12, pady=3, sticky="ew")
    buy_or_sell.set("Buy")

    quantity = ctk.CTkEntry(
        input_frame,
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        placeholder_text="Quantity",
        border_color="#000000",
        border_width=2,
        font=BODY_FONT,
    )
    quantity.grid(row=5, column=0, padx=12, pady=3, sticky="ew")

    price = ctk.CTkEntry(
        input_frame,
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        placeholder_text="Price per share (₹)",
        border_color="#000000",
        border_width=2,
        font=BODY_FONT,
    )
    price.grid(row=6, column=0, padx=12, pady=3, sticky="ew")

    broker_names = list(_profiles().keys()) or ["Zerodha", "Sharekhan"]
    broker_selection = ctk.CTkOptionMenu(
        input_frame,
        values=broker_names,
        width=ELEMENT_WIDTH,
        height=ELEMENT_HEIGHT,
        font=BODY_FONT,
    )
    broker_selection.grid(row=7, column=0, padx=12, pady=3, sticky="ew")
    broker_selection.set(broker_names[0])

    # Status Label (row=8) & Submit Button (row=9)
    status_label = ctk.CTkLabel(
        input_frame,
        width=ELEMENT_WIDTH,
        wraplength=STATUS_WRAP_LENGTH,
        font=STATUS_FONT,
        justify="left",
        text="",
    )
    status_label.grid(row=8, column=0, padx=12, pady=(4, 2), sticky="ew")

    # Tax Breakdown Card (row=10)
    breakdown_card = ctk.CTkFrame(
        input_frame, corner_radius=8, fg_color=("gray88", "gray20")
    )
    breakdown_card.grid(row=10, column=0, padx=12, pady=(6, 10), sticky="ew")
    breakdown_card.columnconfigure(0, weight=1)
    breakdown_card.columnconfigure(1, weight=0)

    ctk.CTkLabel(
        breakdown_card, text="Estimated Tax Breakdown", font=SMALL_BOLD, anchor="w"
    ).grid(row=0, column=0, columnspan=2, padx=8, pady=(6, 2), sticky="ew")

    breakdown_fields = [
        ("turnover", "Turnover"),
        ("brokerage", "Brokerage"),
        ("stt", "STT"),
        ("stamp_duty", "Stamp Duty"),
        ("exchange_txn", "Exchange Txn"),
        ("sebi_charges", "SEBI Charges"),
        ("gst", "GST (18%)"),
        ("total", "Total Taxes"),
    ]
    breakdown_labels = {}
    for idx, (key, label) in enumerate(breakdown_fields, start=1):
        font_use = SMALL_BOLD if key == "total" else SMALL_FONT
        ctk.CTkLabel(breakdown_card, text=label, font=font_use, anchor="w").grid(
            row=idx, column=0, padx=8, pady=1, sticky="w"
        )
        val_lbl = ctk.CTkLabel(
            breakdown_card,
            text="₹0.00",
            font=font_use,
            text_color="#D97706" if key == "total" else ("gray20", "gray85"),
            anchor="e",
        )
        val_lbl.grid(row=idx, column=1, padx=8, pady=1, sticky="e")
        breakdown_labels[key] = val_lbl

    def update_tax_preview(_event=None):
        try:
            qty_val = int(quantity.get().strip())
            price_val = float(price.get().strip())
            if qty_val <= 0 or price_val <= 0:
                raise ValueError
        except ValueError:
            for lbl in breakdown_labels.values():
                lbl.configure(text="₹0.00")
            return

        bd = calculate_tax_breakdown(
            trade_mode=trade_mode.get().strip(),
            buy_or_sell=buy_or_sell.get().strip(),
            quantity=qty_val,
            price=price_val,
            broker=broker_selection.get().strip(),
            broker_profiles=_profiles(),
        )
        for key, lbl in breakdown_labels.items():
            lbl.configure(text=f"₹{bd[key]:,.2f}")

    quantity.bind("<KeyRelease>", update_tax_preview)
    price.bind("<KeyRelease>", update_tax_preview)
    trade_mode.configure(command=lambda _v: update_tax_preview())
    buy_or_sell.configure(command=lambda _v: update_tax_preview())
    broker_selection.configure(command=lambda _v: update_tax_preview())

    # Right Container: Filter/Export Toolbar + Scrollable Ledger
    right_panel = ctk.CTkFrame(parent_frame, fg_color="transparent")
    right_panel.grid(row=0, column=1, padx=(0, 15), pady=10, sticky="nsew")
    right_panel.columnconfigure(0, weight=1)
    right_panel.rowconfigure(1, weight=1)

    filter_bar = ctk.CTkFrame(right_panel, corner_radius=8)
    filter_bar.grid(row=0, column=0, pady=(0, 8), sticky="ew")

    filter_ticker = ctk.CTkEntry(
        filter_bar, width=105, height=30, placeholder_text="Ticker...", font=SMALL_FONT
    )
    filter_ticker.pack(side="left", padx=(8, 4), pady=6)

    filter_mode = ctk.CTkOptionMenu(
        filter_bar,
        values=["All", "Intraday", "Delivery"],
        width=98,
        height=30,
        font=SMALL_FONT,
    )
    filter_mode.pack(side="left", padx=4, pady=6)
    filter_mode.set("All")

    filter_side = ctk.CTkOptionMenu(
        filter_bar,
        values=["All", "Buy", "Sell"],
        width=80,
        height=30,
        font=SMALL_FONT,
    )
    filter_side.pack(side="left", padx=4, pady=6)
    filter_side.set("All")

    filter_from = ctk.CTkEntry(
        filter_bar, width=100, height=30, placeholder_text="From YYYY-MM-DD", font=SMALL_FONT
    )
    filter_from.pack(side="left", padx=4, pady=6)

    filter_to = ctk.CTkEntry(
        filter_bar, width=100, height=30, placeholder_text="To YYYY-MM-DD", font=SMALL_FONT
    )
    filter_to.pack(side="left", padx=4, pady=6)

    current_filtered_trades = []

    def export_ledger(fmt: str):
        if not current_filtered_trades:
            status_label.configure(
                text="Nothing to export for current filter.", text_color="#D97706"
            )
            return

        ext = ".csv" if fmt == "csv" else ".json"
        file_path = filedialog.asksaveasfilename(
            title=f"Export Ledger as {fmt.upper()}",
            defaultextension=ext,
            initialfile=f"foliotrack_ledger{ext}",
            filetypes=[(f"{fmt.upper()} Files", f"*{ext}"), ("All Files", "*.*")],
        )
        if not file_path:
            return

        headers = [
            "id",
            "date",
            "ticker",
            "trade_mode",
            "buy_or_sell",
            "quantity",
            "price",
            "broker",
            "taxes",
        ]
        try:
            if fmt == "csv":
                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(current_filtered_trades)
            else:
                records = [dict(zip(headers, row)) for row in current_filtered_trades]
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(records, f, indent=2)
            status_label.configure(
                text=f"Exported {len(current_filtered_trades)} trades ({fmt.upper()}).",
                text_color="#008000",
            )
        except OSError as e:
            status_label.configure(
                text=f"Export failed: {e}", text_color="#FF0000"
            )

    ctk.CTkButton(
        filter_bar,
        text="JSON",
        width=54,
        height=30,
        font=SMALL_BOLD,
        command=lambda: export_ledger("json"),
    ).pack(side="right", padx=(4, 8), pady=6)

    ctk.CTkButton(
        filter_bar,
        text="CSV",
        width=50,
        height=30,
        font=SMALL_BOLD,
        command=lambda: export_ledger("csv"),
    ).pack(side="right", padx=4, pady=6)

    def clear_filters():
        filter_ticker.delete(0, "end")
        filter_mode.set("All")
        filter_side.set("All")
        filter_from.delete(0, "end")
        filter_to.delete(0, "end")
        refresh_ledger()

    ctk.CTkButton(
        filter_bar,
        text="Reset",
        width=55,
        height=30,
        fg_color="gray45",
        hover_color="gray35",
        font=SMALL_BOLD,
        command=clear_filters,
    ).pack(side="right", padx=4, pady=6)

    ledger_frame = ctk.CTkScrollableFrame(
        right_panel, label_text="Trade History Ledger"
    )
    ledger_frame.grid(row=1, column=0, sticky="nsew")

    column_weights = [0, 0, 2, 1, 2, 1, 1, 1, 2, 1, 2]
    for col, weight in enumerate(column_weights):
        ledger_frame.columnconfigure(col, weight=weight)

    def handle_delete(trade_id: int):
        ok, msg = validate_delete_trade(trade_id)
        if not ok:
            status_label.configure(text=f"ERROR: {msg}", text_color="#FF0000")
            return
        delete_trade(trade_id)
        status_label.configure(
            text=f"Deleted trade #{trade_id}.", text_color="#008000"
        )
        if master_refresh_callback:
            master_refresh_callback()

    def get_holding_days(date_str: str) -> str:
        try:
            trade_date = datetime.strptime(str(date_str).strip(), "%Y-%m-%d").date()
            days_held = (datetime.now().date() - trade_date).days
            return str(max(days_held, 0))
        except ValueError:
            return "-"

    def refresh_ledger():
        nonlocal current_filtered_trades
        for widget in ledger_frame.winfo_children():
            widget.destroy()

        headers = (
            "ID",
            "#",
            "Date",
            "Days Held",
            "Ticker",
            "Trade Mode",
            "Side",
            "Quantity",
            "Price (₹)",
            "Broker",
            "Taxes (₹)",
        )

        for col_idx, header in enumerate(headers):
            header_label = ctk.CTkLabel(ledger_frame, text=header, font=BUTTON_FONT)
            header_label.grid(row=0, column=col_idx, padx=8, pady=5, sticky="ew")

        all_trades = fetch_all_trades()
        trades = filter_ledger_trades(
            trades=all_trades,
            ticker_query=filter_ticker.get(),
            trade_mode=filter_mode.get(),
            side=filter_side.get(),
            date_from=filter_from.get(),
            date_to=filter_to.get(),
        )
        current_filtered_trades = trades

        for row_idx, trade in enumerate(trades, start=1):
            (
                trade_id,
                trade_date,
                trade_ticker,
                t_mode,
                trade_buy_or_sell,
                trade_qty,
                trade_price,
                trade_broker,
                trade_taxes,
            ) = trade

            days_held = get_holding_days(trade_date)

            row_data = (
                trade_id,
                row_idx,
                trade_date,
                days_held,
                trade_ticker,
                t_mode,
                trade_buy_or_sell,
                str(trade_qty),
                f"{trade_price:.2f}",
                trade_broker,
                f"{trade_taxes:.2f}",
            )

            for col_idx, cell_val in enumerate(row_data):
                cell = ctk.CTkLabel(ledger_frame, text=cell_val, font=BODY_FONT)
                cell.grid(row=row_idx, column=col_idx, padx=5, pady=3, sticky="ew")

                if col_idx == 0:
                    cell.configure(text_color="gray")
                    cell.bind(
                        "<Enter>",
                        lambda event, label=cell: label.configure(
                            text_color="#FF0000", cursor="hand2"
                        ),
                    )
                    cell.bind(
                        "<Leave>",
                        lambda event, label=cell: label.configure(
                            text_color="gray", cursor="arrow"
                        ),
                    )
                    cell.bind(
                        "<Button-1>",
                        lambda event, tid=trade_id: handle_delete(tid),
                    )

    filter_ticker.bind("<KeyRelease>", lambda _e: refresh_ledger())
    filter_from.bind("<KeyRelease>", lambda _e: refresh_ledger())
    filter_to.bind("<KeyRelease>", lambda _e: refresh_ledger())
    filter_mode.configure(command=lambda _v: refresh_ledger())
    filter_side.configure(command=lambda _v: refresh_ledger())

    def validate_and_save():
        entered_date = date.get().strip()
        entered_ticker = ticker.get().strip().upper()
        selected_trade_mode = trade_mode.get().strip()
        selected_buy_or_sell = buy_or_sell.get().strip()
        raw_quantity = quantity.get().strip()
        raw_price = price.get().strip()
        selected_broker = broker_selection.get().strip()

        if not entered_ticker:
            status_label.configure(
                text="ERROR: Please enter a Ticker symbol.", text_color="#FF0000"
            )
            return

        try:
            valid_date = datetime.strptime(entered_date, "%Y-%m-%d")
            if valid_date.date() > datetime.now().date():
                status_label.configure(
                    text="ERROR: Date cannot be in the future!", text_color="#FF0000"
                )
                return
        except ValueError:
            status_label.configure(
                text="ERROR: Invalid date! Use YYYY-MM-DD format.", text_color="#FF0000"
            )
            return

        try:
            entered_quantity = int(raw_quantity)
            if entered_quantity <= 0:
                raise ValueError
        except ValueError:
            status_label.configure(
                text="ERROR: Quantity must be a positive whole number.",
                text_color="#FF0000",
            )
            return

        try:
            entered_price = float(raw_price)
            if entered_price <= 0:
                raise ValueError
        except ValueError:
            status_label.configure(
                text="ERROR: Price must be a valid positive number.",
                text_color="#FF0000",
            )
            return

        # Strict Sell & Chronological Validation for Delivery sells
        if selected_buy_or_sell == "Sell" and selected_trade_mode == "Delivery":
            available_total = get_available_quantity(
                entered_ticker, trade_mode="Delivery"
            )
            if available_total <= 0:
                status_label.configure(
                    text=f"ERROR: You do not own any Delivery shares of {entered_ticker} to sell!",
                    text_color="#FF0000",
                )
                return
            if available_total < entered_quantity:
                status_label.configure(
                    text=f"ERROR: Insufficient Delivery quantity! You own {available_total}, tried to sell {entered_quantity}.",
                    text_color="#FF0000",
                )
                return

            chrono_ok, chrono_msg = validate_chronological_sell(
                ticker=entered_ticker,
                sell_date=entered_date,
                sell_qty=entered_quantity,
                trade_mode="Delivery",
            )
            if not chrono_ok:
                status_label.configure(text=f"ERROR: {chrono_msg}", text_color="#FF0000")
                return

        # Strictly respect selected trade_mode without auto-converting Intraday sells to Delivery
        bd = calculate_tax_breakdown(
            trade_mode=selected_trade_mode,
            buy_or_sell=selected_buy_or_sell,
            quantity=entered_quantity,
            price=entered_price,
            broker=selected_broker,
            broker_profiles=_profiles(),
        )

        try:
            save_trade_to_db(
                entered_date,
                entered_ticker,
                selected_trade_mode,
                selected_buy_or_sell,
                entered_quantity,
                entered_price,
                selected_broker,
                bd["total"],
            )

            if master_refresh_callback:
                master_refresh_callback()

            ticker.delete(0, "end")
            date.delete(0, "end")
            date.insert(0, datetime.now().strftime("%Y-%m-%d"))
            trade_mode.set("Intraday")
            buy_or_sell.set("Buy")
            quantity.delete(0, "end")
            price.delete(0, "end")

            for key, lbl in breakdown_labels.items():
                lbl.configure(text=f"₹{bd[key]:,.2f}")

        except sql.Error as e:
            status_label.configure(
                text=f"ERROR: Database write failed - {e}",
                text_color="#FF0000",
            )
            return

        status_label.configure(
            text=f"✅ Success! Trade logged for {entered_ticker} ({selected_trade_mode})",
            text_color="#008000",
        )

    submit_button = ctk.CTkButton(
        input_frame,
        text="SAVE TRANSACTION",
        width=ELEMENT_WIDTH,
        height=BUTTON_HEIGHT,
        fg_color="#018524",
        hover_color="#006E1D",
        command=validate_and_save,
        font=BUTTON_FONT,
    )
    submit_button.grid(row=9, column=0, padx=12, pady=(5, 8), sticky="ew")

    refresh_ledger()
    return refresh_ledger, broker_selection
