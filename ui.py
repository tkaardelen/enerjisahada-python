"""Şemadan otomatik form ve tablo üreten yardımcılar (AppSheet'in
otomatik Form / Detail / Table görünümlerinin karşılığı)."""
from datetime import date, datetime, time

import pandas as pd
import streamlit as st

import db
from schema import TABLES, columns, key_col, label_col


# ---------- değer dönüştürme ----------
def parse_dt(v):
    if v in (None, "") or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, datetime):
        return v
    try:
        return pd.to_datetime(v, dayfirst=False).to_pydatetime()
    except (ValueError, TypeError):
        return None


def parse_latlong(v):
    try:
        lat, lon = [float(x) for x in str(v).replace(";", ",").split(",")[:2]]
        return lat, lon
    except (ValueError, TypeError):
        return None


def empty(v):
    return v is None or v == "" or (isinstance(v, float) and pd.isna(v))


def ref_options(table):
    frame = db.df(table)
    if frame.empty:
        return [], {}
    k, lbl = key_col(table), label_col(table)
    keys = frame[k].tolist()
    labels = {row[k]: (str(row[lbl]) if lbl != k and not empty(row[lbl]) else str(row[k])) for _, row in frame.iterrows()}
    if table == "Users":
        labels = {row[k]: f"{row.get('Name') or row.get('UserID') or row[k]} ({row[k]})" for _, row in frame.iterrows()}
    return keys, labels


# ---------- tek alan widget'ı ----------
def field(table, col, current=None, key_prefix="f"):
    name, typ, opts = col
    label = name + (" *" if opts.get("req") else "")
    wkey = f"{key_prefix}_{table}_{name}"

    if typ in ("Text", "Name", "Email", "Phone", "Address"):
        return st.text_input(label, value="" if empty(current) else str(current), key=wkey)
    if typ == "LatLong":
        return st.text_input(label + " (enlem, boylam)", value="" if empty(current) else str(current), key=wkey)
    if typ == "LongText":
        return st.text_area(label, value="" if empty(current) else str(current), key=wkey)
    if typ == "Number":
        v = None if empty(current) else int(float(current))
        return st.number_input(label, value=v, step=1, key=wkey)
    if typ == "Decimal":
        v = None if empty(current) else float(current)
        return st.number_input(label, value=v, step=0.01, format="%.4f", key=wkey)
    if typ == "Date":
        d = parse_dt(current)
        return st.date_input(label, value=d.date() if d else None, key=wkey, format="DD.MM.YYYY")
    if typ in ("DateTime", "Time"):
        d = parse_dt(current)
        c1, c2 = st.columns(2)
        dd = c1.date_input(label, value=d.date() if d else None, key=wkey + "_d", format="DD.MM.YYYY")
        tt = c2.time_input("Saat", value=d.time() if d else time(8, 0), key=wkey + "_t")
        return datetime.combine(dd, tt) if dd else None
    if typ == "YesNo":
        return st.checkbox(name, value=str(current).lower() in ("1", "true", "evet", "y", "yes"), key=wkey)
    if typ == "Enum":
        vals = list(opts.get("values", []))
        if not empty(current) and current not in vals:
            vals.append(current)
        choices = [""] + vals
        return st.selectbox(label, choices, index=choices.index(current) if current in choices else 0, key=wkey) or None
    if typ == "EnumList":
        if opts.get("ref"):
            vals, labels = ref_options(opts["ref"])
        else:
            vals, labels = list(opts.get("values", [])), {}
        cur = [x.strip() for x in str(current).split(",")] if not empty(current) else []
        vals = vals + [c for c in cur if c not in vals]
        return st.multiselect(label, vals, default=cur, format_func=lambda x: labels.get(x, str(x)), key=wkey)
    if typ == "Ref":
        keys, labels = ref_options(opts["ref"])
        if not empty(current) and current not in keys:
            keys.append(current)
        choices = [None] + keys
        idx = choices.index(current) if current in choices else 0
        return st.selectbox(label, choices, index=idx, key=wkey,
                            format_func=lambda x: "—" if x is None else labels.get(x, str(x)))
    if typ in ("Image", "File"):
        if not empty(current):
            p = db.file_path(current)
            if p and typ == "Image":
                st.image(p, width=160, caption=f"Mevcut: {name}")
            else:
                st.caption(f"Mevcut dosya: {current}")
        types = ["png", "jpg", "jpeg", "webp"] if typ == "Image" else None
        up = st.file_uploader(label, type=types, key=wkey)
        return up if up is not None else current
    return st.text_input(label, value="" if empty(current) else str(current), key=wkey)


def form(table, row=None, skip=(), key_prefix="form", submit="Kaydet"):
    """Şemadan form üretir. Gönderilirse temizlenmiş sözlük döner, yoksa None."""
    row = row or {}
    values = {}
    with st.form(f"{key_prefix}_{table}", clear_on_submit=not row):
        for col in columns(table):
            name, typ, opts = col
            if name in skip:
                continue
            if opts.get("key") and not row and (typ == "DateTime" or name.endswith("ID")):
                continue  # anahtar otomatik üretilir
            if opts.get("key") and row:
                st.text_input(name, value=str(row.get(name)), disabled=True, key=f"{key_prefix}_{table}_{name}_ro")
                continue
            if opts.get("hidden"):
                continue
            values[name] = field(table, col, row.get(name), key_prefix)
        ok = st.form_submit_button(submit, type="primary")
    if not ok:
        return None
    missing = [n for n, t, o in columns(table)
               if o.get("req") and not o.get("hidden") and n in values
               and t != "YesNo" and empty(values[n]) and not values[n] == 0]
    if missing:
        st.error("Zorunlu alanlar boş: " + ", ".join(missing))
        return None
    for n, t, _ in columns(table):
        if t in ("Image", "File") and n in values and hasattr(values[n], "getbuffer"):
            values[n] = db.save_upload(values[n])
    return values


# ---------- tablo / detay ----------
def display_frame(table, frame):
    """Ref sütunlarını okunur etiketlere çevirir, gizli alanları çıkarır."""
    out = frame.copy()
    for name, typ, opts in columns(table):
        if name not in out:
            continue
        if opts.get("hidden"):
            out = out.drop(columns=[name])
        elif typ == "Ref":
            _, labels = ref_options(opts["ref"])
            out[name] = out[name].map(lambda x: labels.get(x, x))
        elif typ == "YesNo":
            out[name] = out[name].map(lambda x: "✔" if str(x) in ("1", "True", "true") else "")
    return out


def detail(table, row):
    imgs = []
    for name, typ, opts in columns(table):
        v = row.get(name)
        if opts.get("hidden") or empty(v):
            continue
        if typ == "Image":
            p = db.file_path(v)
            if p:
                imgs.append((name, p))
            continue
        if typ == "Ref":
            _, labels = ref_options(opts["ref"])
            v = labels.get(v, v)
        if typ == "YesNo":
            v = "Evet" if str(v) in ("1", "True", "true") else "Hayır"
        st.markdown(f"**{name}:** {v}")
    if imgs:
        cols = st.columns(min(3, len(imgs)))
        for i, (n, p) in enumerate(imgs):
            cols[i % len(cols)].image(p, caption=n, use_container_width=True)


def crud_page(table, where="", params=(), allow_edit=True, allow_add=True, prefix=None):
    """Genel liste + ekle + düzenle + sil sayfası."""
    prefix = prefix or table
    meta = TABLES[table]
    frame = db.df(table, where, params)
    search = st.text_input("🔎 Ara", key=f"{prefix}_search")
    if search:
        mask = frame.astype(str).apply(lambda c: c.str.contains(search, case=False, na=False)).any(axis=1)
        frame = frame[mask]
    st.caption(f"{len(frame)} kayıt")
    st.dataframe(display_frame(table, frame), use_container_width=True, hide_index=True)

    tabs = st.tabs(["Detay / Düzenle", "Yeni Kayıt"] if allow_add else ["Detay / Düzenle"])
    k = key_col(table)
    with tabs[0]:
        if frame.empty:
            st.info("Kayıt yok.")
        else:
            lbl = label_col(table)
            keys = frame[k].tolist()
            names = {r[k]: f"{r[lbl]}" + (f"  ·  {r[k]}" if lbl != k else "") for _, r in frame.iterrows()}
            sel = st.selectbox("Kayıt seç", keys, format_func=lambda x: names.get(x, str(x)), key=f"{prefix}_sel")
            row = db.get(table, sel)
            if row:
                detail(table, row)
                if allow_edit:
                    with st.expander("✏️ Düzenle"):
                        vals = form(table, row, key_prefix=f"{prefix}_edit_{sel}")
                        if vals is not None:
                            db.update(table, sel, vals)
                            st.success("Güncellendi.")
                            st.rerun()
                    if st.button("🗑️ Sil", key=f"{prefix}_del_{sel}"):
                        st.session_state[f"{prefix}_confirm"] = sel
                    if st.session_state.get(f"{prefix}_confirm") == sel:
                        st.warning("Bu kayıt kalıcı olarak silinecek.")
                        if st.button("Evet, sil", key=f"{prefix}_del2_{sel}", type="primary"):
                            db.delete(table, sel)
                            st.session_state.pop(f"{prefix}_confirm", None)
                            st.rerun()
    if allow_add:
        with tabs[1]:
            vals = form(table, key_prefix=f"{prefix}_new", submit="Ekle")
            if vals is not None:
                db.insert(table, vals)
                st.success(f"{meta['title']}: kayıt eklendi.")
                st.rerun()
