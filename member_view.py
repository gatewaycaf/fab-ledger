import os
import flet as ft
import urllib.parse
from datetime import datetime
from cloud_db import get_setting, get_member, get_member_transactions, add_transaction, update_transaction, delete_transaction
from reports_helper import calc_summary, generate_member_reports, generate_receipt_image

def build_member_page(page, m_id, show_home_callback, show_snackbar_callback):
    page.controls.clear()
    curr = get_setting("currency")
    assoc_name = get_setting("assoc_name")

    m = get_member(m_id)
    if not m:
        show_home_callback()
        return

    m_name, m_phone, m_cat, m_offer = m["name"], m["phone"], m["category"], m["offer_info"]
    txns = get_member_transactions(m_id)
    cr, dr, bal, _ = calc_summary(txns)

    def share_whatsapp(e):
        today_str = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        msg = (
            f"*{assoc_name}*\n"
            f"Date: {today_str}\n"
            f"Name: {m_name}\n"
            f"Total Credit: {curr} {cr:,.2f}\n"
            f"Total Debit: {curr} {dr:,.2f}\n"
            f"*Net Balance: {curr} {bal:,.2f}*\n\n"
            f"_With Thanks,_\n*{assoc_name}*"
        )
        encoded = urllib.parse.quote(msg)
        phone_clean = "".join(filter(str.isdigit, m_phone or ""))
        s = chr(47)
        target_url = f"https:{s}{s}wa.me{s}{phone_clean}?text={encoded}" if phone_clean else f"https:{s}{s}wa.me{s}?text={encoded}"
        page.run_task(ft.UrlLauncher().launch_url, target_url)

    def share_file_android(filepath):
        try:
            page.run_task(ft.Share().share_files, [ft.ShareFile(filepath)])
        except Exception:
            if hasattr(os, "startfile"):
                os.startfile(filepath)
        show_snackbar_callback(f"Saved: {os.path.basename(filepath)}")

    def show_receipt_preview(img_path, b64_str):
        img_dlg = ft.AlertDialog(
            title=ft.Text("Receipt Preview"),
            content=ft.Column([
                ft.Image(src_base64=b64_str, width=320, fit=ft.BoxFit.CONTAIN, border_radius=8),
                ft.Text(f"Saved: {os.path.basename(img_path)}", size=11, color=ft.Colors.GREY_500)
            ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            actions=[
                ft.TextButton("Close", on_click=lambda e: setattr(img_dlg, 'open', False) or page.update()),
                ft.Button("Share Image", icon=ft.Icons.SHARE, bgcolor="#2A9D8F", color=ft.Colors.WHITE, on_click=lambda e: share_file_android(img_path))
            ]
        )
        page.overlay.append(img_dlg)
        img_dlg.open = True
        page.update()

    def open_personal_report(e):
        pdf_p, ex_p = generate_member_reports(m_id, m_name, m_phone, m_cat, m_offer)
        img_p, b64_str = generate_receipt_image(m_id, m_name, m_phone, m_cat, m_offer)

        p_dlg = ft.AlertDialog(
            title=ft.Text(f"{m_name} - Statement"),
            content=ft.Column([
                ft.Text("Select format:"),
                ft.Button("View & Share Receipt Image", icon=ft.Icons.IMAGE, bgcolor="#0F4C5C", color=ft.Colors.WHITE, on_click=lambda e: (setattr(p_dlg, 'open', False), show_receipt_preview(img_p, b64_str))),
                ft.Button("PDF Statement", icon=ft.Icons.PICTURE_AS_PDF, bgcolor="#E63946", color=ft.Colors.WHITE, on_click=lambda e: share_file_android(pdf_p)),
                ft.Button("Excel Statement (.xlsx)", icon=ft.Icons.TABLE_CHART, bgcolor="#2A9D8F", color=ft.Colors.WHITE, on_click=lambda e: share_file_android(ex_p)),
            ], tight=True, spacing=10),
            actions=[ft.TextButton("Close", on_click=lambda e: setattr(p_dlg, 'open', False) or page.update())]
        )
        page.overlay.append(p_dlg)
        p_dlg.open = True
        page.update()

    def confirm_delete(tid, amt, note):
        c_dlg = ft.AlertDialog(
            title=ft.Text("Confirm Delete"),
            content=ft.Text(f"Delete this entry ({curr} {float(amt):,.2f} - {note or 'No note'})?"),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: setattr(c_dlg, 'open', False) or page.update()),
                ft.Button("Delete", bgcolor="#E63946", color=ft.Colors.WHITE, on_click=lambda e: (
                    delete_transaction(tid),
                    setattr(c_dlg, 'open', False),
                    page.update(),
                    build_member_page(page, m_id, show_home_callback, show_snackbar_callback)
                ))
            ]
        )
        page.overlay.append(c_dlg)
        c_dlg.open = True
        page.update()

    def open_txn_dialog(t_type, edit_row=None):
        is_edit = edit_row is not None
        now_str = edit_row["date"] if is_edit else datetime.now().strftime("%d/%m/%Y %I:%M %p")
        type_dd = ft.Dropdown(
            label="Type", value=edit_row["type"] if is_edit else t_type,
            options=[ft.dropdown.Option("CR", "Credit (+)"), ft.dropdown.Option("DR", "Debit (-)")]
        )
        amt_in = ft.TextField(label=f"Amount ({curr})", value=str(edit_row["amount"]) if is_edit else "", keyboard_type=ft.KeyboardType.NUMBER, autofocus=True)
        date_in = ft.TextField(label="Date & Time", value=now_str)
        note_in = ft.TextField(label="Description / Note", value=edit_row["note"] if is_edit else "")

        def save_txn(e):
            try:
                val = float(amt_in.value)
                if val > 0:
                    if is_edit:
                        update_transaction(edit_row["id"], type_dd.value, val, note_in.value.strip(), date_in.value.strip())
                    else:
                        add_transaction(m_id, type_dd.value, val, note_in.value.strip(), date_in.value.strip())
                    t_dialog.open = False
                    page.update()
                    build_member_page(page, m_id, show_home_callback, show_snackbar_callback)
            except (ValueError, TypeError):
                pass

        t_dialog = ft.AlertDialog(
            title=ft.Text("Edit Entry" if is_edit else ("Credit (+)" if t_type == 'CR' else "Debit (-)")),
            content=ft.Column([type_dd, amt_in, date_in, note_in], tight=True),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: setattr(t_dialog, 'open', False) or page.update()),
                ft.Button("Update" if is_edit else "Save", on_click=save_txn, bgcolor="#0F4C5C" if is_edit else ("#2A9D8F" if t_type == 'CR' else "#E63946"), color=ft.Colors.WHITE)
            ]
        )
        page.overlay.append(t_dialog)
        t_dialog.open = True
        page.update()

    top_bar = ft.Container(
        content=ft.Row([
            ft.IconButton(ft.Icons.ARROW_BACK, icon_color=ft.Colors.WHITE, on_click=lambda e: show_home_callback()),
            ft.Column([
                ft.Text(m_name, size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                ft.Text(f"{m_cat} • {m_phone or 'No Phone'}", size=12, color="#A8DADC")
            ], expand=True, spacing=1),
            ft.IconButton(ft.Icons.REFRESH, icon_color=ft.Colors.WHITE, tooltip="Sync", on_click=lambda e: build_member_page(page, m_id, show_home_callback, show_snackbar_callback)),
            ft.IconButton(ft.Icons.SEND, icon_color=ft.Colors.WHITE, tooltip="WhatsApp", on_click=share_whatsapp),
            ft.IconButton(ft.Icons.PICTURE_AS_PDF, icon_color=ft.Colors.WHITE, tooltip="Reports", on_click=open_personal_report),
        ], spacing=0),
        bgcolor="#0F4C5C", padding=ft.Padding(5, 8, 8, 8)
    )

    summary_box = ft.Container(
        content=ft.Row([
            ft.Column([ft.Text("Total Credit", size=12), ft.Text(f"{curr} {cr:,.2f}", size=16, weight=ft.FontWeight.BOLD, color="#2A9D8F")], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
            ft.VerticalDivider(),
            ft.Column([ft.Text("Total Debit", size=12), ft.Text(f"{curr} {dr:,.2f}", size=16, weight=ft.FontWeight.BOLD, color="#E63946")], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
            ft.VerticalDivider(),
            ft.Column([ft.Text("Balance", size=12), ft.Text(f"{curr} {bal:,.2f}", size=17, weight=ft.FontWeight.BOLD, color="#4CC9F0")], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
        ]),
        bgcolor=ft.Colors.SURFACE, padding=14, margin=ft.Margin(12, 12, 12, 4), border_radius=10
    )

    txn_list = ft.ListView(expand=True, spacing=8, padding=12)
    for row in txns:
        tid, t_type, amt, note, dt = row["id"], row["type"], float(row["amount"]), row["note"], row["date"]
        is_cr = (t_type == 'CR')
        txn_list.controls.append(
            ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(dt, size=12, color=ft.Colors.GREY_500),
                        ft.Text(note or ("Credit" if is_cr else "Debit"), size=16, weight=ft.FontWeight.W_500)
                    ], expand=True),
                    ft.Text(f"{'+ ' if is_cr else '- '}{curr} {amt:,.2f}", color="#2A9D8F" if is_cr else "#E63946", weight=ft.FontWeight.BOLD, size=15),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_size=20, icon_color="#4CC9F0", on_click=lambda e, r=row: open_txn_dialog(r["type"], r)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=20, icon_color="#E63946", on_click=lambda e, x=tid, a=amt, n=note: confirm_delete(x, a, n))
                ], spacing=2),
                padding=12, bgcolor=ft.Colors.SURFACE, border_radius=8
            )
        )

    bottom_btns = ft.Container(
        content=ft.Row([
            ft.Button("CREDIT (+)", bgcolor="#2A9D8F", color=ft.Colors.WHITE, expand=True, height=48, on_click=lambda e: open_txn_dialog('CR')),
            ft.Button("DEBIT (-)", bgcolor="#E63946", color=ft.Colors.WHITE, expand=True, height=48, on_click=lambda e: open_txn_dialog('DR')),
        ], spacing=12),
        padding=12, bgcolor=ft.Colors.SURFACE
    )

    page.add(ft.SafeArea(ft.Column([top_bar, summary_box, txn_list, bottom_btns], expand=True, spacing=0), expand=True))
    page.update()
