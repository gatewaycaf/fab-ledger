import os
import base64
from datetime import datetime
from PIL import Image, ImageDraw
from fpdf import FPDF
import openpyxl
from cloud_db import get_setting, get_all_members, get_member_transactions, get_all_transactions

def get_save_dir():
    android_dl = "/storage/emulated/0/Download"
    if os.path.exists(android_dl):
        return android_dl
    os.makedirs("reports", exist_ok=True)
    return os.path.abspath("reports")

def calc_summary(txns):
    cr = sum(float(r["amount"]) for r in txns if r["type"] == 'CR')
    dr = sum(float(r["amount"]) for r in txns if r["type"] == 'DR')
    last_date = txns[0]["date"] if txns else "No entries"
    return cr, dr, (cr - dr), last_date

def safe_pdf_text(text):
    clean = str(text or "").encode("latin-1", "ignore").decode("latin-1").strip()
    return clean if clean else "Fab Ledger"

def generate_member_reports(m_id, m_name, m_phone, m_cat, m_offer):
    assoc_name = safe_pdf_text(get_setting("assoc_name"))
    curr = safe_pdf_text(get_setting("currency"))
    txns = get_member_transactions(m_id)
    cr, dr, bal, _ = calc_summary(txns)

    save_dir = get_save_dir()
    clean_name = "".join(c for c in safe_pdf_text(m_name) if c.isalnum() or c in (' ', '_')).replace(' ', '_') or f"Member_{m_id}"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, assoc_name, new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, f"Statement: {safe_pdf_text(m_name)} ({safe_pdf_text(m_cat)})", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.cell(0, 8, f"Credit: {curr} {cr:,.2f} | Debit: {curr} {dr:,.2f} | Balance: {curr} {bal:,.2f}", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 10)
    for h, w in [("Date", 50), ("Details", 80), ("Type", 25), (f"Amt ({curr})", 35)]:
        pdf.cell(w, 8, h, border=1, new_x="LMARGIN" if h.startswith("Amt") else "RIGHT", new_y="NEXT" if h.startswith("Amt") else "TOP")
    pdf.set_font("Helvetica", "", 10)
    for r in txns:
        pdf.cell(50, 8, safe_pdf_text(r["date"]), border=1)
        pdf.cell(80, 8, safe_pdf_text(r["note"])[:35] or "-", border=1)
        pdf.cell(25, 8, "Credit" if r["type"] == 'CR' else "Debit", border=1)
        pdf.cell(35, 8, f"{float(r['amount']):,.2f}", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf_path = os.path.join(save_dir, f"{clean_name}_Statement.pdf")
    pdf.output(pdf_path)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([get_setting("assoc_name")])
    ws.append([f"Member: {m_name}", f"Category: {m_cat}", f"Balance: {curr} {bal:,.2f}"])
    ws.append(["Date", "Details", "Type", f"Amount ({curr})"])
    for r in txns:
        ws.append([r["date"], r["note"] or "-", "Credit" if r["type"] == 'CR' else "Debit", float(r["amount"])])

    ex_path = os.path.join(save_dir, f"{clean_name}_Statement.xlsx")
    wb.save(ex_path)
    return pdf_path, ex_path

def generate_all_reports():
    assoc_name = safe_pdf_text(get_setting("assoc_name"))
    curr = safe_pdf_text(get_setting("currency"))
    members = get_all_members()
    all_txns = get_all_transactions()
    save_dir = get_save_dir()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([get_setting("assoc_name")])
    ws.append(["No", "Name", "Phone", "Category", "Offer", f"Credit ({curr})", f"Debit ({curr})", f"Balance ({curr})"])

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, f"{assoc_name} - Summary Report", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 9)
    for h, w in [("No", 12), ("Name", 65), ("Credit", 35), ("Debit", 35), (f"Bal ({curr})", 40)]:
        pdf.cell(w, 8, h, border=1, new_x="LMARGIN" if h.startswith("Bal") else "RIGHT", new_y="NEXT" if h.startswith("Bal") else "TOP")
    pdf.set_font("Helvetica", "", 9)

    for idx, m in enumerate(members, start=1):
        m_txns = [t for t in all_txns if t["member_id"] == m["id"]]
        cr, dr, bal, _ = calc_summary(m_txns)
        ws.append([f"{idx:02d}", m["name"], m["phone"], m["category"], m["offer_info"], cr, dr, bal])
        pdf.cell(12, 8, f"{idx:02d}", border=1)
        pdf.cell(65, 8, safe_pdf_text(m["name"])[:30], border=1)
        pdf.cell(35, 8, f"{cr:,.2f}", border=1)
        pdf.cell(35, 8, f"{dr:,.2f}", border=1)
        pdf.cell(40, 8, f"{bal:,.2f}", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf_path = os.path.join(save_dir, "All_Members_Report.pdf")
    ex_path = os.path.join(save_dir, "All_Members_Report.xlsx")
    pdf.output(pdf_path)
    wb.save(ex_path)
    return pdf_path, ex_path

def generate_receipt_image(m_id, m_name, m_phone, m_cat, m_offer):
    assoc_name = safe_pdf_text(get_setting("assoc_name"))
    curr = safe_pdf_text(get_setting("currency"))
    txns = get_member_transactions(m_id)[:6]
    cr, dr, bal, _ = calc_summary(get_member_transactions(m_id))

    W, H = 650, 460 + (len(txns) * 38)
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, W, 110], fill="#0F4C5C")
    draw.text((30, 25), assoc_name[:35], fill="#FFFFFF")
    draw.text((30, 62), f"Account Statement  |  Date: {datetime.now().strftime('%d-%m-%Y %I:%M %p')}", fill="#A8DADC")

    draw.rectangle([25, 130, W-25, 240], fill="#F1FAEE", outline="#457B9D", width=2)
    draw.text((40, 145), f"Name: {safe_pdf_text(m_name)}  ({safe_pdf_text(m_cat)})", fill="#1D3557")
    draw.text((40, 175), f"Phone: {m_phone or 'N/A'}   |   Details: {safe_pdf_text(m_offer) or '-'}", fill="#457B9D")
    draw.text((40, 205), f"Total Credit: {curr} {cr:,.2f}    |    Total Debit: {curr} {dr:,.2f}", fill="#1D3557")

    draw.rectangle([25, 255, W-25, 305], fill="#2A9D8F" if bal >= 0 else "#E63946")
    draw.text((40, 272), f"NET BALANCE: {curr} {bal:,.2f}", fill="#FFFFFF")

    y = 330
    draw.text((30, y), "Recent Entries:", fill="#0F4C5C")
    y += 30
    for r in txns:
        col = "#2A9D8F" if r["type"] == 'CR' else "#E63946"
        sign = "+" if r["type"] == 'CR' else "-"
        draw.text((30, y), r["date"][:16], fill="#555555")
        draw.text((220, y), safe_pdf_text(r["note"])[:22] or ("Credit" if r["type"] == 'CR' else "Debit"), fill="#222222")
        draw.text((470, y), f"{sign} {curr} {float(r['amount']):,.2f}", fill=col)
        y += 35

    draw.line([25, H - 65, W - 25, H - 65], fill="#CCCCCC", width=2)
    draw.text((30, H - 50), f"With Thanks, {assoc_name[:35]}", fill="#0F4C5C")
    draw.text((30, H - 28), "For internal committee record-keeping only", fill="#888888")

    save_dir = get_save_dir()
    clean_name = "".join(c for c in safe_pdf_text(m_name) if c.isalnum() or c in (' ', '_')).replace(' ', '_') or f"Member_{m_id}"
    img_path = os.path.join(save_dir, f"{clean_name}_Receipt.png")
    img.save(img_path)

    with open(img_path, "rb") as f:
        b64_str = base64.b64encode(f.read()).decode("utf-8")
    return img_path, b64_str
