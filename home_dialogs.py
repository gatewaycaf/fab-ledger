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
