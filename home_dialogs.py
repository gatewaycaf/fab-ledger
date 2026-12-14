import flet as ft

def open_settings_dialog(page, cursor, conn, assoc_name, curr, refresh_callback):
    assoc_input = ft.TextField(label="Association / Business Name", value=assoc_name)
    curr_input = ft.TextField(label="Currency (e.g., SAR, Rs, AED)", value=curr)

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

def open_add_member_dialog(page, cursor, conn, refresh_callback, edit_member=None):
    is_edit = edit_member is not None
    m_name_in = ft.TextField(label="Full Name", value=edit_member[1] if is_edit else "")
    m_phone_in = ft.TextField(label="WhatsApp Number (e.g. 9665...)", value=edit_member[2] if is_edit else "", keyboard_type=ft.KeyboardType.PHONE)
    m_cat_in = ft.Dropdown(
        label="Category", value=edit_member[3] if is_edit else "Donors",
        options=[ft.dropdown.Option("Donors"), ft.dropdown.Option("Dependents"), ft.dropdown.Option("Others")]
    )
    m_offer_in = ft.TextField(label="Offer / Details (e.g. Offer-25000)", value=edit_member[4] if is_edit else "")

    def save_member(e):
        if m_name_in.value and m_name_in.value.strip():
            if is_edit:
                cursor.execute(
                    "UPDATE members SET name = ?, phone = ?, category = ?, offer_info = ? WHERE id = ?",
                    (m_name_in.value.strip(), m_phone_in.value.strip(), m_cat_in.value, m_offer_in.value.strip(), edit_member[0])
                )
            else:
                cursor.execute(
                    "INSERT INTO members (name, phone, category, offer_info) VALUES (?, ?, ?, ?)",
                    (m_name_in.value.strip(), m_phone_in.value.strip(), m_cat_in.value, m_offer_in.value.strip())
                )
            conn.commit()
            dlg.open = False
            page.update()
            refresh_callback()

    dlg = ft.AlertDialog(
        title=ft.Text("Edit Person Details" if is_edit else "Add New Person"),
        content=ft.Column([m_name_in, m_phone_in, m_cat_in, m_offer_in], tight=True),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(dlg, 'open', False) or page.update()),
            ft.Button("Update" if is_edit else "Save", on_click=save_member, bgcolor="#0F4C5C", color=ft.Colors.WHITE)
        ]
    )
    if dlg not in page.overlay:
        page.overlay.append(dlg)
    dlg.open = True
    page.update()
