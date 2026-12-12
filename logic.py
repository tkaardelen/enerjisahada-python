"""İş kuralları: AppSheet'teki slice'lar, botlar ve aksiyonların karşılığı.

Arıza yaşam döngüsü (Sayfa1.Durum):
  BEKLENİYOR -> (çalışan işe başlar) ARIZA GİDERİLİYOR
             -> (çalışan bitirir)    ONAY BEKLENİYOR
             -> (lead onaylar)       TAMAMLANDI   | (lead reddeder) ARIZA GİDERİLİYOR
  ARIZALI: ekipman arızalı / ek müdahale gerekiyor.
Botlar: "Meşgul yapma botu" / "Müsait yapma botu" -> Users.Worker
"""
from datetime import datetime

import pandas as pd

import db
from ui import parse_dt

NOW = lambda: datetime.now().replace(second=0, microsecond=0)  # noqa: E731

# ---------- slice'lar ----------

def my_tasks(email):
    """MyTasks slice: bana atanmış, BEKLENİYOR veya ARIZA GİDERİLİYOR."""
    return db.df(
        "Sayfa1",
        "WHERE AtananWorkerEmail=? AND Durum IN ('BEKLENİYOR','ARIZA GİDERİLİYOR') ORDER BY ID DESC",
        (email,),
    )


def waiting_approval():
    return db.df("Sayfa1", "WHERE Durum='ONAY BEKLENİYOR' ORDER BY ID DESC")


def unassigned():
    return db.df("Sayfa1", "WHERE (AtananWorkerEmail IS NULL OR AtananWorkerEmail='') "
                           "AND COALESCE(Durum,'') NOT IN ('TAMAMLANDI') ORDER BY ID DESC")


def workers(only_available=False):
    where = "WHERE Role='Worker' AND UPPER(COALESCE(Active,'TRUE'))<>'FALSE'"
    if only_available:
        where += " AND COALESCE(Worker,'Müsait')='Müsait'"
    return db.df("Users", where)


def analysis_frame():
    """'Analiz Verileri Lead' slice'ı + hesaplanan sütunlar."""
    f = db.df("Sayfa1")
    if f.empty:
        return f
    f["baslama"] = pd.to_datetime(f["Kesinti Başlama Zamanı"], errors="coerce")
    f["bitis"] = pd.to_datetime(f["İş Bitiş Zamanı"], errors="coerce")
    f["atama"] = pd.to_datetime(f["Atama Zamanı"], errors="coerce")
    f["Onarım Süresi (saat)"] = (f["bitis"] - f["baslama"]).dt.total_seconds() / 3600
    f["Ay"] = f["baslama"].dt.to_period("M").astype(str)
    return f


def chronic_transformers(min_count=2):
    """Kronik Arızalı Trafolar: belirli sayıdan fazla arıza kaydı olan istasyonlar."""
    f = db.df("Sayfa1")
    t = db.df("Trafolar")
    if f.empty or t.empty:
        return pd.DataFrame()
    counts = f.groupby("İstasyon").size().rename("Toplam Arıza Sayısı").reset_index()
    out = t.merge(counts, on="İstasyon", how="left").fillna({"Toplam Arıza Sayısı": 0})
    return out[out["Toplam Arıza Sayısı"] >= min_count].sort_values("Toplam Arıza Sayısı", ascending=False)


# ---------- aksiyonlar ----------

def set_worker_status(email, status):
    if email:
        db.update("Users", email, {"Worker": status})


def assign(ariza_id, worker_email):
    db.update("Sayfa1", ariza_id, {
        "AtananWorkerEmail": worker_email,
        "Atama Zamanı": NOW(),
        "Durum": "BEKLENİYOR",
    })
    db.insert("AI_Logs", {
        "Gorev_ID": str(ariza_id),
        "Gorev_Aciklamasi": f"Arıza #{ariza_id} atandı: {worker_email}",
        "Durum": "Atandı",
    })


def auto_assign(ariza_id):
    """Hızlı atama: arızanın istasyonuna yetkili, müsait ve en az açık işi olan çalışan."""
    row = db.get("Sayfa1", ariza_id)
    ws = workers(only_available=True)
    if ws.empty:
        ws = workers()
    if ws.empty:
        return None
    ist = (row or {}).get("İstasyon")
    if ist:
        yetkili = ws[ws["İstasyon"].fillna("").str.contains(str(ist), regex=False)]
        if not yetkili.empty:
            ws = yetkili
    open_counts = db.df("Sayfa1", "WHERE Durum IN ('BEKLENİYOR','ARIZA GİDERİLİYOR')") \
        .groupby("AtananWorkerEmail").size()
    ws = ws.assign(_n=ws["Username"].map(open_counts).fillna(0)).sort_values("_n")
    email = ws.iloc[0]["Username"]
    assign(ariza_id, email)
    return email


def start_work(ariza_id, photo_rel, email):
    db.update("Sayfa1", ariza_id, {"Durum": "ARIZA GİDERİLİYOR", "Başlangıç Fotoğrafı": photo_rel})
    set_worker_status(email, "Meşgul")
    _log(ariza_id, "Başlandı")


def finish_work(ariza_id, photo_rel, photo2_rel, extra_materials, email):
    changes = {"Durum": "ONAY BEKLENİYOR", "İş Bitiş Zamanı": NOW(), "İş Bitiş Fotoğrafı": photo_rel}
    if photo2_rel:
        changes["İş Bitiş Fotoğrafı_2"] = photo2_rel
    if extra_materials:
        changes["Malzeme Ekleme"] = extra_materials
    row = db.get("Sayfa1", ariza_id) or {}
    bas = parse_dt(row.get("Kesinti Başlama Zamanı"))
    if bas:
        changes["Kesinti/Kademe Süresi"] = round((NOW() - bas).total_seconds() / 3600, 2)
    db.update("Sayfa1", ariza_id, changes)
    set_worker_status(email, "Müsait")
    _log(ariza_id, "Bitti")


def approve(ariza_id, approved_materials):
    db.update("Sayfa1", ariza_id, {"Durum": "TAMAMLANDI", "Malzeme Onayı": ", ".join(approved_materials)})
    mats = db.df("IsMalzemeleri", "WHERE ArizaID=?", (ariza_id,))
    for _, m in mats.iterrows():
        ok = m["Malzeme"] in approved_materials
        db.update("IsMalzemeleri", m["MalzemeID"], {"Onaylandı": int(ok)})
        if ok:
            _consume_stock(m["Malzeme"], m["Miktar"], m["Birim"])


def reject(ariza_id):
    db.update("Sayfa1", ariza_id, {"Durum": "ARIZA GİDERİLİYOR"})


def _consume_stock(name, qty, unit):
    if unit != "adet":
        return
    item = db.get("Sayfa2", name)
    if item and item.get("Mevcut Adet") is not None:
        db.update("Sayfa2", name, {"Mevcut Adet": max(0, int(item["Mevcut Adet"]) - int(qty or 0))})


def _log(ariza_id, durum):
    db.insert("AI_Logs", {"Gorev_ID": str(ariza_id), "Gorev_Aciklamasi": f"Arıza #{ariza_id}", "Durum": durum})


# ---------- malzeme önerisi ----------
# AppSheet sürümünde bir webhook (yapay zekâ) ile üretiliyordu. Burada
# anahtar kelime tabanlı, düzenlenebilir bir kural tablosu kullanılır.
MALZEME_KURALLARI = {
    "sigorta": [("Bıçaklı sigorta", "adet", 3), ("Sigorta altlığı", "adet", 1)],
    "kablo": [("XLPE kablo 3x95", "mm²", 95), ("Kablo başlığı", "adet", 2), ("Ek muf", "adet", 1)],
    "trafo": [("Trafo yağı (lt)", "adet", 20), ("Buşing", "adet", 1)],
    "parafudr": [("Parafudr", "adet", 3)],
    "izolatör": [("Mesnet izolatörü", "adet", 3)],
    "iletken": [("ACSR iletken", "mm²", 50), ("Klemens", "adet", 4)],
    "ağaç": [("ACSR iletken", "mm²", 50), ("Klemens", "adet", 4)],
    "direk": [("Beton direk", "adet", 1), ("Travers", "adet", 2)],
    "kesici": [("Kesici bobini", "adet", 1)],
    "ayırıcı": [("Ayırıcı kontak seti", "adet", 1)],
}


def suggest_materials(text):
    text = (text or "").lower()
    found = {}
    for kw, items in MALZEME_KURALLARI.items():
        if kw in text:
            for name, unit, qty in items:
                found.setdefault(name, (unit, qty))
    return [(n, u, q) for n, (u, q) in found.items()]


def create_fault(values):
    """Yeni arıza: kaydı ekler, malzeme önerisi üretir ('Yeni Arıza Girildi' botu)."""
    values.setdefault("Durum", "BEKLENİYOR")
    if not values.get("Harita_Konumu") and values.get("İstasyon"):
        tr = db.get("Trafolar", values["İstasyon"])
        if tr:
            values["Harita_Konumu"] = tr.get("Konum")
    ariza_id = db.insert("Sayfa1", values)
    suggestions = suggest_materials(values.get("Kesinti Nedenine İlişkin Açıklama"))
    if suggestions:
        db.update("Sayfa1", ariza_id, {"Malzeme Önerisi": ", ".join(n for n, _, _ in suggestions)})
        for name, unit, qty in suggestions:
            db.insert("IsMalzemeleri", {"ArizaID": ariza_id, "Malzeme": name, "Birim": unit,
                                        "Miktar": qty, "Kaynak": "AI", "Onaylandı": 0})
    if values.get("AtananWorkerEmail"):
        assign(ariza_id, values["AtananWorkerEmail"])
    return ariza_id


# ---------- araç uyarıları ----------

def vehicle_alerts(frame):
    out = []
    today = datetime.now()
    for _, v in frame.iterrows():
        msgs = []
        try:
            if float(v["Guncel KM"]) - float(v["Son Bakim KM"]) >= float(v["Bakim Periyodu KM"]):
                msgs.append("Periyodik bakım zamanı geldi")
        except (TypeError, ValueError):
            pass
        m = parse_dt(v.get("Son Muayene"))
        if m and (today - m).days > 365:
            msgs.append("Muayene süresi doldu")
        b = parse_dt(v.get("Son Periyodik Bakim"))
        if b and (today - b).days > 365:
            msgs.append("Son bakım 1 yıldan eski")
        out.append(" · ".join(msgs))
    return out
