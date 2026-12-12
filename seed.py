"""Örnek (hayali) verilerle veritabanını doldurur.

Kullanım:  python seed.py          -> boşsa örnek veri ekler
           python seed.py --reset  -> veritabanını silip yeniden oluşturur
"""
import os
import random
import sys
from datetime import datetime, timedelta

import auth
import db
import logic


def seed():
    db.init_db()
    if db.count("Users"):
        print("Veritabanında zaten kullanıcı var; örnek veri eklenmedi.")
        return
    random.seed(42)

    trafolar = [
        ("TR-ÇANKAYA-01", "39.9180, 32.8540", "Ankara Merkez"),
        ("TR-KEÇİÖREN-02", "39.9800, 32.8670", "Ankara Kuzey"),
        ("TR-ETİMESGUT-03", "39.9470, 32.6680", "Ankara Batı"),
        ("TR-MAMAK-04", "39.9250, 32.9120", "Ankara Doğu"),
        ("TR-ÇANKIRI-05", "40.6013, 33.6134", "Çankırı"),
        ("TR-KARABÜK-06", "41.2061, 32.6204", "Karabük"),
        ("TR-KASTAMONU-07", "41.3887, 33.7827", "Kastamonu"),
        ("TR-ZONGULDAK-08", "41.4564, 31.7987", "Zonguldak"),
    ]
    for ist, konum, bolge in trafolar:
        db.insert("Trafolar", {"İstasyon": ist, "Konum": konum, "Bölge": bolge})

    users = [
        ("lead@enerjisaha.local", "LEAD01", "Ayşe Yılmaz", "Lead", "lead123", ""),
        ("worker1@enerjisaha.local", "W01", "Mehmet Kaya", "Worker", "worker123", "TR-ÇANKAYA-01, TR-MAMAK-04, TR-KEÇİÖREN-02"),
        ("worker2@enerjisaha.local", "W02", "Elif Demir", "Worker", "worker123", "TR-ETİMESGUT-03, TR-KEÇİÖREN-02"),
        ("worker3@enerjisaha.local", "W03", "Can Öztürk", "Worker", "worker123", "TR-ÇANKIRI-05, TR-KASTAMONU-07, TR-KARABÜK-06, TR-ZONGULDAK-08"),
    ]
    for email, uid, name, role, pw, ist in users:
        db.insert("Users", {"Username": email, "UserID": uid, "Name": name, "Role": role,
                            "Password": auth.hash_password(pw), "Active": "TRUE",
                            "Worker": "Müsait" if role == "Worker" else None,
                            "Phone": "0500 000 00 0" + uid[-1], "İstasyon": ist})

    araclar = [
        ("06 ESD 101", "Ford", "Transit", "worker1@enerjisaha.local", "Arıza Ekibi", 128_400, 15_000, 120_000, "39.9200, 32.8600"),
        ("06 ESD 102", "Fiat", "Doblo", "worker2@enerjisaha.local", "Arıza Ekibi", 64_200, 10_000, 60_000, "39.9500, 32.6900"),
        ("18 ESD 201", "Mercedes", "Sprinter", "worker3@enerjisaha.local", "Sepetli Araç", 210_900, 20_000, 185_000, "40.6000, 33.6100"),
    ]
    for plaka, make, model, user, tip, km, per, son, konum in araclar:
        db.insert("Araçlar", {"Plaka": plaka, "Make": make, "Model": model, "Kullanıcı Adı": user,
                              "Arac _Tipi(Birim)": tip, "Guncel KM": km, "Bakim Periyodu KM": per,
                              "Son Bakim KM": son, "Son Periyodik Bakim": "2026-03-10",
                              "Son Muayene": "2025-09-01", "Son Kaza": None, "Durum": "Aktif",
                              "Son Konum": konum, "Yakıt Türü": "Dizel"})

    for name, adet, kritik in [("Bıçaklı sigorta", 40, 10), ("Sigorta altlığı", 12, 5), ("Kablo başlığı", 6, 8),
                               ("Ek muf", 9, 4), ("Parafudr", 15, 6), ("Mesnet izolatörü", 30, 10),
                               ("Klemens", 3, 20), ("Beton direk", 4, 2), ("Buşing", 2, 3)]:
        db.insert("Sayfa2", {"Ekipman Adı": name, "Stok_ID": "STK-" + name[:3].upper(), "Mevcut Adet": adet,
                             "Kritik Seviye": kritik})

    nedenler = [
        ("Ağaç dalı iletkene temas etti, faz kopması", "Dağıtım-OG", "Dış Etken"),
        ("Sigorta attı, AG pano arızası", "Dağıtım-OG", "Teknik"),
        ("Yeraltı kablo arızası, kazı sırasında hasar", "Dağıtım-OG", "Üçüncü Şahıs"),
        ("Parafudr patladı, yıldırım düşmesi", "Dağıtım-OG", "Hava Koşulu"),
        ("İletim hattında kesici açması", "İletim", "Teknik"),
        ("Trafo aşırı yük, yağ kaçağı", "Dağıtım-OG", "Teknik"),
        ("İzolatör kırığı nedeniyle toprak arızası", "Dağıtım-OG", "Teknik"),
    ]
    ilceler = {"TR-ÇANKAYA-01": ("ANKARA", "Çankaya"), "TR-KEÇİÖREN-02": ("ANKARA", "Keçiören"),
               "TR-ETİMESGUT-03": ("ANKARA", "Etimesgut"), "TR-MAMAK-04": ("ANKARA", "Mamak"),
               "TR-ÇANKIRI-05": ("ÇANKIRI", "Merkez"), "TR-KARABÜK-06": ("KARABÜK", "Merkez"),
               "TR-KASTAMONU-07": ("KASTAMONU", "Merkez"), "TR-ZONGULDAK-08": ("ZONGULDAK", "Merkez")}
    workers = [u[0] for u in users if u[3] == "Worker"]
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    for i in range(24):
        ist = random.choice(trafolar[:5] if i % 3 else trafolar)[0]
        il, ilce = ilceler[ist]
        ned, kaynak, sebep = random.choice(nedenler)
        bas = now - timedelta(days=random.randint(0, 150), hours=random.randint(0, 23))
        etk = random.randint(50, 3000)
        sure = round(random.uniform(0.5, 6), 2)
        aid = logic.create_fault({
            "Kesinti No": f"K-2026-{1000 + i}", "İl": il, "İlçe": ilce, "İstasyon": ist,
            "Kesinti Nedenine İlişkin Açıklama": ned, "Kaynağa Göre": kaynak, "Sebebe Göre": sebep,
            "Bildirime Göre": random.choice(["Bildirimli", "Bildirimsiz"]),
            "Kesinti Başlama Zamanı": bas, "TOPLAM Etkilenen Kullanıcı": etk,
            "TOPLAM-SAIDI": round(etk * sure / 100000, 5), "TOPLAM-SAIFI": round(etk / 100000, 5),
        })
        w = random.choice(workers)
        if i < 4:
            continue  # atanmamış
        logic.assign(aid, w)
        if i < 8:
            continue  # bekliyor
        db.update("Sayfa1", aid, {"Durum": "ARIZA GİDERİLİYOR"})
        if i < 10:
            continue
        db.update("Sayfa1", aid, {"Durum": "ONAY BEKLENİYOR", "İş Bitiş Zamanı": bas + timedelta(hours=sure),
                                  "Kesinti/Kademe Süresi": sure})
        if i < 13:
            continue
        db.update("Sayfa1", aid, {"Durum": "TAMAMLANDI"})

    db.insert("Sites", {"ID": "S1", "Name": "Çankaya Dağıtım Merkezi", "Address": "Çankaya / Ankara",
                        "Primary Contact Email": "merkez@enerjisaha.local", "Primary Contact Mobile": "0312 000 00 00"})
    rid = db.insert("Reports", {"Tarih/zaman": now - timedelta(days=3), "Mekan": "S1", "KazaTürü": "Ark Parlaması",
                                "Öncelik": "Yüksek", "Hava durumu": "Yağmurlu", "Açıklama": "Pano bakımında ark parlaması.",
                                "Yaralanma": 0, "Follow up required?": 1, "Status": "Submitted",
                                "Submitted by": "worker1@enerjisaha.local", "İstasyon": "TR-ÇANKAYA-01",
                                "Atanan Araç": "06 ESD 101", "Atanan Kişi": "worker1@enerjisaha.local",
                                "Konum": "39.9180, 32.8540"})
    db.insert("People", {"Report": rid, "Name": "Mehmet Kaya", "Phone": "0500 000 00 01",
                         "Email": "worker1@enerjisaha.local"})

    db.insert("Bakımlist", {"YS Sipariş No": 70010001, "Teknik birim(İstasyon Kodu)": "TR-ÇANKAYA-01",
                            "Kısa tanım": "2. Seviye OG hücre bakımı", "Evre": 2, "İL": "ANKARA", "İLÇE": "Çankaya",
                            "AY": 11, "YIL": 2026, "YS Tamamlanma Tarihi": "2026-11-20",
                            "ESKİ FİDER UZUNLUK": 12.4, "YENİ FİDER UZUNLUK": 12.9, "MAK FİDER UZUNLUK": 15})
    db.insert("Bakımlist", {"YS Sipariş No": 70010002, "Teknik birim(İstasyon Kodu)": "TR-ÇANKIRI-05",
                            "Kısa tanım": "3. Seviye trafo revizyonu", "Evre": 3, "İL": "ÇANKIRI", "İLÇE": "Merkez",
                            "AY": 12, "YIL": 2026, "YS Tamamlanma Tarihi": "2026-12-05",
                            "ESKİ FİDER UZUNLUK": 8.1, "YENİ FİDER UZUNLUK": 8.1, "MAK FİDER UZUNLUK": 10})
    print("Örnek veri eklendi.")
    print("  Lead  : lead@enerjisaha.local / lead123")
    print("  Worker: worker1@enerjisaha.local / worker123")


if __name__ == "__main__":
    if "--reset" in sys.argv and os.path.exists(db.DB_PATH):
        os.remove(db.DB_PATH)
    seed()
