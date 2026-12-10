import flet as ft
import urllib.parse
import webbrowser
from datetime import datetime
from reports_helper import get_setting, get_member_summary, generate_member_image, generate_member_pdf

def build_member_page(page, conn, cursor, m_id, show_home_callback, show_snackbar_callback):
    page.controls.clear()
    curr = get_setting(cursor, "currency")
    assoc_name = get_setting(cursor, "assoc_name")

    cursor.execute("SELECT name, phone, category, offer_info FROM members WHERE id = ?", (m_id,))
    m_name, m_phone, m_cat, m_offer = cursor.fetchone()
    cr, dr, bal, _ = get_member_summary(cursor, m_id)

    def share_image_report(e):
        generate_member_image(m_id, m_name, m_phone, m_cat, m_offer)
        msg = f"*{assoc_name}*\nName: {m_name}\nCredit: {curr} {cr:,.2f}\nDebit: {curr} {dr:,.2f}\n*Balance: {curr} {bal:,.2f}*"
        encoded_msg = urllib.parse.quote(msg)
        phone_clean = "".join(filter(str.isdigit, m_phone or ""))
        wa_url = f"https://wa.me{phone_clean}?text={encoded_msg}" if phone_clean else f"https://wa.me{encoded_msg}"
        webbrowser.open(wa_url)
        show_snackbar_callback("Image Receipt saved & opening WhatsApp!")

    def share_pdf_report(e):
        generate_member_pdf(m_id, m_name, m_phone, m_cat, m_offer)
        show_snackbar_callback("PDF Statement saved in D:\\fab_ledger\\reports")

    report_dialog = ft.AlertDialog(
        title=ft.Text("Share Individual Report"),
        content=ft.Column([
            ft.Text("Choose report format:"),
            ft.Button("Image Receipt + WhatsApp", icon=ft.Icons.IMAGE, bgcolor="#2A9D8F", color=ft.Colors.WHITE, on_click=share_image_report),
            ft.Button("Download PDF Statement", icon=ft.Icons.PICTURE_AS_PDF, bgcolor="#0F4C5C", color=ft.Colors.WHITE, on_click=share_pdf_report),
        ], tight=True, spacing=12),
        actions=[ft.TextButton("Close", on_click=lambda e: setattr(report_dialog, 'open', False) or page.update())]
    )

    def open_report_options(e):
        if report_dialog not in page.overlay:
            page.overlay.append(report_dialog)
        report_dialog.open = True
        page.update()

    top_bar = ft.Container(
        content=ft.Row([
            ft.IconButton(ft.Icons.ARROW_BACK, icon_color=ft.Colors.WHITE, on_click=lambda e: show_home_callback()),
            ft.Column([
                ft.Text(m_name, size=16, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                ft.Text(f"{m_cat} • {m_phone or 'No Phone'}", size=11, color="#A8DADC")
            ], expand=True, spacing=1),
            ft.IconButton(ft.Icons.SHARE, icon_color=ft.Colors.WHITE, tooltip="Share Statement", on_click=open_report_options),
            ft.IconButton(ft.Icons.HOME, icon_color=ft.Colors.WHITE, tooltip="Main Page", on_click=lambda e: show_home_callback()),
        ]),
        bgcolor="#0F4C5C", padding=ft.Padding(5, 8, 8, 8)
    )

    summary_box = ft.Container(
        content=ft.Row([
            ft.Column([
                ft.Text("Total Credit (വരവ്)", size=11, color=ft.Colors.GREY_700),
                ft.Text(f"{curr} {cr:,.2f}", size=14, weight=ft.FontWeight.BOLD, color="#2A9D8F")
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
            ft.VerticalDivider(),
            ft.Column([
                ft.Text("Total Debit (ചെലവ്)", size=11, color=ft.Colors.GREY_700),
                ft.Text(f"{curr} {dr:,.2f}", size=14, weight=ft.FontWeight.BOLD, color="#E63946")
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
            ft.VerticalDivider(),
            ft.Column([
                ft.Text("Balance (ബാക്കി)", size=11, color=ft.Colors.GREY_700),
                ft.Text(f"{curr} {bal:,.2f}", size=15, weight=ft.FontWeight.BOLD, color="#0F4C5C")
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
        ]),
        bgcolor=ft.Colors.WHITE, padding=12, margin=ft.Margin(12, 12, 12, 4), border_radius=10,
        shadow=ft.BoxShadow(blur_radius=3, color=ft.Colors.BLACK_12)
    )

    cursor.execute("SELECT id, type, amount, note, date FROM transactions WHERE member_id = ? ORDER BY id DESC", (m_id,))
    txns = cursor.fetchall()
    txn_list = ft.ListView(expand=True, spacing=8, padding=12)

    def delete_txn(tid):
        cursor.execute("DELETE FROM transactions WHERE id = ?", (tid,))
        conn.commit()
        build_member_page(page, conn, cursor, m_id, show_home_callback, show_snackbar_callback)

    for tid, t_type, amt, note, dt in txns:
        is_cr = (t_type == 'CR')
        txn_list.controls.append(
            ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(dt, size=11, color=ft.Colors.GREY_600),
                        ft.Text(note if note else ("Received (വരവ്)" if is_cr else "Paid (ചെലവ്)"), size=14, weight=ft.FontWeight.W_500)
                    ], expand=True),
                    ft.Text(f"{'+ ' if is_cr else '- '}{curr} {amt:,.2f}", color="#2A9D8F" if is_cr else "#E63946", weight=ft.FontWeight.BOLD, size=15),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=18, icon_color=ft.Colors.GREY_400, on_click=lambda e, x=tid: delete_txn(x))
                ]),
                padding=10, bgcolor=ft.Colors.WHITE, border_radius=8
            )
        )

    def open_txn_dialog(t_type):
        amt_in = ft.TextField(label=f"Amount ({curr})", keyboard_type=ft.KeyboardType.NUMBER)
        note_in = ft.TextField(label="Description / Note")

        def save_txn(e):
            try:
                val = float(amt_in.value)
                if val > 0:
                    now = datetime.now().strftime("%d/%m/%Y %I:%M %p")
                    cursor.execute("INSERT INTO transactions (member_id, type, amount, note, date) VALUES (?, ?, ?, ?, ?)",
                                   (m_id, t_type, val, note_in.value.strip(), now))
                    conn.commit()
                    t_dialog.open = False
                    page.update()
                    build_member_page(page, conn, cursor, m_id, show_home_callback, show_snackbar_callback)
            except (ValueError, TypeError):
                pass

        title_t = "Credit / Received (വരവ്)" if t_type == 'CR' else "Debit / Paid (ചെലവ്)"
        btn_c = "#2A9D8F" if t_type == 'CR' else "#E63946"

        t_dialog = ft.AlertDialog(
            title=ft.Text(title_t),
            content=ft.Column([amt_in, note_in], tight=True),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: setattr(t_dialog, 'open', False) or page.update()),
                ft.Button("Save", on_click=save_txn, bgcolor=btn_c, color=ft.Colors.WHITE)
            ]
        )
        if t_dialog not in page.overlay:
            page.overlay.append(t_dialog)
        t_dialog.open = True
        page.update()

    bottom_btns = ft.Container(
        content=ft.Row([
            ft.Button("CREDIT / വരവ് (+)", bgcolor="#2A9D8F", color=ft.Colors.WHITE, expand=True, height=45, on_click=lambda e: open_txn_dialog('CR')),
            ft.Button("DEBIT / ചെലവ് (-)", bgcolor="#E63946", color=ft.Colors.WHITE, expand=True, height=45, on_click=lambda e: open_txn_dialog('DR')),
        ], spacing=12),
        padding=12, bgcolor=ft.Colors.WHITE
    )

    page.add(top_bar, summary_box, txn_list, bottom_btns)
    page.update()
