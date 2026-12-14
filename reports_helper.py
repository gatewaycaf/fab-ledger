from datetime import datetime
from PIL import Image, ImageDraw

def generate_receipt_image(m_id, m_name, m_phone, m_cat, m_offer):
    conn = get_db_conn()
    cursor = conn.cursor()
    assoc_name = safe_pdf_text(get_setting(cursor, "assoc_name"))
    curr = safe_pdf_text(get_setting(cursor, "currency"))
    cr, dr, bal, _ = get_member_summary(cursor, m_id)
    cursor.execute("SELECT type, amount, note, date FROM transactions WHERE member_id = ? ORDER BY id DESC LIMIT 6", (m_id,))
    txns = cursor.fetchall()

    W, H = 650, 460 + (len(txns) * 38)
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Header
    draw.rectangle([0, 0, W, 110], fill="#0F4C5C")
    draw.text((30, 25), assoc_name[:35], fill="#FFFFFF")
    draw.text((30, 62), f"Account Statement  |  Date: {datetime.now().strftime('%d-%m-%Y %I:%M %p')}", fill="#A8DADC")

    # Member Info Box
    draw.rectangle([25, 130, W-25, 240], fill="#F1FAEE", outline="#457B9D", width=2)
    draw.text((40, 145), f"Name: {safe_pdf_text(m_name)}  ({safe_pdf_text(m_cat)})", fill="#1D3557")
    draw.text((40, 175), f"Phone: {m_phone or 'N/A'}   |   Details: {safe_pdf_text(m_offer) or '-'}", fill="#457B9D")
    draw.text((40, 205), f"Total Credit: {curr} {cr:,.2f}    |    Total Debit: {curr} {dr:,.2f}", fill="#1D3557")

    # Net Balance Banner
    draw.rectangle([25, 255, W-25, 305], fill="#2A9D8F" if bal >= 0 else "#E63946")
    draw.text((40, 272), f"NET BALANCE: {curr} {bal:,.2f}", fill="#FFFFFF")

    # Recent Entries
    y = 330
    draw.text((30, y), "Recent Entries:", fill="#0F4C5C")
    y += 30
    for t_type, amt, note, dt in txns:
        col = "#2A9D8F" if t_type == 'CR' else "#E63946"
        sign = "+" if t_type == 'CR' else "-"
        draw.text((30, y), dt[:16], fill="#555555")
        draw.text((220, y), safe_pdf_text(note)[:22] or ("Credit" if t_type == 'CR' else "Debit"), fill="#222222")
        draw.text((470, y), f"{sign} {curr} {amt:,.2f}", fill=col)
        y += 35

    # Footer Message
    draw.line([25, H - 65, W - 25, H - 65], fill="#CCCCCC", width=2)
    draw.text((30, H - 50), f"With Thanks, {assoc_name[:35]}", fill="#0F4C5C")
    draw.text((30, H - 28), "Generated via Fab Ledger App", fill="#888888")

    save_dir = get_save_dir()
    clean_name = "".join(c for c in safe_pdf_text(m_name) if c.isalnum() or c in (' ', '_')).replace(' ', '_') or f"Member_{m_id}"
    img_path = os.path.join(save_dir, f"{clean_name}_Receipt.png")
    img.save(img_path)
    return img_path
