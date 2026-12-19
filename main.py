import os
import time
import tempfile
import flet as ft
from cloud_db import (
    get_setting, get_all_members, get_all_transactions,
    delete_member, sync_in_background, export_backup_json, import_backup_json
)
from reports_helper import calc_summary, generate_all_reports
from member_view import build_member_page
from home_dialogs import open_settings_dialog, open_add_member_dialog

def main(page: ft.Page):
    page.title = "Fab Ledger"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    state = {"search": "", "category": "All", "hide_total": False, "unlocked": False}

    def show_snackbar(msg):
        sb = ft.SnackBar(ft.Text(msg, size=15, color=ft.Colors.WHITE), bgcolor="#0F4C5C")
        page.overlay.append(sb)
        sb.open = True
        page.update()

    import_picker = ft.FilePicker()

    async def pick_import_file(e):
        files = await import_picker.pick_files(allowed_extensions=["json"])
        if not files:
            return
        try:
            with open(files[0].path, "r", encoding="utf-8") as f:
                added_m, added_t = import_backup_json(f.read())
            show_home()
            show_snackbar(f"Restored: {added_m} members, {added_t} entries!")
        except Exception as ex:
            show_snackbar(f"Import Failed: {ex}")

    def toggle_theme(e):
        page.theme_mode = ft.ThemeMode.DARK if page.theme_mode == ft.ThemeMode.LIGHT else ft.ThemeMode.LIGHT
        show_home()
    def show_pin_screen():
        page.controls.clear()
        pin_in = ft.TextField(
            label="Enter 6-Digit Team PIN", password=True, can_reveal_password=True,
            max_length=6, keyboard_type=ft.KeyboardType.NUMBER,
            text_align=ft.TextAlign.CENTER, width=240, autofocus=True
        )
        err_txt = ft.Text("", color="#E63946", size=13)

        def verify_pin(e):
            entered = pin_in.value.strip()
            saved_pin = get_setting("team_pin") or "123456"
            if entered == saved_pin and len(entered) == 6:
                state["unlocked"] = True
                show_home()
                sync_in_background(on_complete=lambda: show_home() if state["unlocked"] else None)
            else:
                err_txt.value = "Invalid Team PIN! Access Denied."
                page.update()

        page.add(
            ft.SafeArea(
                ft.Container(
                    content=ft.Column([
                        ft.Image(src="icon.png", width=85, height=85, border_radius=16),
                        ft.Text("Fab Ledger", size=24, weight=ft.FontWeight.BOLD, color="#0F4C5C"),
                        ft.Text("Authorized Committee Members Only", size=13, color=ft.Colors.GREY_600),
                        ft.Divider(height=15, color=ft.Colors.TRANSPARENT),
                        pin_in,
                        err_txt,
                        ft.Button("Unlock Ledger", icon=ft.Icons.LOCK_OPEN, bgcolor="#0F4C5C", color=ft.Colors.WHITE, width=240, height=46, on_click=verify_pin)
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER, spacing=10),
                    expand=True, alignment=ft.Alignment(0, 0), padding=20
                ),
                expand=True
            )
        )
        page.update()

    def confirm_delete_member(m_id, m_name):
        d_dlg = ft.AlertDialog(
            title=ft.Text("Delete Person"),
            content=ft.Text(f"Delete '{m_name}' and all their entries permanently?"),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: setattr(d_dlg, 'open', False) or page.update()),
                ft.Button("Delete", bgcolor="#E63946", color=ft.Colors.WHITE, on_click=lambda e: (
                    delete_member(m_id),
                    setattr(d_dlg, 'open', False),
                    show_home(),
                    show_snackbar(f"Deleted: {m_name}")
                ))
            ]
        )
        page.overlay.append(d_dlg)
        d_dlg.open = True
        page.update()

    def open_backup_dialog():
        def do_export(e):
            try:
                json_data = export_backup_json()
                fname = f"FabLedger_Backup_{time.strftime('%Y%m%d_%H%M')}.json"
                fpath = os.path.join(tempfile.gettempdir(), fname)
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(json_data)
                try:
                    page.run_task(ft.Share().share_files, [ft.ShareFile(fpath)])
                except Exception:
                    if hasattr(os, "startfile"):
                        os.startfile(fpath)
                show_snackbar(f"Backup Ready: {fname}")
            except Exception as ex:
                show_snackbar(f"Export Error: {ex}")

        async def handle_import_click(e):
            setattr(b_dlg, 'open', False)
            page.update()
            await pick_import_file(e)

        b_dlg = ft.AlertDialog(
            title=ft.Text("Data Backup & Restore"),
            content=ft.Column([
                ft.Text("Export full data as JSON or restore from a backup file:", size=13),
                ft.Button("Export Backup (.json)", icon=ft.Icons.UPLOAD_FILE, bgcolor="#2A9D8F", color=ft.Colors.WHITE, width=230, on_click=do_export),
                ft.Button("Import Backup (.json)", icon=ft.Icons.DOWNLOAD, bgcolor="#0F4C5C", color=ft.Colors.WHITE, width=230, on_click=handle_import_click)
            ], tight=True, spacing=12),
            actions=[ft.TextButton("Close", on_click=lambda e: setattr(b_dlg, 'open', False) or page.update())]
        )
        page.overlay.append(b_dlg)
        b_dlg.open = True
        page.update()
    def manual_sync():
        show_snackbar("Syncing in background...")
        sync_in_background(on_complete=lambda: (show_home(), show_snackbar("Cloud Sync Completed!")))

    def show_home():
        if not state["unlocked"]:
            show_pin_screen()
            return

        page.controls.clear()
        assoc_name = get_setting("assoc_name") or "Fab Ledger"
        curr = get_setting("currency") or "INR"
        team_pin = get_setting("team_pin") or "123456"

        header = ft.Container(
            content=ft.Row([
                ft.Image(src="icon.png", width=38, height=38, border_radius=8),
                ft.Column([
                    ft.Text(assoc_name, size=16, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text("Fast Local + Cloud Sync", size=11, color="#A8DADC")
                ], expand=True, spacing=1),
                ft.IconButton(ft.Icons.CLOUD_SYNC, icon_color=ft.Colors.WHITE, tooltip="Backup / Restore", on_click=lambda e: open_backup_dialog()),
                ft.IconButton(ft.Icons.REFRESH, icon_color=ft.Colors.WHITE, tooltip="Sync Now", on_click=lambda e: manual_sync()),
                ft.IconButton(ft.Icons.DARK_MODE if page.theme_mode == ft.ThemeMode.LIGHT else ft.Icons.LIGHT_MODE, icon_color=ft.Colors.WHITE, on_click=toggle_theme),
                ft.IconButton(ft.Icons.SETTINGS, icon_color=ft.Colors.WHITE, on_click=lambda e: open_settings_dialog(page, assoc_name, curr, team_pin, show_home))
            ], spacing=0),
            bgcolor="#0F4C5C", padding=ft.Padding(10, 10, 4, 10)
        )

        def open_all_report_menu():
            pdf_p, ex_p = generate_all_reports()
            def handle_file(path):
                try:
                    page.run_task(ft.Share().share_files, [ft.ShareFile(path)])
                except Exception:
                    if hasattr(os, "startfile"):
                        os.startfile(path)
                show_snackbar(f"Saved: {os.path.basename(path)}")

            r_dlg = ft.AlertDialog(
                title=ft.Text("All Members Report"),
                content=ft.Column([
                    ft.Text("Select format:"),
                    ft.Button("PDF Report", icon=ft.Icons.PICTURE_AS_PDF, bgcolor="#E63946", color=ft.Colors.WHITE, on_click=lambda e: handle_file(pdf_p)),
                    ft.Button("Excel Report (.xlsx)", icon=ft.Icons.TABLE_CHART, bgcolor="#2A9D8F", color=ft.Colors.WHITE, on_click=lambda e: handle_file(ex_p)),
                ], tight=True, spacing=12),
                actions=[ft.TextButton("Close", on_click=lambda e: setattr(r_dlg, 'open', False) or page.update())]
            )
            page.overlay.append(r_dlg)
            r_dlg.open = True
            page.update()

        search_bar = ft.Container(
            content=ft.Row([
                ft.TextField(hint_text="Search Name, Phone...", value=state["search"], on_change=lambda e: (state.update({"search": e.control.value.lower()}), show_home()), height=42, text_size=14, content_padding=10, bgcolor=ft.Colors.SURFACE, border_radius=8, expand=True),
                ft.IconButton(ft.Icons.VISIBILITY_OFF if state["hide_total"] else ft.Icons.VISIBILITY, icon_color=ft.Colors.WHITE, on_click=lambda e: (state.update({"hide_total": not state["hide_total"]}), show_home())),
                ft.IconButton(ft.Icons.PICTURE_AS_PDF, icon_color=ft.Colors.WHITE, on_click=lambda e: open_all_report_menu())
            ]),
            bgcolor="#1B6578", padding=ft.Padding(12, 6, 8, 8)
        )

        members = get_all_members()
        all_txns = get_all_transactions()
        total_cr_all, total_dr_all = 0, 0
        member_cards = ft.ListView(expand=True, spacing=8, padding=ft.Padding(12, 10, 12, 10))

        for idx, m in enumerate(members, start=1):
            m_id, name, phone, cat, offer = m["id"], m["name"], m["phone"], m["category"], m["offer_info"]
            m_txns = [t for t in all_txns if t["member_id"] == m_id]
            cr, dr, bal, last_dt = calc_summary(m_txns)
            total_cr_all += cr
            total_dr_all += dr
            if state["category"] != "All" and cat != state["category"]:
                continue
            if state["search"] and (state["search"] not in name.lower() and state["search"] not in (phone or "").lower()):
                continue

            member_cards.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Container(content=ft.Text(f"{idx:02d}", weight=ft.FontWeight.BOLD, color="#0F4C5C", size=14), width=34, height=34, bgcolor="#E0F2F1", border_radius=17, alignment=ft.Alignment(0, 0)),
                        ft.Column([
                            ft.Text(f"{name}" + (f" - {offer}" if offer else ""), weight=ft.FontWeight.BOLD, size=15, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Row([
                                ft.Text(f"Cr: {cr:,.0f}", size=11, color="#2A9D8F", weight=ft.FontWeight.W_600),
                                ft.Text("|", size=11, color=ft.Colors.GREY_400),
                                ft.Text(f"Dr: {dr:,.0f}", size=11, color="#E63946", weight=ft.FontWeight.W_600),
                                ft.Text(f"• {last_dt[:10]}", size=10, color=ft.Colors.GREY_500)
                            ], spacing=3)
                        ], expand=True, spacing=2),
                        ft.Column([
                            ft.Text(f"{bal:,.0f}" if not state["hide_total"] else "***", weight=ft.FontWeight.BOLD, size=15, color="#2A9D8F" if bal >= 0 else "#E63946"),
                            ft.Text(cat, size=10, color=ft.Colors.GREY_500)
                        ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2),
                        ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_size=19, icon_color="#4CC9F0", on_click=lambda e, r=m: open_add_member_dialog(page, show_home, r)),
                        ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=19, icon_color="#E63946", on_click=lambda e, mid=m_id, mname=name: confirm_delete_member(mid, mname))
                    ], spacing=4),
                    padding=ft.Padding(10, 8, 2, 8), bgcolor=ft.Colors.SURFACE, border_radius=10,
                    on_click=lambda e, mid=m_id: build_member_page(page, mid, show_home, show_snackbar)
                )
            )

        is_dark = page.theme_mode == ft.ThemeMode.DARK
        cat_row = ft.Container(
            content=ft.Row([
                ft.Button(
                    c,
                    bgcolor="#0F4C5C" if state["category"] == c else ("#1E293B" if is_dark else ft.Colors.SURFACE),
                    color=ft.Colors.WHITE if state["category"] == c else ("#A8DADC" if is_dark else "#0F4C5C"),
                    height=36,
                    on_click=lambda e, cname=c: (state.update({"category": cname}), show_home())
                )
                for c in ["All", "Donors", "Dependents", "Others"]
            ], scroll=ft.ScrollMode.AUTO, spacing=8),
            padding=ft.Padding(12, 4, 12, 4)
        )
        bottom_bar = ft.Container(
            content=ft.Column([
                ft.Row([ft.Text("Net Balance:", size=14), ft.Text(f"{curr} {(total_cr_all - total_dr_all):,.2f}" if not state["hide_total"] else "******", size=18, weight=ft.FontWeight.BOLD, color="#4CC9F0")], alignment=ft.MainAxisAlignment.CENTER),
                ft.Divider(height=6),
                ft.Row([
                    ft.Column([ft.Text("Total Credit", size=12), ft.Text(f"{total_cr_all:,.0f}" if not state["hide_total"] else "***", size=16, weight=ft.FontWeight.BOLD, color="#2A9D8F")], expand=True),
                    ft.Column([ft.Text("Total Debit", size=12), ft.Text(f"{total_dr_all:,.0f}" if not state["hide_total"] else "***", size=16, weight=ft.FontWeight.BOLD, color="#E63946")], expand=True),
                    ft.Button("+ Add Person", bgcolor="#0F4C5C", color=ft.Colors.WHITE, height=45, on_click=lambda e: open_add_member_dialog(page, show_home))
                ])
            ], spacing=4),
            bgcolor=ft.Colors.SURFACE, padding=ft.Padding(15, 10, 15, 12)
        )

        page.add(ft.SafeArea(ft.Column([header, search_bar, member_cards, cat_row, bottom_bar], expand=True, spacing=0), expand=True))
        page.update()

    show_home()

if os.name == "nt":
    ft.run(main, view=ft.AppView.WEB_BROWSER, assets_dir=os.path.join(os.path.dirname(__file__), "assets"))
else:
    ft.run(main, assets_dir=os.path.join(os.path.dirname(__file__), "assets"))
