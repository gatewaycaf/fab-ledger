import sqlite3
import json
import time
import threading
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

PROJECT_ID = "ttixckrezrrrgoqixohw"
SUPABASE_URL = "https://" + PROJECT_ID + ".supabase.co/rest/v1"
SUPABASE_KEY = "sb_publishable_w7LVZgLrZKed8XDEsEO2Qg_PUcj_7By"

session = requests.Session()
session.verify = False
session.headers.update({
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
})

_sync_lock = threading.Lock()

def get_local_db():
    conn = sqlite3.connect("fab_offline_sync.db", check_same_thread=False)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('assoc_name', 'Fab Ledger Association'), ('currency', 'INR'), ('team_pin', '123456')")
    c.execute("CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, category TEXT, offer_info TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY, member_id INTEGER, type TEXT, amount REAL, note TEXT, date TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS sync_queue (qid INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT, payload TEXT)")
    conn.commit()
    return conn

def sync_now(on_complete=None):
    if not _sync_lock.acquire(blocking=False):
        return
    conn = get_local_db()
    c = conn.cursor()
    try:
        c.execute("SELECT qid, action, payload FROM sync_queue ORDER BY qid ASC")
        for qid, action, payload_str in c.fetchall():
            p = json.loads(payload_str)
            ok = False
            if action == "set_setting":
                r = session.post(f"{SUPABASE_URL}/settings", headers={"Prefer": "resolution=merge-duplicates"}, json=p, timeout=5)
                ok = r.status_code in (200, 201, 204)
            elif action == "add_member":
                r = session.post(f"{SUPABASE_URL}/members", json=p, timeout=5)
                ok = r.status_code in (200, 201)
            elif action == "update_member":
                r = session.patch(f"{SUPABASE_URL}/members?id=eq.{p['id']}", json=p["data"], timeout=5)
                ok = r.status_code in (200, 204)
            elif action == "delete_member":
                r = session.delete(f"{SUPABASE_URL}/members?id=eq.{p['id']}", timeout=5)
                ok = r.status_code in (200, 204)
            elif action == "add_txn":
                r = session.post(f"{SUPABASE_URL}/transactions", json=p, timeout=5)
                ok = r.status_code in (200, 201)
            elif action == "update_txn":
                r = session.patch(f"{SUPABASE_URL}/transactions?id=eq.{p['id']}", json=p["data"], timeout=5)
                ok = r.status_code in (200, 204)
            elif action == "delete_txn":
                r = session.delete(f"{SUPABASE_URL}/transactions?id=eq.{p['id']}", timeout=5)
                ok = r.status_code in (200, 204)
            if ok:
                c.execute("DELETE FROM sync_queue WHERE qid = ?", (qid,))
                conn.commit()

        c.execute("SELECT COUNT(*) FROM sync_queue")
        if c.fetchone()[0] == 0:
            rs = session.get(f"{SUPABASE_URL}/settings", timeout=5)
            rm = session.get(f"{SUPABASE_URL}/members?order=id.asc", timeout=5)
            rt = session.get(f"{SUPABASE_URL}/transactions?order=id.desc", timeout=5)
            if rs.status_code == 200 and isinstance(rs.json(), list):
                for row in rs.json():
                    c.execute("REPLACE INTO settings (key, value) VALUES (?, ?)", (row["key"], row["value"]))
            if rm.status_code == 200 and isinstance(rm.json(), list):
                c.execute("DELETE FROM members")
                for m in rm.json():
                    c.execute("INSERT INTO members VALUES (?, ?, ?, ?, ?)", (m["id"], m["name"], m["phone"], m["category"], m["offer_info"]))
            if rt.status_code == 200 and isinstance(rt.json(), list):
                c.execute("DELETE FROM transactions")
                for t in rt.json():
                    c.execute("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)", (t["id"], t["member_id"], t["type"], t["amount"], t["note"], t["date"]))
            conn.commit()
    except Exception:
        pass
    finally:
        _sync_lock.release()
        if on_complete:
            on_complete()
def sync_in_background(on_complete=None):
    threading.Thread(target=sync_now, args=(on_complete,), daemon=True).start()

def queue_action(action, payload):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("INSERT INTO sync_queue (action, payload) VALUES (?, ?)", (action, json.dumps(payload)))
    conn.commit()
    sync_in_background()

def get_setting(key):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = c.fetchone()
    return row[0] if row else ""

def set_setting(key, val):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("REPLACE INTO settings (key, value) VALUES (?, ?)", (key, val))
    conn.commit()
    queue_action("set_setting", {"key": key, "value": val})

def get_all_members():
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT id, name, phone, category, offer_info FROM members ORDER BY id ASC")
    return [{"id": r[0], "name": r[1], "phone": r[2], "category": r[3], "offer_info": r[4]} for r in c.fetchall()]

def get_member(m_id):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT id, name, phone, category, offer_info FROM members WHERE id = ?", (m_id,))
    r = c.fetchone()
    return {"id": r[0], "name": r[1], "phone": r[2], "category": r[3], "offer_info": r[4]} if r else None

def add_member(name, phone, category, offer_info):
    temp_id = int(time.time() * 1000)
    conn = get_local_db()
    c = conn.cursor()
    c.execute("INSERT INTO members VALUES (?, ?, ?, ?, ?)", (temp_id, name, phone, category, offer_info))
    conn.commit()
    queue_action("add_member", {"id": temp_id, "name": name, "phone": phone, "category": category, "offer_info": offer_info})

def update_member(m_id, name, phone, category, offer_info):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("UPDATE members SET name=?, phone=?, category=?, offer_info=? WHERE id=?", (name, phone, category, offer_info, m_id))
    conn.commit()
    queue_action("update_member", {"id": m_id, "data": {"name": name, "phone": phone, "category": category, "offer_info": offer_info}})

def delete_member(m_id):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("DELETE FROM transactions WHERE member_id=?", (m_id,))
    c.execute("DELETE FROM members WHERE id=?", (m_id,))
    conn.commit()
    queue_action("delete_member", {"id": m_id})

def get_all_transactions():
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT id, member_id, type, amount, note, date FROM transactions ORDER BY id DESC")
    return [{"id": r[0], "member_id": r[1], "type": r[2], "amount": r[3], "note": r[4], "date": r[5]} for r in c.fetchall()]

def get_member_transactions(m_id):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT id, member_id, type, amount, note, date FROM transactions WHERE member_id=? ORDER BY id DESC", (m_id,))
    return [{"id": r[0], "member_id": r[1], "type": r[2], "amount": r[3], "note": r[4], "date": r[5]} for r in c.fetchall()]

def add_transaction(m_id, t_type, amount, note, date):
    temp_id = int(time.time() * 1000)
    conn = get_local_db()
    c = conn.cursor()
    c.execute("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)", (temp_id, m_id, t_type, amount, note, date))
    conn.commit()
    queue_action("add_txn", {"id": temp_id, "member_id": m_id, "type": t_type, "amount": amount, "note": note, "date": date})

def update_transaction(tid, t_type, amount, note, date):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("UPDATE transactions SET type=?, amount=?, note=?, date=? WHERE id=?", (t_type, amount, note, date, tid))
    conn.commit()
    queue_action("update_txn", {"id": tid, "data": {"type": t_type, "amount": amount, "note": note, "date": date}})

def delete_transaction(tid):
    conn = get_local_db()
    c = conn.cursor()
    c.execute("DELETE FROM transactions WHERE id=?", (tid,))
    conn.commit()
    queue_action("delete_txn", {"id": tid})

def export_backup_json():
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT key, value FROM settings")
    settings_data = [{"key": r[0], "value": r[1]} for r in c.fetchall()]
    backup = {
        "app": "Fab Ledger",
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "settings": settings_data,
        "members": get_all_members(),
        "transactions": get_all_transactions()
    }
    return json.dumps(backup, indent=2, ensure_ascii=False)

def import_backup_json(json_str):
    data = json.loads(json_str)
    if data.get("app") != "Fab Ledger":
        raise ValueError("Invalid Fab Ledger backup file!")
    conn = get_local_db()
    c = conn.cursor()
    c.execute("SELECT id FROM members")
    existing_m = {r[0] for r in c.fetchall()}
    c.execute("SELECT id FROM transactions")
    existing_t = {r[0] for r in c.fetchall()}
    added_m, added_t = 0, 0
    for m in data.get("members", []):
        if m["id"] not in existing_m:
            c.execute("INSERT INTO members VALUES (?, ?, ?, ?, ?)", (m["id"], m["name"], m.get("phone", ""), m.get("category", "Others"), m.get("offer_info", "")))
            c.execute("INSERT INTO sync_queue (action, payload) VALUES (?, ?)", ("add_member", json.dumps(m)))
            added_m += 1
    for t in data.get("transactions", []):
        if t["id"] not in existing_t:
            c.execute("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)", (t["id"], t["member_id"], t["type"], t["amount"], t.get("note", ""), t["date"]))
            c.execute("INSERT INTO sync_queue (action, payload) VALUES (?, ?)", ("add_txn", json.dumps(t)))
            added_t += 1
    conn.commit()
    sync_in_background()
    return added_m, added_t
