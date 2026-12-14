import flet as ft
from cloud_db import set_setting, add_member, update_member

def open_settings_dialog(page, assoc_name, curr, team_pin, refresh_callback):
    assoc_input = ft.TextField(label="Association / Committee Name", value=assoc_name)
    curr_input = ft.TextField(label="Currency (e.g., INR, SAR)", value=curr)
    pin_input = ft.TextField(label="6-Digit Team PIN (Security Lock)", value=team_pin, max_length=6, keyboard_type=ft.KeyboardType.NUMBER)

    def save_settings(e):
        if assoc_input.value.strip():
            set_setting("assoc_name", assoc_input.value.strip())
        if curr_input.value.strip():
            set_setting("currency", curr_input.value.strip())
        if len(pin_input.value.strip()) == 6 and pin_input.value.strip().isdigit():
            set_setting("team_pin", pin_input.value.strip())
        dlg.open = False
        page.update()
        refresh_callback()

    dlg = ft.AlertDialog(
        title=ft.Text("App & Security Settings"),
        content=ft.Column([
            assoc_input, curr_input, pin_input,
            ft.Text("Note: For internal record-keeping by authorized committee members only.", size=11, color=ft.Colors.GREY_500)
        ], tight=True),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(dlg, 'open', False) or page.update()),
            ft.Button("Save", on_click=save_settings, bgcolor="#0F4C5C", color=ft.Colors.WHITE)
        ]
    )
    page.overlay.append(dlg)
    dlg.open = True
    page.update()

def open_add_member_dialog(page, refresh_callback, edit_member=None):
    is_edit = edit_member is not None
    m_name_in = ft.TextField(label="Full Name", value=edit_member["name"] if is_edit else "")
    m_phone_in = ft.TextField(label="WhatsApp Number (e.g. 9198...)", value=edit_member["phone"] if is_edit else "", keyboard_type=ft.KeyboardType.PHONE)
    m_cat_in = ft.Dropdown(
        label="Category", value=edit_member["category"] if is_edit else "Donors",
        options=[ft.dropdown.Option("Donors"), ft.dropdown.Option("Dependents"), ft.dropdown.Option("Others")]
    )
    m_offer_in = ft.TextField(label="Offer / Details", value=edit_member["offer_info"] if is_edit else "")

    def save_member(e):
        if m_name_in.value and m_name_in.value.strip():
            if is_edit:
                update_member(edit_member["id"], m_name_in.value.strip(), m_phone_in.value.strip(), m_cat_in.value, m_offer_in.value.strip())
            else:
                add_member(m_name_in.value.strip(), m_phone_in.value.strip(), m_cat_in.value, m_offer_in.value.strip())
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
    page.overlay.append(dlg)
    dlg.open = True
    page.update()
