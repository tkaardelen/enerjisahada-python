"""EnerjisahaDA veri modeli.

AppSheet uygulamasındaki tablolar ve sütunlar birebir buraya taşındı.
Sütun adları Google Sheets'teki başlıklarla aynıdır; böylece Sheets'ten
indirilen Excel/CSV dosyaları doğrudan içe aktarılabilir.

Sütun tanımı: (ad, tip, seçenekler)
  tip: Text, LongText, Name, Email, Phone, Address, Number, Decimal, Date,
       DateTime, Time, YesNo, Enum, EnumList, Ref, Image, File, LatLong
  seçenekler: key, label, req, values=[...], ref="Tablo", hidden
"""

DURUMLAR = ["BEKLENİYOR", "ARIZA GİDERİLİYOR", "ONAY BEKLENİYOR", "TAMAMLANDI", "ARIZALI"]
KAZA_TURLERI = [
    "Elektrik Çarpması", "Ark Patlaması", "Ark Parlaması", "İndüksiyon Akımı",
    "Kısa Devre", "Yangın", "Patlama", "Termal Yanık", "Yüksekten Düşme",
    "Nesne Çarpması", "Sıkışma", "Kayma/Takılma",
]
ONCELIK = ["Acil", "Yüksek", "Orta", "Düşük"]
ILLER = ["ANKARA", "ÇANKIRI", "KARABÜK", "KASTAMONU", "ZONGULDAK"]


def C(name, typ, **opts):
    return (name, typ, opts)


TABLES = {
    "Users": {
        "title": "Çalışanlar",
        "columns": [
            C("Username", "Email", key=True, req=True),
            C("UserID", "Text", label=True, req=True),
            C("Name", "Name"),
            C("Password", "Text", req=True, hidden=True),
            C("Role", "Enum", values=["Worker", "Lead"], req=True),
            C("Worker", "Enum", values=["Müsait", "Meşgul"]),
            C("Active", "Enum", values=["TRUE", "FALSE"], req=True),
            C("Phone", "Phone"),
            C("İstasyon", "EnumList", ref="Trafolar"),
            C("SonKonum", "LatLong"),
        ],
    },
    "Trafolar": {
        "title": "Trafolar / İstasyonlar",
        "columns": [
            C("İstasyon", "Text", key=True, label=True, req=True),
            C("Konum", "LatLong", req=True),
            C("Bölge", "Text"),
        ],
    },
    "Sayfa1": {
        "title": "Arızalar / Kesintiler",
        "columns": [
            C("ID", "Number", key=True, label=True, req=True),
            C("Kesinti No", "Text"),
            C("İl", "Address"),
            C("İlçe", "Address"),
            C("İstasyon", "Ref", ref="Trafolar"),
            C("Kesinti Nedenine İlişkin Açıklama", "LongText"),
            C("Kaynağa Göre", "Enum", values=["Dağıtım-OG", "İletim"]),
            C("Sebebe Göre", "Text"),
            C("Bildirime Göre", "Text"),
            C("Kesinti Başlama Zamanı", "DateTime", req=True),
            C("Kesinti/Kademe Süresi", "Decimal"),
            C("TOPLAM Etkilenen Kullanıcı", "Decimal", req=True),
            C("TOPLAM-SAIDI", "Decimal", req=True),
            C("TOPLAM-SAIFI", "Decimal", req=True),
            C("AtananWorkerEmail", "Ref", ref="Users"),
            C("Atama Zamanı", "DateTime"),
            C("Durum", "Enum", values=DURUMLAR),
            C("Başlangıç Fotoğrafı", "Image"),
            C("İş Bitiş Zamanı", "DateTime"),
            C("İş Bitiş Fotoğrafı", "Image"),
            C("İş Bitiş Fotoğrafı_2", "Image"),
            C("Malzeme Önerisi", "LongText"),
            C("Malzeme Onayı", "LongText"),
            C("Malzeme Ekleme", "LongText"),
            C("Harita_Konumu", "LatLong"),
        ],
    },
    "IsMalzemeleri": {
        "title": "İş Malzemeleri",
        "columns": [
            C("MalzemeID", "Text", key=True, req=True),
            C("ArizaID", "Ref", ref="Sayfa1", req=True),
            C("Malzeme", "Text", req=True),
            C("Birim", "Enum", values=["mm²", "adet"], req=True),
            C("Miktar", "Decimal", label=True),
            C("Kaynak", "Enum", values=["AI", "Manuel"], req=True),
            C("Onaylandı", "YesNo"),
        ],
    },
    "Görevlerim": {
        "title": "Görevler",
        "columns": [
            C("TaskID", "Text", key=True, req=True),
            C("Title", "Text", label=True),
            C("Assignee", "Ref", ref="Users"),
            C("Supervisor", "Ref", ref="Users"),
            C("CreatedBy", "Email"),
            C("Status", "Enum", values=["New", "In Progress", "Done"]),
            C("AssetID", "Ref", ref="Sayfa1"),
            C("Task Type", "Text"),
            C("Incident", "YesNo"),
            C("Photo Before", "Image"),
            C("Photo After", "Image"),
            C("Report File", "File"),
            C("Location", "LatLong"),
            C("RiskFlag", "YesNo"),
            C("Risk Details", "LongText"),
            C("WorkNotes", "LongText"),
            C("Start Time", "DateTime"),
            C("Finish Time", "DateTime"),
            C("Phone", "Phone"),
        ],
    },
    "TaskMessages": {
        "title": "Görev Mesajları",
        "columns": [
            C("MessageID", "Text", key=True, label=True, req=True),
            C("TaskID", "Ref", ref="Görevlerim"),
            C("Sender", "Text"),
            C("MessageText", "Text"),
            C("MessageTime", "DateTime"),
        ],
    },
    "Reports": {
        "title": "Olay / Kaza Raporları",
        "columns": [
            C("ID", "Text", key=True, req=True),
            C("Tarih/zaman", "DateTime", req=True, label=True),
            C("Konum", "LatLong"),
            C("Mekan", "Ref", ref="Sites"),
            C("KazaTürü", "Enum", values=KAZA_TURLERI),
            C("Öncelik", "Enum", values=ONCELIK),
            C("Hava durumu", "Text"),
            C("Açıklama", "LongText"),
            C("Yaralanma", "YesNo", req=True),
            C("Yaralanma Ayrıntısı", "LongText"),
            C("Follow up required?", "YesNo", req=True),
            C("Status", "Enum", values=["Submitted", "Draft"], req=True),
            C("Submitted by", "Ref", ref="Users", req=True),
            C("Signature", "Image"),
            C("Olay Resmi", "Image"),
            C("İstasyon", "Ref", ref="Trafolar"),
            C("Atanan Araç", "Ref", ref="Araçlar"),
            C("Atanan Kişi", "Ref", ref="Users"),
        ],
    },
    "Evidence": {
        "title": "Kanıtlar",
        "columns": [
            C("ID", "Text", key=True, req=True),
            C("Report", "Ref", ref="Reports"),
            C("Type", "Enum", values=["Fotoğraf", "Belge", "Video", "Diğer"], label=True),
            C("Photo", "Image"),
            C("File", "File"),
            C("Date/Time", "DateTime", req=True),
            C("Submitted By", "Email", req=True),
        ],
    },
    "People": {
        "title": "Olaya Karışan Kişiler",
        "columns": [
            C("ID", "Number", key=True, req=True),
            C("Report", "Ref", ref="Reports"),
            C("Name", "Name", label=True),
            C("Phone", "Phone", req=True),
            C("Email", "Email", req=True),
        ],
    },
    "Sites": {
        "title": "Mekanlar",
        "columns": [
            C("ID", "Text", key=True, req=True),
            C("Name", "Name", label=True),
            C("Address", "Address"),
            C("Image", "Image"),
            C("Primary Contact Email", "Email", req=True),
            C("Primary Contact Mobile", "Phone", req=True),
        ],
    },
    "Araçlar": {
        "title": "Araçlar",
        "columns": [
            C("Plaka", "Text", key=True, label=True, req=True),
            C("Make", "Text"),
            C("Model", "Text"),
            C("VIN", "Text"),
            C("Kullanıcı Adı", "Ref", ref="Users"),
            C("Arac _Tipi(Birim)", "Text"),
            C("ISG_Kaptani", "Text"),
            C("Muhendis", "Text"),
            C("Yonetici", "Text"),
            C("Son Konum", "LatLong"),
            C("Son Guncelleme", "DateTime"),
            C("Durum", "Text"),
            C("Yıl", "Text"),
            C("Yakıt Türü", "Text"),
            C("Son Periyodik Bakim", "Date", req=True),
            C("Son Muayene", "Date", req=True),
            C("Son Kaza", "Date"),
            C("Guncel KM", "Number", req=True),
            C("Bakim Periyodu KM", "Number", req=True),
            C("Son Bakim KM", "Number", req=True),
        ],
    },
    "AraçEkipman": {
        "title": "Araç Ekipmanları",
        "sheet": "AraçEkipman Tablosu",
        "columns": [
            C("Ekipman_ID", "Text", key=True, req=True),
            C("Plaka", "Ref", ref="Araçlar", req=True),
            C("Araç Tipi", "Text"),
            C("Ekipman_Adı", "Text", label=True),
        ],
    },
    "Sayfa2": {
        "title": "Stok Takip",
        "columns": [
            C("Ekipman Adı", "Text", key=True, label=True, req=True),
            C("Stok_ID", "Text", req=True),
            C("Plaka", "Text"),
            C("Mevcut Adet", "Number", req=True),
            C("Kritik Seviye", "Number", req=True),
        ],
    },
    "Bakımlist": {
        "title": "Bakım Listesi",
        "columns": [
            C("YS Sipariş No", "Number", key=True, req=True),
            C("Teknik birim(İstasyon Kodu)", "Text", label=True, req=True),
            C("Üretim yeri", "Number"),
            C("Sorumlu işyeri", "Text"),
            C("Kısa tanım", "Text"),
            C("Evre", "Number"),
            C("YS BO Aktivite Türü", "Number"),
            C("Plaka Kodu", "Text"),
            C("YS ISU Sistem Durumu", "Text"),
            C("YS ISU Kullanıcı Durumu", "Text"),
            C("YS ERP Sistem Durumu", "Text"),
            C("YS ERP Kullanıcı Durumu", "Text"),
            C("YS Tamamlanma Tarihi", "Date"),
            C("Ekipman", "Number"),
            C("AE Asset ID", "Text"),
            C("İL", "Enum", values=ILLER),
            C("İLÇE", "Text"),
            C("AY", "Number"),
            C("YIL", "Number"),
            C("ESKİ FİDER UZUNLUK", "Decimal"),
            C("YENİ FİDER UZUNLUK", "Decimal"),
            C("MAK FİDER UZUNLUK", "Decimal"),
        ],
    },
    "AI_Logs": {
        "title": "Görev Atama Kayıtları",
        "columns": [
            C("Tarih", "DateTime", key=True, label=True, req=True),
            C("Gorev_ID", "Text"),
            C("Rapor_Ref", "Ref", ref="Reports"),
            C("Atanan_Arac", "Ref", ref="Araçlar"),
            C("Gorev_Aciklamasi", "Text"),
            C("Oncelik", "Text"),
            C("Durum", "Enum", values=["Atandı", "Başlandı", "Bitti"]),
        ],
    },
}


def columns(table):
    return TABLES[table]["columns"]


def key_col(table):
    return next(c[0] for c in columns(table) if c[2].get("key"))


def label_col(table):
    for c in columns(table):
        if c[2].get("label"):
            return c[0]
    return key_col(table)


SQL_TYPES = {"Number": "INTEGER", "Decimal": "REAL", "YesNo": "INTEGER"}
