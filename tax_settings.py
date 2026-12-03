import json
import os
import customtkinter as ctk

from config import (
    BODY_SIZE,
    BROKER_PROFILES_PATH,
    BUTTON_HEIGHT,
    ELEMENT_HEIGHT,
    FONT_FAMILY,
    TITLE_SIZE,
)

DEFAULT_BROKER_CONFIGS = {
    "Zerodha": {
        "delivery_brokerage_rate": "0.0",
        "intraday_brokerage_rate": "0.0003",
        "intraday_brokerage_cap": "20.0",
        "delivery_stt_rate": "0.001",
        "intraday_sell_stt_rate": "0.00025",
        "delivery_buy_stamp_rate": "0.00015",
        "intraday_buy_stamp_rate": "0.00003",
        "exchange_txn_rate": "0.0000307",
        "sebi_rate": "0.0000001",
        "gst_rate": "0.18",
    },
    "Sharekhan": {
        "delivery_brokerage_rate": "0.003",
        "intraday_brokerage_rate": "0.0002",
        "intraday_brokerage_cap": "0.0",
        "delivery_stt_rate": "0.001",
        "intraday_sell_stt_rate": "0.00025",
        "delivery_buy_stamp_rate": "0.00015",
        "intraday_buy_stamp_rate": "0.00003",
        "exchange_txn_rate": "0.0000307",
        "sebi_rate": "0.0000001",
        "gst_rate": "0.18",
    },
}

FIELD_LABELS = [
    ("delivery_brokerage_rate", "Delivery Brokerage Rate"),
    ("intraday_brokerage_rate", "Intraday Brokerage Rate"),
    ("intraday_brokerage_cap", "Intraday Brokerage Cap (₹)"),
    ("delivery_stt_rate", "Delivery STT Rate"),
    ("intraday_sell_stt_rate", "Intraday Sell STT Rate"),
    ("delivery_buy_stamp_rate", "Delivery Buy Stamp Rate"),
    ("intraday_buy_stamp_rate", "Intraday Buy Stamp Rate"),
    ("exchange_txn_rate", "Exchange Txn Rate"),
    ("sebi_rate", "SEBI Turnover Rate"),
    ("gst_rate", "GST Rate"),
]


def load_broker_profiles() -> dict:
    """Loads persisted broker profiles from broker_profiles.json, falling back to defaults."""
    profiles = {name: dict(vals) for name, vals in DEFAULT_BROKER_CONFIGS.items()}
    if not os.path.exists(BROKER_PROFILES_PATH):
        save_broker_profiles(profiles)
        return profiles

    try:
        with open(BROKER_PROFILES_PATH, "r", encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for name, vals in saved.items():
                if isinstance(vals, dict):
                    merged = dict(DEFAULT_BROKER_CONFIGS.get(name, DEFAULT_BROKER_CONFIGS["Zerodha"]))
                    merged.update({k: str(v) for k, v in vals.items()})
                    profiles[name] = merged
    except (OSError, json.JSONDecodeError) as e:
        print(f"Warning: Could not load {BROKER_PROFILES_PATH}: {e}")

    return profiles


def save_broker_profiles(profiles: dict) -> None:
    """Persists all broker tax profiles to broker_profiles.json."""
    try:
        with open(BROKER_PROFILES_PATH, "w", encoding="utf-8") as f:
            json.dump(profiles, f, indent=2)
    except OSError as e:
        print(f"Warning: Could not save {BROKER_PROFILES_PATH}: {e}")


def create_tax_settings_tab(parent_frame, on_rates_updated=None):
    """Render the Charges & Taxes tab with top-right + Add Broker and persistent accordions."""
    parent_frame.columnconfigure(0, weight=1)
    parent_frame.rowconfigure(0, weight=0)
    parent_frame.rowconfigure(1, weight=1)

    title_font = ctk.CTkFont(family=FONT_FAMILY, size=TITLE_SIZE, weight="bold")
    body_font = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="normal")
    bold_font = ctk.CTkFont(family=FONT_FAMILY, size=BODY_SIZE, weight="bold")

    broker_profiles = load_broker_profiles()
    accordions = {}

    topbar = ctk.CTkFrame(parent_frame, fg_color="transparent")
    topbar.grid(row=0, column=0, padx=15, pady=(12, 6), sticky="ew")
    topbar.columnconfigure(0, weight=1)

    ctk.CTkLabel(topbar, text="Charges & Tax Configurations", font=title_font).grid(
        row=0, column=0, sticky="w"
    )

    scroll_container = ctk.CTkScrollableFrame(parent_frame)
    scroll_container.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
    scroll_container.columnconfigure(0, weight=1)

    def add_broker_accordion(
        broker_name: str, values: dict, start_expanded: bool = False
    ):
        row_index = len(accordions)

        card = ctk.CTkFrame(
            scroll_container, corner_radius=10, fg_color=("gray90", "gray17")
        )
        card.grid(row=row_index, column=0, padx=6, pady=6, sticky="ew")
        card.columnconfigure(0, weight=1)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.columnconfigure(0, weight=0)
        body.columnconfigure(1, weight=1)

        status_msg = ctk.CTkLabel(body, text="", font=body_font, anchor="w")
        status_msg.grid(
            row=len(FIELD_LABELS),
            column=0,
            columnspan=2,
            padx=14,
            pady=(6, 10),
            sticky="ew",
        )

        def make_autosave_handler(field_key: str, field_entry: ctk.CTkEntry):
            def _on_change(_event=None):
                raw_val = field_entry.get().strip()
                if raw_val in ("", "-", ".", "-."):
                    status_msg.configure(
                        text=f"Enter a valid number for {field_key}",
                        text_color="#D97706",
                    )
                    return
                try:
                    parsed_val = float(raw_val)
                except ValueError:
                    status_msg.configure(
                        text=f"Invalid number in {field_key}",
                        text_color="#FF0000",
                    )
                    return

                broker_profiles[broker_name][field_key] = str(parsed_val)
                save_broker_profiles(broker_profiles)
                status_msg.configure(
                    text=f"Auto-saved {broker_name} ({field_key})",
                    text_color="#008000",
                )
                if on_rates_updated:
                    on_rates_updated(broker_name, broker_profiles[broker_name])

            return _on_change

        for idx, (key, label) in enumerate(FIELD_LABELS):
            lbl = ctk.CTkLabel(body, text=label, font=body_font, anchor="w")
            lbl.grid(row=idx, column=0, padx=(14, 12), pady=4, sticky="w")

            entry = ctk.CTkEntry(body, height=ELEMENT_HEIGHT, font=body_font)
            entry.insert(0, str(values.get(key, "0.0")))
            entry.grid(row=idx, column=1, padx=(0, 14), pady=4, sticky="ew")

            handler = make_autosave_handler(key, entry)
            entry.bind("<KeyRelease>", handler)
            entry.bind("<FocusOut>", handler)

        is_open = {"value": start_expanded}

        def toggle_accordion():
            is_open["value"] = not is_open["value"]
            if is_open["value"]:
                toggle_btn.configure(text=f"▾  {broker_name}")
                body.grid(row=1, column=0, padx=6, pady=(0, 8), sticky="ew")
            else:
                toggle_btn.configure(text=f"▸  {broker_name}")
                body.grid_remove()

        toggle_btn = ctk.CTkButton(
            card,
            text=f"{'▾' if start_expanded else '▸'}  {broker_name}",
            height=ELEMENT_HEIGHT + 4,
            anchor="w",
            font=bold_font,
            fg_color=("gray80", "gray25"),
            hover_color=("gray72", "gray32"),
            text_color=("black", "white"),
            command=toggle_accordion,
        )
        toggle_btn.grid(row=0, column=0, padx=6, pady=6, sticky="ew")

        if start_expanded:
            body.grid(row=1, column=0, padx=6, pady=(0, 8), sticky="ew")

        accordions[broker_name] = card

    def open_add_broker_dialog():
        dialog = ctk.CTkInputDialog(text="Broker's Name? ", title="Add Broker")

        parent_frame.update_idletasks()
        dialog.update_idletasks()

        root_win = parent_frame.winfo_toplevel()
        x = (
            root_win.winfo_rootx()
            + (root_win.winfo_width() - dialog.winfo_width()) // 2
        )
        y = (
            root_win.winfo_rooty()
            + (root_win.winfo_height() - dialog.winfo_height()) // 2
        )
        dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")

        raw_name = dialog.get_input()
        if not raw_name:
            return
        clean_name = raw_name.strip()
        if not clean_name or clean_name in broker_profiles:
            return

        broker_profiles[clean_name] = dict(DEFAULT_BROKER_CONFIGS["Zerodha"])
        save_broker_profiles(broker_profiles)
        add_broker_accordion(
            clean_name, broker_profiles[clean_name], start_expanded=True
        )
        if on_rates_updated:
            on_rates_updated(clean_name, broker_profiles[clean_name])

    add_broker_btn = ctk.CTkButton(
        topbar,
        text="+ Add Broker",
        height=BUTTON_HEIGHT,
        font=bold_font,
        command=open_add_broker_dialog,
    )
    add_broker_btn.grid(row=0, column=1, sticky="e")

    first = True
    for name, vals in broker_profiles.items():
        add_broker_accordion(name, vals, start_expanded=first)
        first = False

    return lambda: broker_profiles
