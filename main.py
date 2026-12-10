import flet as ft

def open_settings_dialog(page, cursor, conn, assoc_name, curr, refresh_callback):
    assoc_input = ft.TextField(label="Association / Business Name", value=assoc_name)
    curr_input = ft.TextField(label="Currency (e.g., SAR, ₹, AED)", value=curr)

    def save_settings(e):
        if assoc_input.value.strip():
            cursor.execute("REPLACE INTO settings (key, value) VALUES ('assoc_name', ?)", (assoc_input.value.strip(),))
        if curr_input.value.strip():
            cursor.execute("REPLACE INTO settings (key, value) VALUES ('currency', ?)", (curr_input.value.strip(),))
        conn.commit()
        dlg.open = False
        page.update()
        refresh_callback()

    dlg = ft.AlertDialog(
        title=ft.Text("App Settings"),
        content=ft.Column([assoc_input, curr_input], tight=True),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(dlg, 'open', False) or page.update()),
            ft.Button("Save", on_click=save_settings, bgcolor="#0F4C5C", color=ft.Colors.WHITE)
        ]
    )
    if dlg not in page.overlay:
        page.overlay.append(dlg)
    dlg.open = True
    page.update()

def open_add_member_dialog(page, cursor, conn, refresh_callback):
    m_name_in = ft.TextField(label="Name (പേര്)")
    m_phone_in = ft.TextField(label="WhatsApp Number (e.g. 9665...)", keyboard_type=ft.KeyboardType.PHONE)
    m_offer_in = ft.TextField(label="Offer / Details (ഉദാ: Offer-25000)")
    m_cat_in = ft.Dropdown(
        label="Category", value="ദാതാക്കൾ",
        options=[ft.dropdown.Option("ദാതാക്കൾ"), ft.dropdown.Option("ആശ്രിതർ"), ft.dropdown.Option("Other")]
    )

    def save_member(e):
        if m_name_in.value and m_name_in.value.strip():
            cursor.execute(
                "INSERT INTO members (name, phone, category, offer_info) VALUES (?, ?, ?, ?)",
                (m_name_in.value.strip(), m_phone_in.value.strip(), m_cat_in.value, m_offer_in.value.strip())
            )
            conn.commit()
            dlg.open = False
            page.update()
            refresh_callback()

    dlg = ft.AlertDialog(
        title=ft.Text("Add New Person"),
        content=ft.Column([m_name_in, m_phone_in, m_cat_in, m_offer_in], tight=True),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(dlg, 'open', False) or page.update()),
            ft.Button("Save", on_click=save_member, bgcolor="#0F4C5C", color=ft.Colors.WHITE)
        ]
    )
    if dlg not in page.overlay:
        page.overlay.append(dlg)
    dlg.open = True
    page.update()
import flet as ft
import sqlite3
from reports_helper import get_setting, get_member_summary, generate_all_reports
from member_view import build_member_page
from home_dialogs import open_settings_dialog, open_add_member_dialog

def init_db():
    conn = sqlite3.connect("fab_ledger.db", check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('assoc_name', 'Fab Ledger Association')")
    cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('currency', 'SAR')")
    cursor.execute("CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT, category TEXT DEFAULT 'ദാതാക്കൾ', offer_info TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, member_id INTEGER, type TEXT, amount REAL, note TEXT, date TEXT)")
    conn.commit()
    return conn

def main(page: ft.Page):
    page.title = "Fab Ledger"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F0F4F8"
    page.window.width = 430
    page.window.height = 820
    page.padding = 0

    conn = init_db()
    cursor = conn.cursor()
    state = {"search": "", "category": "All", "hide_total": False}

    def show_snackbar(msg):
        page.snack_bar = ft.SnackBar(ft.Text(msg))
        page.snack_bar.open = True
        page.update()

    def show_home():
        page.controls.clear()
        assoc_name = get_setting(cursor, "assoc_name")
        curr = get_setting(cursor, "currency")

        header = ft.Container(
            content=ft.Row([
                ft.Image(src="icon.png", width=42, height=42, border_radius=8),
                ft.Column([
                    ft.Text(assoc_name, size=16, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text("Fab Ledger Account Book", size=11, color="#A8DADC")
                ], expand=True, spacing=2),
                ft.IconButton(ft.Icons.SETTINGS, icon_color=ft.Colors.WHITE, on_click=lambda e: open_settings_dialog(page, cursor, conn, assoc_name, curr, show_home))
            ]),
            bgcolor="#0F4C5C", padding=ft.Padding(15, 12, 10, 12)
        )

        search_bar = ft.Container(
            content=ft.Row([
                ft.TextField(
                    hint_text="Search Name, Phone...", value=state["search"],
                    on_change=lambda e: (state.update({"search": e.control.value.lower()}), show_home()),
                    height=40, text_size=13, content_padding=10, bgcolor=ft.Colors.WHITE, border_radius=8, expand=True
                ),
                ft.IconButton(
                    ft.Icons.VISIBILITY_OFF if state["hide_total"] else ft.Icons.VISIBILITY,
                    icon_color=ft.Colors.WHITE, on_click=lambda e: (state.update({"hide_total": not state["hide_total"]}), show_home())
                ),
                ft.IconButton(
                    ft.Icons.PICTURE_AS_PDF, icon_color=ft.Colors.WHITE,
                    on_click=lambda e: (generate_all_reports(), show_snackbar("All Reports saved in D:\\fab_ledger\\reports"))
                )
            ]),
            bgcolor="#1B6578", padding=ft.Padding(12, 6, 8, 8)
        )

        cursor.execute("SELECT id, name, phone, category, offer_info FROM members ORDER BY id ASC")
        all_members = cursor.fetchall()
        total_cr_all, total_dr_all = 0, 0
        member_cards = ft.ListView(expand=True, spacing=8, padding=ft.Padding(12, 10, 12, 10))

        for idx, (m_id, name, phone, cat, offer) in enumerate(all_members, start=1):
            cr, dr, bal, last_dt = get_member_summary(cursor, m_id)
            total_cr_all += cr
            total_dr_all += dr

            if state["category"] != "All" and cat != state["category"]:
                continue
            if state["search"] and (state["search"] not in name.lower() and state["search"] not in (phone or "").lower()):
                continue

            bal_color = "#2A9D8F" if bal >= 0 else "#E63946"
            member_cards.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Container(content=ft.Text(f"{idx:02d}", weight=ft.FontWeight.BOLD, color="#0F4C5C", size=14), width=36, height=36, bgcolor="#E0F2F1", border_radius=18, alignment=ft.Alignment(0, 0)),
                        ft.Column([
                            ft.Text(f"{name}" + (f" - {offer}" if offer else ""), weight=ft.FontWeight.BOLD, size=14, color="#1D3557", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Row([
                                ft.Text(f"Cr: {cr:,.0f}", size=11, color="#2A9D8F", weight=ft.FontWeight.W_600),
                                ft.Text("|", size=11, color=ft.Colors.GREY_400),
                                ft.Text(f"Dr: {dr:,.0f}", size=11, color="#E63946", weight=ft.FontWeight.W_600),
                                ft.Text(f"• {last_dt[:11]}", size=10, color=ft.Colors.GREY_600)
                            ], spacing=5)
                        ], expand=True, spacing=3),
                        ft.Column([
                            ft.Text(f"{bal:,.0f}" if not state["hide_total"] else "***", weight=ft.FontWeight.BOLD, size=15, color=bal_color),
                            ft.Text(cat, size=10, color=ft.Colors.GREY_700)
                        ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2)
                    ], spacing=10),
                    padding=10, bgcolor=ft.Colors.WHITE, border_radius=10, shadow=ft.BoxShadow(blur_radius=3, color=ft.Colors.BLACK_12),
                    on_click=lambda e, mid=m_id: build_member_page(page, conn, cursor, mid, show_home, show_snackbar)
                )
            )

        cat_row = ft.Container(
            content=ft.Row([
                ft.Button(c, bgcolor="#0F4C5C" if state["category"] == c else ft.Colors.WHITE, color=ft.Colors.WHITE if state["category"] == c else "#0F4C5C", height=34, on_click=lambda e, cname=c: (state.update({"category": cname}), show_home()))
                for c in ["All", "ദാതാക്കൾ", "ആശ്രിതർ", "Other"]
            ], scroll=ft.ScrollMode.AUTO, spacing=8),
            padding=ft.Padding(12, 4, 12, 4)
        )

        net_all = total_cr_all - total_dr_all
        bottom_bar = ft.Container(
            content=ft.Column([
                ft.Row([ft.Text("Net Balance:", size=13, color=ft.Colors.GREY_700), ft.Text(f"{curr} {net_all:,.2f}" if not state["hide_total"] else "******", size=17, weight=ft.FontWeight.BOLD, color="#0F4C5C")], alignment=ft.MainAxisAlignment.CENTER),
                ft.Divider(height=6),
                ft.Row([
                    ft.Column([ft.Text("Total Credit", size=11, color=ft.Colors.GREY_700), ft.Text(f"{total_cr_all:,.0f}" if not state["hide_total"] else "***", size=14, weight=ft.FontWeight.BOLD, color="#2A9D8F")], expand=True),
                    ft.Column([ft.Text("Total Debit", size=11, color=ft.Colors.GREY_700), ft.Text(f"{total_dr_all:,.0f}" if not state["hide_total"] else "***", size=14, weight=ft.FontWeight.BOLD, color="#E63946")], expand=True),
                    ft.Button("+ Add Person", bgcolor="#0F4C5C", color=ft.Colors.WHITE, height=42, on_click=lambda e: open_add_member_dialog(page, cursor, conn, show_home))
                ])
            ], spacing=4),
            bgcolor=ft.Colors.WHITE, padding=ft.Padding(15, 10, 15, 12), shadow=ft.BoxShadow(blur_radius=6, color=ft.Colors.BLACK_12)
        )

        page.add(header, search_bar, member_cards, cat_row, bottom_bar)
        page.update()

    show_home()

ft.run(main, assets_dir="assets")
