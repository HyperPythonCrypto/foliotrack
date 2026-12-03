import csv
import json
from tkinter import filedialog
import customtkinter as ctk

from config import BODY_SIZE, FONT_FAMILY, TITLE_SIZE
from database import (
    calculate_fifo_pnl,
    calculate_intraday_summary,
    get_total_taxes_paid,
)
from filter_logic import filter_fifo_trades


def _compute_metrics(realized_trades, intraday_summary, taxes_applied):
    delivery_profit = 0.0
    delivery_loss = 0.0
    for trade in realized_trades:
        pnl = float(trade["realized_pnl"])
        if pnl >= 0:
            delivery_profit += pnl
        else:
            delivery_loss += pnl

    intraday_profit = float(intraday_summary.get("profit", 0.0))
    intraday_loss = float(intraday_summary.get("loss", 0.0))

    gross_profit = delivery_profit + intraday_profit
    total_taxes = float(taxes_applied)
    net_profit = gross_profit - total_taxes
    net_loss = delivery_loss + intraday_loss

    return {
        "net_profit": net_profit,
        "net_loss": net_loss,
        "gross_profit": gross_profit,
        "taxes_applied": total_taxes,
        "intraday_profit": intraday_profit,
        "intraday_loss": intraday_loss,
        "delivery_profit": delivery_profit,
        "delivery_loss": delivery_loss,
    }


def create_dashboard_tab(parent_frame):
    """
    Creates the Realized P&L tab with filter/export controls, the FIFO table on the left,
    and the summary metrics panel on the right.
    """
    parent_frame.columnconfigure(0, weight=3)
    parent_frame.columnconfigure(1, weight=0)
    parent_frame.rowconfigure(0, weight=1)

    BODY_FONT = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="bold")
    BUTTON_FONT = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="bold")
    PANEL_TITLE_FONT = ctk.CTkFont(family=FONT_FAMILY, size=TITLE_SIZE, weight="bold")
    SECTION_FONT = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE + 1, weight="bold")
    SMALL_FONT = ctk.CTkFont(family=FONT_FAMILY, size=12, weight="normal")
    SMALL_BOLD = ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold")

    left_container = ctk.CTkFrame(parent_frame, fg_color="transparent")
    left_container.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="nsew")
    left_container.columnconfigure(0, weight=1)
    left_container.rowconfigure(1, weight=1)

    fifo_filter_bar = ctk.CTkFrame(left_container, corner_radius=8)
    fifo_filter_bar.grid(row=0, column=0, pady=(0, 8), sticky="ew")

    fifo_ticker_entry = ctk.CTkEntry(
        fifo_filter_bar, width=110, height=30, placeholder_text="Ticker...", font=SMALL_FONT
    )
    fifo_ticker_entry.pack(side="left", padx=(8, 4), pady=6)

    fifo_pnl_menu = ctk.CTkOptionMenu(
        fifo_filter_bar,
        values=["All", "Profit", "Loss"],
        width=90,
        height=30,
        font=SMALL_FONT,
    )
    fifo_pnl_menu.pack(side="left", padx=4, pady=6)
    fifo_pnl_menu.set("All")

    fifo_from_entry = ctk.CTkEntry(
        fifo_filter_bar, width=105, height=30, placeholder_text="Sell From", font=SMALL_FONT
    )
    fifo_from_entry.pack(side="left", padx=4, pady=6)

    fifo_to_entry = ctk.CTkEntry(
        fifo_filter_bar, width=105, height=30, placeholder_text="Sell To", font=SMALL_FONT
    )
    fifo_to_entry.pack(side="left", padx=4, pady=6)

    current_fifo_rows = []

    def export_fifo(fmt: str):
        if not current_fifo_rows:
            return
        ext = ".csv" if fmt == "csv" else ".json"
        file_path = filedialog.asksaveasfilename(
            title=f"Export Realized FIFO P&L as {fmt.upper()}",
            defaultextension=ext,
            initialfile=f"foliotrack_fifo_pnl{ext}",
            filetypes=[(f"{fmt.upper()} Files", f"*{ext}"), ("All Files", "*.*")],
        )
        if not file_path:
            return

        fieldnames = [
            "ticker",
            "trade_mode",
            "buy_id",
            "sell_id",
            "buy_date",
            "sell_date",
            "matched_qty",
            "buy_price",
            "sell_price",
            "realized_pnl",
        ]
        try:
            if fmt == "csv":
                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(current_fifo_rows)
            else:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(current_fifo_rows, f, indent=2)
        except OSError as e:
            print(f"FIFO export error: {e}")

    ctk.CTkButton(
        fifo_filter_bar,
        text="JSON",
        width=54,
        height=30,
        font=SMALL_BOLD,
        command=lambda: export_fifo("json"),
    ).pack(side="right", padx=(4, 8), pady=6)

    ctk.CTkButton(
        fifo_filter_bar,
        text="CSV",
        width=50,
        height=30,
        font=SMALL_BOLD,
        command=lambda: export_fifo("csv"),
    ).pack(side="right", padx=4, pady=6)

    def reset_fifo_filters():
        fifo_ticker_entry.delete(0, "end")
        fifo_pnl_menu.set("All")
        fifo_from_entry.delete(0, "end")
        fifo_to_entry.delete(0, "end")
        refresh_dashboard()

    ctk.CTkButton(
        fifo_filter_bar,
        text="Reset",
        width=55,
        height=30,
        fg_color="gray45",
        hover_color="gray35",
        font=SMALL_BOLD,
        command=reset_fifo_filters,
    ).pack(side="right", padx=4, pady=6)

    fifo_frame = ctk.CTkScrollableFrame(
        left_container, label_text="FIFO Realized P&L Report"
    )
    fifo_frame.grid(row=1, column=0, sticky="nsew")

    for col in range(8):
        fifo_frame.columnconfigure(col, weight=1)

    metrics_panel = ctk.CTkFrame(parent_frame, width=320)
    metrics_panel.grid(row=0, column=1, padx=(0, 12), pady=10, sticky="nsew")
    metrics_panel.grid_propagate(False)
    metrics_panel.columnconfigure(0, weight=1)
    metrics_panel.columnconfigure(1, weight=1)

    ctk.CTkLabel(
        metrics_panel,
        text="Metrics Panel",
        font=PANEL_TITLE_FONT,
    ).grid(row=0, column=0, columnspan=2, padx=14, pady=(14, 10), sticky="ew")

    metric_value_labels = {}

    def add_metric_box(parent, row_idx, col_idx, label_text, key, default_color):
        box = ctk.CTkFrame(parent, fg_color=("gray88", "gray20"), corner_radius=10)
        box.grid(
            row=row_idx,
            column=col_idx,
            padx=(12 if col_idx == 0 else 5, 5 if col_idx == 0 else 12),
            pady=5,
            sticky="nsew",
        )
        box.columnconfigure(0, weight=1)

        ctk.CTkLabel(
            box, text=label_text, font=BODY_FONT, text_color=("gray25", "gray75")
        ).grid(row=0, column=0, padx=10, pady=(8, 2), sticky="ew")

        value_label = ctk.CTkLabel(
            box, text="₹0.00", font=BODY_FONT, text_color=default_color
        )
        value_label.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="ew")
        metric_value_labels[key] = value_label

    ctk.CTkLabel(
        metrics_panel, text="Overall", font=SECTION_FONT, text_color="gray"
    ).grid(row=1, column=0, columnspan=2, padx=14, pady=(4, 2), sticky="ew")

    add_metric_box(metrics_panel, 2, 0, "Net Profit", "net_profit", "#00AA00")
    add_metric_box(metrics_panel, 2, 1, "Net Loss", "net_loss", "#FF0000")

    ctk.CTkLabel(
        metrics_panel, text="Mode-wise", font=SECTION_FONT, text_color="gray"
    ).grid(row=3, column=0, columnspan=2, padx=14, pady=(10, 2), sticky="ew")

    add_metric_box(metrics_panel, 4, 0, "Delivery Profit", "delivery_profit", "#00AA00")
    add_metric_box(metrics_panel, 4, 1, "Delivery Loss", "delivery_loss", "#FF0000")

    add_metric_box(metrics_panel, 5, 0, "Intraday Profit", "intraday_profit", "#00AA00")
    add_metric_box(metrics_panel, 5, 1, "Intraday Loss", "intraday_loss", "#FF0000")

    add_metric_box(metrics_panel, 6, 0, "Gross Profit", "gross_profit", "#00AA00")
    add_metric_box(metrics_panel, 6, 1, "Taxes Applied", "taxes_applied", "#D97706")

    def refresh_dashboard():
        nonlocal current_fifo_rows
        for widget in fifo_frame.winfo_children():
            widget.destroy()

        headers = [
            "Ticker",
            "Trade Mode",
            "Buy ID",
            "Sell ID",
            "Qty",
            "Buy Price",
            "Sell Price",
            "Realized P&L (INR)",
        ]

        all_realized = calculate_fifo_pnl()
        filtered_realized = filter_fifo_trades(
            realized_trades=all_realized,
            ticker_query=fifo_ticker_entry.get(),
            pnl_filter=fifo_pnl_menu.get(),
            date_from=fifo_from_entry.get(),
            date_to=fifo_to_entry.get(),
        )
        current_fifo_rows = filtered_realized

        intraday_summary = calculate_intraday_summary()
        taxes_applied = get_total_taxes_paid()
        metrics = _compute_metrics(
            realized_trades=all_realized,
            intraday_summary=intraday_summary,
            taxes_applied=taxes_applied,
        )

        for col_idx, header in enumerate(headers):
            header_label = ctk.CTkLabel(fifo_frame, text=header, font=BUTTON_FONT)
            header_label.grid(row=0, column=col_idx, padx=8, pady=5, sticky="ew")

        for row_idx, trade in enumerate(filtered_realized, start=1):
            pnl_color = "#00AA00" if trade["realized_pnl"] >= 0 else "#FF0000"
            row_data = (
                trade["ticker"],
                trade["trade_mode"],
                trade["buy_id"],
                trade["sell_id"],
                trade["matched_qty"],
                f"{trade['buy_price']:.2f}",
                f"{trade['sell_price']:.2f}",
                f"{trade['realized_pnl']:.2f}",
            )

            for col_idx, val in enumerate(row_data):
                cell = ctk.CTkLabel(fifo_frame, text=str(val), font=BODY_FONT)
                if col_idx == 7:
                    cell.configure(text_color=pnl_color, font=BUTTON_FONT)
                cell.grid(row=row_idx, column=col_idx, padx=5, pady=3, sticky="ew")

        for key, value in metrics.items():
            sign = "-" if value < 0 else ""
            metric_value_labels[key].configure(text=f"{sign}₹{abs(value):,.2f}")

    fifo_ticker_entry.bind("<KeyRelease>", lambda _e: refresh_dashboard())
    fifo_from_entry.bind("<KeyRelease>", lambda _e: refresh_dashboard())
    fifo_to_entry.bind("<KeyRelease>", lambda _e: refresh_dashboard())
    fifo_pnl_menu.configure(command=lambda _v: refresh_dashboard())

    refresh_dashboard()
    return refresh_dashboard
