Required Notice: Copyright 2026 (https://github.com/HyperPythonCrypto)

# FolioTrack — Stock Ledger, FIFO Realized P&L & Statutory Charge Manager

FolioTrack is a desktop stock tracking and accounting application built with **Python**, **CustomTkinter**, and **SQLite**. It helps traders and investors log intraday and delivery trades, calculate realized profits and losses using First-In-First-Out (FIFO) lot matching for delivery trades and chronological lot matching for intraday trades, configure persistent broker-wise tax and brokerage profiles, filter records, view itemized tax breakdowns, and export reports to CSV or JSON.

> **Image Placeholder — Application Overview Screenshot**
> `![FolioTrack Main Window Overview](screenshots/main-overview.png)`
> *Suggested capture:* Full desktop window showing the top navigation tabs (**Ledger & Entry**, **Realized P&L (FIFO)**, **Tax Settings**) and active layout.

---

## Table of Contents

- [Key Features](#key-features)
- [Project Structure](#project-structure)
- [How the Accounting & Validation Logic Works](#how-the-accounting--validation-logic-works)
  - [1. Trade Logging & Intraday Aggregation](#1-trade-logging--intraday-aggregation)
  - [2. Delivery Quantity, Chronological Sell & Deletion Checks](#2-delivery-quantity-chronological-sell--deletion-checks)
  - [3. FIFO Delivery Realized P&L](#3-fifo-delivery-realized-pl)
  - [4. Chronological Intraday Realized P&L](#4-chronological-intraday-realized-pl)
  - [5. Statutory Charges & Live Tax Breakdown](#5-statutory-charges--live-tax-breakdown)
  - [6. Persistent Broker Profiles](#6-persistent-broker-profiles)
- [Installation & Setup](#installation--setup)
- [Usage Guide](#usage-guide)
  - [Tab 1: Ledger & Entry](#tab-1-ledger--entry)
  - [Tab 2: Realized P&L (FIFO)](#tab-2-realized-pl-fifo)
  - [Tab 3: Tax Settings](#tab-3-tax-settings)
- [Filtering & Exporting Data](#filtering--exporting-data)
- [Configuration Reference](#configuration-reference)
- [Database Schema & Local Storage](#database-schema--local-storage)
- [Troubleshooting & Common Edge Cases](#troubleshooting--common-edge-cases)
- [Roadmap & Future Enhancements](#roadmap--future-enhancements)

---

## Key Features

- **Multi-Tab Desktop Interface:** Clean tabbed workspace powered by `customtkinter` with centered fixed-dimension window geometry and custom typography.
- **Trade Entry & Validation:** Supports `Intraday` and `Delivery` modes, `Buy` and `Sell` sides, date format (`YYYY-MM-DD`) and future-date checks, positive integer quantity validation, and positive float price validation.
- **Strict Mode & Chronological Safeguards:**
  - Respects the selected trade mode (`Intraday` or `Delivery`) as entered.
  - Prevents selling more delivery shares than owned.
  - Simulates chronological buy/sell timelines so backdated sells cannot exceed available shares on or before the sell date or break later sells.
  - Prevents deleting a delivery buy lot if later delivery sells rely on those shares.
- **FIFO Delivery P&L & Chronological Intraday P&L:**
  - Matches delivery buys and sells strictly in FIFO order (`date ASC, id ASC`).
  - Matches same-day `(date, ticker)` intraday buys and sells chronologically across partial fills and varying prices.
- **Summary Metrics Panel:** Displays **Net Profit**, **Net Loss**, **Delivery Profit**, **Delivery Loss**, **Intraday Profit**, **Intraday Loss**, **Gross Profit**, and **Taxes Applied**.
- **Live Itemized Tax Breakdown:** Calculates turnover, brokerage (with optional intraday cap), STT, stamp duty, exchange transaction charges, SEBI turnover charges, GST, and total taxes in real time as you enter trade details.
- **Persistent Custom Broker Profiles:** Preloaded with **Zerodha** and **Sharekhan** configurations, supports adding custom brokers via dialog, and auto-saves edits to `broker_profiles.json`.
- **Interactive Filtering & CSV/JSON Export:** Filter ledger rows and FIFO realized matches dynamically by ticker, trade mode, side, P&L outcome, and date ranges, then export the current filtered view to `.csv` or `.json`.

---

## Project Structure

```text
stock_manager/
├── config.py              # Window size, font family/sizes, layout constants, DB/JSON paths
├── main.py                # Application entry point, window centering, tab view & refresh wiring
├── database.py            # SQLite schema, CRUD operations, validation rules, FIFO & Intraday P&L
├── ledger.py              # Ledger & Entry tab UI, form validation, live tax preview, filter & export
├── dashboard.py           # Realized P&L tab UI, FIFO table, metrics panel, filter & export
├── filter_logic.py        # Pure helper functions for filtering ledger rows and FIFO match records
├── tax_calculation.py     # Itemized statutory tax & brokerage calculation engine
├── tax_settings.py        # Tax Settings tab UI, broker accordions, JSON persistence
├── history.db             # SQLite database file (created automatically at runtime)
└── broker_profiles.json   # Persisted broker tax configurations (created/updated automatically)
```

---

## How the Accounting & Validation Logic Works

### 1. Trade Logging & Intraday Aggregation
- Inputs are normalized before persistence:
  - `ticker`: stripped and uppercased (e.g., `infy` $\rightarrow$ `INFY`)
  - `trade_mode`: stripped and capitalized (`Intraday` or `Delivery`)
  - `buy_or_sell`: stripped and capitalized (`Buy` or `Sell`)
  - `broker`: stripped (defaults to `"Zerodha"` if blank)
- When saving an `Intraday` trade, `save_trade_to_db()` checks for an existing row matching `(date, ticker, trade_mode='INTRADAY', buy_or_sell, broker)`. If found, it merges the quantities, computes a volume-weighted average price:

$$\text{new\_price} = \frac{(\text{old\_qty} \times \text{old\_price}) + (\text{quantity} \times \text{price})}{\text{old\_qty} + \text{quantity}}$$

and accumulates `taxes` (`old_taxes + taxes`) into that row. Otherwise, it inserts a new row.

### 2. Delivery Quantity, Chronological Sell & Deletion Checks
- **`get_available_quantity(ticker, trade_mode="Delivery", up_to_date=None)`:** Sums `Buy` quantities and subtracts `Sell` quantities for the matching ticker and mode (optionally filtered to `date <= up_to_date`).
- **`validate_chronological_sell(ticker, sell_date, sell_qty, trade_mode="Delivery")`:**
  - Collects existing trades for the ticker and mode ordered by `(date ASC, id ASC)`, giving `Buy` events priority `0` and `Sell` events priority `1` on the same date.
  - Inserts the proposed sell on `sell_date` and simulates running share inventory from earliest to latest date.
  - Rejects the trade if `running_qty < qty` at any point (either on `sell_date` itself or on a subsequent existing sell date).
- **`validate_delete_trade(trade_id)`:**
  - Before deleting a `Delivery` `Buy` row, simulates remaining `Delivery` trades for that ticker in chronological order and blocks deletion if a subsequent sell would lack share coverage.

### 3. FIFO Delivery Realized P&L
- `calculate_fifo_pnl(ticker=None)` fetches `Delivery` trades ordered by `date ASC, id ASC`.
- Each `Buy` appends a lot `{"id", "date", "qty", "price"}` to a FIFO queue keyed by `(ticker, trade_mode)`.
- Each `Sell` consumes oldest buy lots first (`matched_qty = min(oldest_buy["qty"], sell_remaining_qty)`), recording realized P&L per match as:

$$\text{realized\_pnl} = (\text{sell\_price} - \text{buy\_price}) \times \text{matched\_qty}$$

### 4. Chronological Intraday Realized P&L
- `calculate_intraday_summary()` groups `Intraday` rows by `(date, ticker)` ordered by `date ASC, id ASC`.
- Within each `(date, ticker)` day-group, buy lots and sell lots are matched sequentially in FIFO order:

$$\text{realized} = (\text{sell\_lot\_price} - \text{buy\_lot\_price}) \times \text{matched\_qty}$$

- Non-negative matches add to `intraday_profit`; negative matches add to `intraday_loss`.

### 5. Statutory Charges & Live Tax Breakdown
`calculate_tax_breakdown(...)` computes transaction charges on `turnover = quantity * price` using the selected broker profile:

- **Delivery (`mode == "DELIVERY"`):**
  - `brokerage = turnover * delivery_brokerage_rate`
  - `stt = turnover * delivery_stt_rate` (for `BUY` and `SELL`)
  - `stamp_duty = turnover * delivery_buy_stamp_rate` (for `BUY`)
- **Intraday (`mode != "DELIVERY"`):**
  - `brokerage = turnover * intraday_brokerage_rate`, capped at `intraday_brokerage_cap` when `intraday_brokerage_cap > 0`
  - `stt = turnover * intraday_sell_stt_rate` (for `SELL`)
  - `stamp_duty = turnover * intraday_buy_stamp_rate` (for `BUY`)
- **Common Charges:**
  - `exchange_txn = turnover * exchange_txn_rate`
  - `sebi_charges = turnover * sebi_rate`
  - `gst = (brokerage + exchange_txn + sebi_charges) * gst_rate`
  - `total = round(brokerage + stt + stamp_duty + exchange_txn + sebi_charges + gst, 2)`

### 6. Persistent Broker Profiles
- `load_broker_profiles()` reads `BROKER_PROFILES_PATH` (`broker_profiles.json`), merges missing keys from defaults if needed, and creates the file with default profiles (`Zerodha` and `Sharekhan`) if it does not yet exist.
- Editing any field (`<KeyRelease>` or `<FocusOut>`) or adding a new broker immediately updates `broker_profiles` in memory, writes `broker_profiles.json`, and refreshes the broker dropdown in the **Ledger & Entry** tab.

---

## Installation & Setup

### Prerequisites
- Python 3.10+ installed on your system
- `pip` package manager

### 1. Clone or Download the Project
```bash
git clone <your-repository-url>
cd stock_manager
```

### 2. Create and Activate a Virtual Environment (Recommended)
```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```bash
pip install customtkinter
```

### 4. Run the Application
```bash
python main.py
```

On first launch, FolioTrack will:
1. Center and open the `1280x650` application window titled **FolioTrack**.
2. Initialize `history.db` with the `stocks` table.
3. Create `broker_profiles.json` with default broker configurations if absent.

> **Image Placeholder — First Launch / Console & Window**
> `![FolioTrack Startup](screenshots/startup-window.png)`
> *Suggested capture:* Application window right after launching `python main.py`.

---

## Usage Guide

### Tab 1: Ledger & Entry
> **Image Placeholder — Ledger & Entry Tab**
> `![Ledger and Entry Tab](screenshots/ledger-tab.png)`
> *Suggested capture:* Left trade entry form, status feedback, live Estimated Tax Breakdown card, and right filter bar + trade history table.

1. **Enter Trade Details (Left Sidebar):**
   - **Ticker:** Stock symbol (e.g., `TCS`, `RELIANCE`, `HDFCBANK`).
   - **Date (`YYYY-MM-DD`):** Defaults to today's date; cannot be a future date.
   - **Trade Mode:** Choose `Intraday` or `Delivery`.
   - **Side:** Choose `Buy` or `Sell`.
   - **Quantity:** Positive whole number of shares.
   - **Price per share (₹):** Positive number.
   - **Broker:** Select from configured brokers (`Zerodha`, `Sharekhan`, or custom brokers added in **Tax Settings**).
2. **Review Live Tax Breakdown:**
   - As you type valid `Quantity` and `Price` values (or change mode, side, or broker), the **Estimated Tax Breakdown** box updates automatically before saving.
3. **Save or Delete Trades:**
   - Click **SAVE TRANSACTION** to validate and store the trade.
   - To delete a trade, click its **ID** in the first column of the **Trade History Ledger** table (ID turns red on hover). Delivery buy lots required by later delivery sells are protected from accidental deletion.

### Tab 2: Realized P&L (FIFO)
> **Image Placeholder — Realized P&L (FIFO) & Metrics Panel**
> `![Realized P&L FIFO Tab](screenshots/fifo-dashboard-tab.png)`
> *Suggested capture:* Realized FIFO match table on the left with profit/loss color coding and the 2-column Metrics Panel on the right.

- **FIFO Realized P&L Report (Left):** Lists each matched buy/sell delivery slice with **Ticker**, **Trade Mode**, **Buy ID**, **Sell ID**, **Qty**, **Buy Price**, **Sell Price**, and **Realized P&L (INR)** (green for $\ge 0$, red for $< 0$).
- **Metrics Panel (Right):** Summarizes:
  - **Overall:** `Net Profit` (`Gross Profit - Taxes Applied`) and `Net Loss` (`Delivery Loss + Intraday Loss`)
  - **Mode-wise:** `Delivery Profit`, `Delivery Loss`, `Intraday Profit`, `Intraday Loss`
  - **Totals:** `Gross Profit` (`Delivery Profit + Intraday Profit`) and `Taxes Applied` (sum of `taxes` across all trades in `stocks`)

### Tab 3: Tax Settings
> **Image Placeholder — Tax Settings Broker Accordions**
> `![Tax Settings Tab](screenshots/tax-settings-tab.png)`
> *Suggested capture:* Expanded and collapsed broker cards with rate/cap inputs, auto-save confirmation message, and the `+ Add Broker` button.

- Click any broker header button (`▸ Broker Name` / `▾ Broker Name`) to expand or collapse its rate fields.
- Modify any rate or intraday brokerage cap; valid numeric changes auto-save to `broker_profiles.json` and update the **Ledger & Entry** broker dropdown.
- Click **+ Add Broker** to enter a new broker name and create a new accordion initialized from the default profile template.

---

## Filtering & Exporting Data

Both **Ledger & Entry** and **Realized P&L (FIFO)** include filter controls and **CSV** / **JSON** export buttons:

- **Ledger Filters:**
  - **Ticker:** Case-insensitive substring match (e.g., `INF` matches `INFY`).
  - **Trade Mode:** `All`, `Intraday`, or `Delivery`.
  - **Side:** `All`, `Buy`, or `Sell`.
  - **From / To (`YYYY-MM-DD`):** Inclusive date range filter on trade `date`.
  - **Reset:** Clears filter inputs and refreshes the table.
- **FIFO Filters:**
  - **Ticker:** Case-insensitive substring match.
  - **Outcome:** `All`, `Profit` (`realized_pnl >= 0`), or `Loss` (`realized_pnl < 0`).
  - **Sell From / Sell To (`YYYY-MM-DD`):** Inclusive date range filter on `sell_date`.
  - **Reset:** Clears filter inputs and refreshes the FIFO report.
- **Exporting (`CSV` / `JSON`):**
  - Exports the **currently filtered rows** (not necessarily the entire database if a filter is active) using a native save-file dialog.
  - Note: Overall **Metrics Panel** cards on the FIFO tab reflect full-dataset totals rather than only filtered rows.

> **Image Placeholder — Exported CSV / JSON Sample**
> `![Exported Report Example](screenshots/export-sample.png)`
> *Suggested capture:* Example of an exported `.csv` or `.json` file opened in a spreadsheet or code editor.

---

## Configuration Reference

Defined in `config.py`:

| Constant | Default Value | Purpose |
| :--- | :--- | :--- |
| `DB_PATH` | `"history.db"` | Path to SQLite database file |
| `BROKER_PROFILES_PATH` | `"broker_profiles.json"` | Path to persisted broker tax JSON file |
| `FONT_FAMILY` | `"Segoe UI"` | Base UI font family |
| `TITLE_SIZE` | `18` | Section/panel title font size |
| `BODY_SIZE` | `16` | Primary entry, label, and table font size |
| `LEDGER_SIZE` | `14` | Ledger font size constant |
| `WINDOW_WIDTH` | `1280` | Main window width in pixels |
| `WINDOW_HEIGHT` | `650` | Main window height in pixels |
| `TASKBAR_OFFSET` | `50` | Vertical offset subtracted when centering window |
| `INPUT_FRAME_WIDTH` | `260` | Width of the left trade-entry sidebar |
| `ELEMENT_WIDTH` | `210` | Default control width |
| `ELEMENT_HEIGHT` | `34` | Default entry/menu height |
| `BUTTON_HEIGHT` | `38` | Default action button height |
| `STATUS_WRAP_LENGTH` | `200` | Word-wrap width for status messages |

---

## Database Schema & Local Storage

### SQLite Table: `stocks` (`history.db`)

```sql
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
```

### Broker Config File (`broker_profiles.json`)

Each broker key maps to stringified numeric rate/cap fields:

```json
{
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
    "gst_rate": "0.18"
  }
}
```

---

## Troubleshooting & Common Edge Cases

- **Future Dates Rejected:** Dates later than the system's current local date (`YYYY-MM-DD`) are blocked during trade entry.
- **Sell Blocked by Chronological Check:** If you enter a `Delivery` sell dated earlier than the buy lot(s) that supply those shares—or if inserting that sell would cause a later existing sell to exceed available shares—saving is blocked with a chronological error message.
- **Cannot Delete a Delivery Buy:** If deleting a `Delivery` `Buy` would leave a later `Delivery` `Sell` with insufficient shares, deletion is blocked until dependent sells are handled.
- **Corrupted `broker_profiles.json`:** If JSON parsing fails, `load_broker_profiles()` logs a warning in the console and falls back to default configurations rather than crashing startup.
- **Font Rendering Across Operating Systems:** `config.py` specifies `"Segoe UI"`. On Linux or macOS, if `"Segoe UI"` is unavailable, `customtkinter` falls back to a system font automatically, or you can change `FONT_FAMILY` in `config.py`.

---

## Roadmap & Future Enhancements

- Open delivery holdings summary per ticker (remaining shares, average buy price, unrealized P&L with manual/live prices)
- Edit existing trades in place with full re-validation
- Broker deletion/rename support in **Tax Settings**
- Unit test suite (`pytest`) covering FIFO matching, intraday lot matching, chronological validation, and tax formulas