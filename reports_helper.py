import os
import sqlite3
from datetime import datetime
from PIL import Image, ImageDraw
from fpdf import FPDF
import openpyxl

os.makedirs("reports", exist_ok=True)

def get_db_conn():
    return sqlite3.connect("fab_ledger.db", check_same_thread=False)

def get_setting(cursor, key):
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    return row[0] if row else ""

def get_member_summary(cursor, m_id):
    cursor.execute("SELECT type, amount, date FROM transactions WHERE member_id = ? ORDER BY id DESC", (m_id,))
    rows = cursor.fetchall()
    cr = sum(r[1] for r in rows if r[0] == 'CR')
    dr = sum(r[1] for r in rows if r[0] == 'DR')
    last_date = rows[0][2] if rows else "No entries"
    return cr, dr, (cr - dr), last_date

def generate_member_image(m_id, m_name, m_phone, m_cat, m_offer):
    conn = get_db_conn()
    cursor = conn.cursor()
    assoc_name = get_setting(cursor, "assoc_name")
    curr = get_setting(cursor, "currency")
    cr, dr, bal, _ = get_member_summary(cursor, m_id)
    cursor.execute("SELECT type, amount, note, date FROM transactions WHERE member_id = ? ORDER BY id DESC LIMIT 12", (m_id,))
    txns = cursor.fetchall()

    W, H = 700, 520 + (len(txns) * 45)
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 130], fill="#0F4C5C")
    if os.path.exists("assets/icon.png"):
        try:
            logo = Image.open("assets/icon.png").convert("RGBA").resize((80, 80))
            img.paste(logo, (25, 25), logo)
        except Exception:
            pass

    draw.text((125, 35), assoc_name[:35], fill="#FFFFFF")
    draw.text((125, 70), f"Member Statement | {datetime.now().strftime('%d %b %Y')}", fill="#A8DADC")
    draw.rectangle([25, 150, W-25, 270], fill="#F1FAEE", outline="#457B9D", width=2)
    draw.text((45, 165), f"Name: {m_name}  ({m_cat})", fill="#1D3557")
    draw.text((45, 195), f"Phone: {m_phone or 'N/A'}   |   Details: {m_offer or 'N/A'}", fill="#457B9D")
    draw.text((45, 230), f"Total Credit: {curr} {cr:,.2f}   |   Total Debit: {curr} {dr:,.2f}", fill="#1D3557")
    draw.rectangle([25, 285, W-25, 345], fill="#E63946" if bal < 0 else "#2A9D8F")
    draw.text((45, 305), f"NET BALANCE: {curr} {bal:,.2f}", fill="#FFFFFF")

    y = 370
    draw.text((30, y), "Date", fill="#1D3557")
    draw.text((250, y), "Details", fill="#1D3557")
    draw.text((520, y), "Amount", fill="#1D3557")
    draw.line([25, y+25, W-25, y+25], fill="#CCCCCC", width=2)
    y += 40

    for t_type, amt, note, dt in txns:
        color = "#2A9D8F" if t_type == 'CR' else "#E63946"
        prefix = "+ " if t_type == 'CR' else "- "
        draw.text((30, y), dt[:17], fill="#333333")
        draw.text((250, y), (note[:22] if note else t_type), fill="#333333")
        draw.text((520, y), f"{prefix}{curr} {amt:,.2f}", fill=color)
        y += 40

    draw.text((25, H - 40), "Generated via Fab Ledger App", fill="#888888")
    filename = f"reports/Statement_{m_name.replace(' ', '_')}.png"
    img.save(filename)
    return os.path.abspath(filename)

def generate_member_pdf(m_id, m_name, m_phone, m_cat, m_offer):
    conn = get_db_conn()
    cursor = conn.cursor()
    assoc_name = get_setting(cursor, "assoc_name")
    curr = get_setting(cursor, "currency")
    cr, dr, bal, _ = get_member_summary(cursor, m_id)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, assoc_name, ln=True, align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, f"Individual Account Statement - {datetime.now().strftime('%d %b %Y')}", ln=True, align="C")
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"Member Name: {m_name}", ln=True)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"Phone: {m_phone} | Category: {m_cat} | Offer/Info: {m_offer}", ln=True)
    pdf.cell(0, 8, f"Total Credit: {curr} {cr:,.2f}  |  Total Debit: {curr} {dr:,.2f}  |  Balance: {curr} {bal:,.2f}", ln=True)
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(50, 8, "Date", border=1)
    pdf.cell(80, 8, "Description", border=1)
    pdf.cell(25, 8, "Type", border=1)
    pdf.cell(35, 8, f"Amount ({curr})", border=1, ln=True)
    pdf.set_font("Helvetica", "", 10)
    cursor.execute("SELECT type, amount, note, date FROM transactions WHERE member_id = ? ORDER BY id DESC", (m_id,))
    for t_type, amt, note, dt in cursor.fetchall():
        pdf.cell(50, 8, dt, border=1)
        pdf.cell(80, 8, note[:35] if note else "-", border=1)
        pdf.cell(25, 8, "Credit" if t_type == 'CR' else "Debit", border=1)
        pdf.cell(35, 8, f"{amt:,.2f}", border=1, ln=True)
    filename = f"reports/Statement_{m_name.replace(' ', '_')}.pdf"
    pdf.output(filename)
    return os.path.abspath(filename)

def generate_all_reports():
    conn = get_db_conn()
    cursor = conn.cursor()
    assoc_name = get_setting(cursor, "assoc_name")
    curr = get_setting(cursor, "currency")
    cursor.execute("SELECT id, name, phone, category, offer_info FROM members ORDER BY id ASC")
    members = cursor.fetchall()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Members Report"
    ws.append([assoc_name])
    ws.append([f"All Members Summary Report - {datetime.now().strftime('%d %b %Y')}"])
    ws.append([])
    ws.append(["No", "Name", "Phone", "Category", "Offer/Info", f"Total Credit ({curr})", f"Total Debit ({curr})", f"Balance ({curr})"])

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, f"{assoc_name} - All Members Report", ln=True, align="C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(12, 8, "No", border=1)
    pdf.cell(65, 8, "Name", border=1)
    pdf.cell(35, 8, "Credit", border=1)
    pdf.cell(35, 8, "Debit", border=1)
    pdf.cell(40, 8, f"Balance ({curr})", border=1, ln=True)
    pdf.set_font("Helvetica", "", 9)

    for idx, (m_id, name, phone, cat, offer) in enumerate(members, start=1):
        cr, dr, bal, _ = get_member_summary(cursor, m_id)
        ws.append([f"{idx:02d}", name, phone, cat, offer, cr, dr, bal])
        pdf.cell(12, 8, f"{idx:02d}", border=1)
        pdf.cell(65, 8, name[:30], border=1)
        pdf.cell(35, 8, f"{cr:,.2f}", border=1)
        pdf.cell(35, 8, f"{dr:,.2f}", border=1)
        pdf.cell(40, 8, f"{bal:,.2f}", border=1, ln=True)

    excel_path = os.path.abspath("reports/All_Members_Report.xlsx")
    pdf_path = os.path.abspath("reports/All_Members_Report.pdf")
    wb.save(excel_path)
    pdf.output(pdf_path)
    return excel_path, pdf_path
