import customtkinter as ctk

from config import FONT_FAMILY, TASKBAR_OFFSET, WINDOW_HEIGHT, WINDOW_WIDTH
from dashboard import create_dashboard_tab
from database import init_db
from ledger import create_ledger_tab
from tax_settings import create_tax_settings_tab

app = ctk.CTk()
init_db()


def center_window(window, width: int, height: int):
    window.update_idletasks()
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    actual_height = screen_height - TASKBAR_OFFSET
    x = (screen_width // 2) - (width // 2)
    y = (actual_height // 2) - (height // 2)
    window.geometry(f"{width}x{height}+{x}+{y}")


center_window(window=app, width=WINDOW_WIDTH, height=WINDOW_HEIGHT)
app.resizable(False, False)
app.title("FolioTrack")

tabview = ctk.CTkTabview(app, width=(WINDOW_WIDTH - 20), height=(WINDOW_HEIGHT - 20))
tabview.pack(fill="both", padx=0, pady=0, expand=True)

tabview._segmented_button.grid_configure(sticky="ew", padx=0, pady=0)
tabview._segmented_button.configure(
    font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
    height=50,
    corner_radius=10,
)

tab_ledger = tabview.add("Ledger & Entry")
tab_fifo = tabview.add("Realized P&L (FIFO)")
tab_charges = tabview.add("Tax Settings")

broker_dropdown = None


def handle_rates_updated(_broker_name=None, _updated_values=None):
    if broker_dropdown is None:
        return
    names = list(get_broker_profiles().keys())
    if not names:
        return
    current = broker_dropdown.get()
    broker_dropdown.configure(values=names)
    broker_dropdown.set(current if current in names else names[0])


get_broker_profiles = create_tax_settings_tab(
    tab_charges, on_rates_updated=handle_rates_updated
)


def master_refresh():
    refresh_ledger_ui()
    refresh_fifo_ui()


refresh_ledger_ui, broker_dropdown = create_ledger_tab(
    tab_ledger, master_refresh, get_broker_profiles=get_broker_profiles
)
refresh_fifo_ui = create_dashboard_tab(tab_fifo)

if __name__ == "__main__":
    app.mainloop()
