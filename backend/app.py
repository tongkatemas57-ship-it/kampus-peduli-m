"""Kampus Peduli: standard-library REST API + transactional SQLite."""
import json
import os
import re
import socket
import sqlite3
import time
from contextlib import closing
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

DB_PATH = Path(os.getenv("DB_PATH", "/data/charity.sqlite3"))
CONTAINER_ID = socket.gethostname()
FUNDS = [(1, "Bantuan Pangan"), (2, "Pendidikan"), (3, "Darurat & Kesehatan")]
ENTITIES = {"donations": ("donor", "Nama donatur"), "expenses": ("purpose", "Tujuan pengeluaran")}
MAX_AMOUNT = 1_000_000_000_000

class APIError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn

def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as c:
        # Serialize schema creation; WAL permits concurrent readers with one writer.
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("CREATE TABLE IF NOT EXISTS funds(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)")
            c.execute("""CREATE TABLE IF NOT EXISTS donations(
                id INTEGER PRIMARY KEY AUTOINCREMENT, fund_id INTEGER NOT NULL REFERENCES funds(id),
                donor TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0),
                date TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT, fund_id INTEGER NOT NULL REFERENCES funds(id),
                purpose TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0),
                date TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS donations_fund ON donations(fund_id)")
            c.execute("CREATE INDEX IF NOT EXISTS expenses_fund ON expenses(fund_id)")
            c.executemany("INSERT OR IGNORE INTO funds(id,name) VALUES(?,?)", FUNDS)
            c.commit()
        except Exception:
            c.rollback()
            raise

def valid_data(c, entity, data):
    if not isinstance(data, dict):
        raise APIError(400, "Body harus berupa objek JSON.")
    key, label = ENTITIES[entity]
    name = data.get(key)
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
        raise APIError(400, f"{label} wajib diisi (1–120 karakter).")
    amount = data.get("amount")
    if type(amount) is not int or not 1 <= amount <= MAX_AMOUNT:
        raise APIError(400, "Nominal harus rupiah bulat positif, maksimal Rp1 triliun.")
    fund_id = data.get("fund_id")
    if type(fund_id) is not int or fund_id not in {f[0] for f in FUNDS}:
        raise APIError(400, "Pos dana tidak valid.")
    day = data.get("date")
    try:
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except ValueError:
        raise APIError(400, "Tanggal harus valid dalam format YYYY-MM-DD.")
    note = data.get("note", "")
    if not isinstance(note, str) or len(note) > 500:
        raise APIError(400, "Catatan maksimal 500 karakter.")
    return (fund_id, name.strip(), amount, day, note.strip())

def rows(c, entity, item_id=None):
    sql = f"SELECT t.*,f.name AS fund_name FROM {entity} t JOIN funds f ON f.id=t.fund_id"
    if item_id is not None:
        row = c.execute(sql + " WHERE t.id=?", (item_id,)).fetchone()
        if row is None:
            raise APIError(404, "Transaksi tidak ditemukan.")
        return dict(row)
    return [dict(r) for r in c.execute(sql + " ORDER BY t.date DESC,t.id DESC")]

def balances(c):
    return [dict(r) for r in c.execute("""
        SELECT f.id, f.name,
        COALESCE(d.total,0) AS donated, COALESCE(e.total,0) AS spent,
        COALESCE(d.total,0)-COALESCE(e.total,0) AS balance
        FROM funds f
        LEFT JOIN (SELECT fund_id,SUM(amount) total FROM donations GROUP BY fund_id) d ON d.fund_id=f.id
        LEFT JOIN (SELECT fund_id,SUM(amount) total FROM expenses GROUP BY fund_id) e ON e.fund_id=f.id
        ORDER BY f.id
    """)]

def summary(c):
    funds = balances(c)
    return {"funds": funds, "donated": sum(f["donated"] for f in funds),
            "spent": sum(f["spent"] for f in funds), "balance": sum(f["balance"] for f in funds)}

def mutate(entity, method, item_id=None, data=None):
    with closing(connect()) as c:
        # Lock across all replicas, not only within a Python process.
        c.execute("BEGIN IMMEDIATE")
        try:
            key = ENTITIES[entity][0]
            if method == "POST":
                v = valid_data(c, entity, data)
                cur = c.execute(f"INSERT INTO {entity}(fund_id,{key},amount,date,note,created_at) VALUES(?,?,?,?,?,?)",
                                (*v, datetime.now(timezone.utc).isoformat()))
                item_id = cur.lastrowid
            elif method in ("PUT", "PATCH"):
                existing = rows(c, entity, item_id)
                if method == "PATCH":
                    if not isinstance(data, dict):
                        raise APIError(400, "Body harus berupa objek JSON.")
                    data = {**existing, **data}
                v = valid_data(c, entity, data)
                c.execute(f"UPDATE {entity} SET fund_id=?,{key}=?,amount=?,date=?,note=? WHERE id=?", (*v, item_id))
            elif method == "DELETE":
                rows(c, entity, item_id)
                c.execute(f"DELETE FROM {entity} WHERE id=?", (item_id,))
            if any(f["balance"] < 0 for f in balances(c)):
                raise APIError(400, "Saldo pos dana tidak mencukupi; transaksi ditolak.")
            result = {"deleted_id": item_id} if method == "DELETE" else {"item": rows(c, entity, item_id)}
            c.commit()
            return result
        except Exception:
            c.rollback()
            raise

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "KampusPeduli/1.0"

    def reply(self, status, payload):
        body = json.dumps({**payload, "served_by_container_id": CONTAINER_ID}, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Handled-By", CONTAINER_ID)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            self.close_connection = True
            raise APIError(400, "Gunakan Content-Type application/json.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError
            raw = self.rfile.read(size)
            return json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            self.close_connection = True
            raise APIError(400, "JSON kosong, tidak valid, atau terlalu besar.")

    def dispatch(self):
        path = urlsplit(self.path).path.rstrip("/") or "/"
        method = self.command
        try:
            # Only for local UI development; never enabled in Docker.
            if method == "GET" and os.getenv("DEV_FRONTEND") and path in ("/", "/index.html", "/styles.css", "/app.js"):
                name = "index.html" if path == "/" else path[1:]
                body = (Path(os.environ["DEV_FRONTEND"]) / name).read_bytes()
                ctype = {"index.html": "text/html", "styles.css": "text/css", "app.js": "application/javascript"}[name]
                self.send_response(200); self.send_header("Content-Type", ctype + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
                return
            if path.startswith("/api/"):
                path = path[4:]
            if re.fullmatch(r"/(health|summary|funds)", path) and method == "GET":
                with closing(connect()) as c:
                    if path == "/health":
                        c.execute("SELECT id FROM funds LIMIT 1").fetchone()
                        return self.reply(200, {"status": "healthy", "database": "ready"})
                    if path == "/funds":
                        return self.reply(200, {"items": balances(c)})
                    return self.reply(200, summary(c))
            match = re.fullmatch(r"/(donations|expenses)(?:/([1-9][0-9]{0,17}))?", path)
            if not match:
                if method != "GET":
                    self.close_connection = True
                raise APIError(404, "Endpoint tidak ditemukan.")
            entity, raw_id = match.groups()
            item_id = int(raw_id) if raw_id else None
            if method == "GET":
                with closing(connect()) as c:
                    payload = {"items": rows(c, entity)} if item_id is None else {"item": rows(c, entity, item_id)}
                return self.reply(200, payload)
            if (method == "POST" and item_id is None) or (method in ("PUT", "PATCH", "DELETE") and item_id is not None):
                data = self.read_json() if method != "DELETE" else None
                return self.reply(201 if method == "POST" else 200, mutate(entity, method, item_id, data))
            self.close_connection = True
            raise APIError(405, "Metode tidak tersedia untuk endpoint ini.")
        except APIError as e:
            self.reply(e.status, {"error": e.message})
        except sqlite3.OperationalError as e:
            self.log_error("database: %s", e)
            self.reply(503, {"error": "Penyimpanan sementara tidak tersedia; coba lagi."})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            self.log_error("internal: %s", e)
            self.reply(500, {"error": "Terjadi kesalahan internal."})

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = dispatch

    def log_message(self, fmt, *args):
        # Reduce stress-test logging overhead; errors still logged below.
        if os.getenv("ACCESS_LOG") == "1":
            super().log_message(fmt, *args)
    def log_error(self, fmt, *args):
        super().log_error(fmt, *args)

class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True

if __name__ == "__main__":
    for attempt in range(15):
        try:
            initialize()
            break
        except sqlite3.OperationalError:
            if attempt == 14:
                raise
            time.sleep(1)
    port = int(os.getenv("PORT", "5000"))
    print(f"API ready on port {port}; replica={CONTAINER_ID}", flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()
