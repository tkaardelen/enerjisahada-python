"""SQLite veri katmanı: tablo oluşturma, CRUD, içe aktarma."""
import os
import sqlite3
import uuid
from datetime import date, datetime

import pandas as pd

from schema import SQL_TYPES, TABLES, columns, key_col

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("ENERJISAHA_DATA", os.path.join(BASE_DIR, "data"))
DB_PATH = os.path.join(DATA_DIR, "enerjisaha.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")


def q(name):
    return '"' + name.replace('"', '""') + '"'


def connect():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with connect() as con:
        for table in TABLES:
            cols = []
            for name, typ, opts in columns(table):
                sql = f"{q(name)} {SQL_TYPES.get(typ, 'TEXT')}"
                if opts.get("key"):
                    sql += " PRIMARY KEY"
                cols.append(sql)
            con.execute(f"CREATE TABLE IF NOT EXISTS {q(table)} ({', '.join(cols)})")
            # Şemaya sonradan eklenen sütunlar için
            existing = {r[1] for r in con.execute(f"PRAGMA table_info({q(table)})")}
            for name, typ, _ in columns(table):
                if name not in existing:
                    con.execute(f"ALTER TABLE {q(table)} ADD COLUMN {q(name)} {SQL_TYPES.get(typ, 'TEXT')}")


def _clean(v):
    if hasattr(v, "item") and not isinstance(v, (str, bytes)) and getattr(v, "ndim", 1) == 0:
        v = v.item()  # numpy skaler -> python
    if isinstance(v, pd.Timestamp):
        v = v.to_pydatetime()
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return ", ".join(map(str, v))
    if isinstance(v, bool):
        return int(v)
    if v is not None and not isinstance(v, (str, int, float)):
        try:
            if pd.isna(v):
                return None
        except (TypeError, ValueError):
            pass
        return str(v)
    if isinstance(v, float) and pd.isna(v):
        return None
    return v


def df(table, where="", params=()):
    with connect() as con:
        return pd.read_sql_query(f"SELECT * FROM {q(table)} {where}", con,
                                 params=[_clean(p) for p in params])


def get(table, key):
    with connect() as con:
        r = con.execute(f"SELECT * FROM {q(table)} WHERE {q(key_col(table))}=?", (_clean(key),)).fetchone()
        return dict(r) if r else None


def new_key(table):
    k = key_col(table)
    typ = next(t for n, t, _ in columns(table) if n == k)
    if typ == "Number":
        with connect() as con:
            m = con.execute(f"SELECT MAX({q(k)}) FROM {q(table)}").fetchone()[0]
        return (m or 0) + 1
    if typ == "DateTime":
        base = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
        cand, n = base, 0
        while get(table, cand):
            n += 1
            cand = f"{base}-{n}"
        return cand
    return uuid.uuid4().hex[:8]


def insert(table, row):
    row = {k: _clean(v) for k, v in row.items()}
    k = key_col(table)
    if row.get(k) in (None, ""):
        row[k] = new_key(table)
    names = ", ".join(q(c) for c in row)
    marks = ", ".join("?" for _ in row)
    with connect() as con:
        con.execute(f"INSERT INTO {q(table)} ({names}) VALUES ({marks})", list(row.values()))
    return row[k]


def update(table, key, changes):
    if not changes:
        return
    changes = {c: _clean(v) for c, v in changes.items()}
    sets = ", ".join(f"{q(c)}=?" for c in changes)
    with connect() as con:
        con.execute(
            f"UPDATE {q(table)} SET {sets} WHERE {q(key_col(table))}=?",
            list(changes.values()) + [_clean(key)],
        )


def delete(table, key):
    with connect() as con:
        con.execute(f"DELETE FROM {q(table)} WHERE {q(key_col(table))}=?", (_clean(key),))


def count(table):
    with connect() as con:
        return con.execute(f"SELECT COUNT(*) FROM {q(table)}").fetchone()[0]


def save_upload(uploaded):
    """Streamlit UploadedFile -> data/uploads altına kaydeder, göreli yolu döner."""
    if uploaded is None:
        return None
    ext = os.path.splitext(uploaded.name)[1].lower()
    name = f"{uuid.uuid4().hex[:12]}{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(uploaded.getbuffer())
    return f"uploads/{name}"


def file_path(rel):
    if not rel:
        return None
    p = os.path.join(DATA_DIR, rel)
    return p if os.path.exists(p) else None


def import_frame(table, frame, replace=False):
    """Google Sheets'ten indirilmiş bir sayfayı tabloya aktarır.
    Sütunlar başlık adına göre eşleşir; bilinmeyen sütunlar atlanır."""
    known = [c[0] for c in columns(table)]
    frame = frame.rename(columns=lambda c: str(c).strip())
    use = [c for c in frame.columns if c in known]
    if not use:
        raise ValueError("Hiçbir sütun eşleşmedi. Başlıkların AppSheet'teki adlarla aynı olduğundan emin olun.")
    k = key_col(table)
    key_type = next(t for n, t, _ in columns(table) if n == k)
    added = 0
    with connect() as con:
        if replace:
            con.execute(f"DELETE FROM {q(table)}")
        for _, r in frame[use].iterrows():
            row = {c: _clean(r[c]) for c in use}
            if all(v in (None, "") for v in row.values()):
                continue
            if row.get(k) in (None, ""):
                if key_type == "Number":
                    row[k] = (con.execute(f"SELECT MAX({q(k)}) FROM {q(table)}").fetchone()[0] or 0) + 1
                else:
                    row[k] = uuid.uuid4().hex[:8]
            names = ", ".join(q(c) for c in row)
            marks = ", ".join("?" for _ in row)
            con.execute(f"INSERT OR REPLACE INTO {q(table)} ({names}) VALUES ({marks})", list(row.values()))
            added += 1
    return added, [c for c in frame.columns if c not in known]
