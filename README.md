# ⚡ EnerjisahaDA (Python)

Google AppSheet'te geliştirilen **EnerjisahaDA** saha arıza / bakım / İSG uygulamasının
Python + [Streamlit](https://streamlit.io) ile yeniden yazılmış sürümü. Veriler yerel bir
SQLite veritabanında tutulur; Google Sheets'ten indirilen Excel dosyaları içe aktarılabilir.

## Özellikler

| AppSheet'teki karşılığı | Python sürümü |
|---|---|
| Login + Users tablosu, Lead / Worker rolleri | Giriş ekranı, rol bazlı menü, şifreler PBKDF2 ile özetlenir |
| Sayfa1 (Arızalar), `MyTasks` slice | Arıza listesi, yeni arıza, **Görevlerim** (çalışan) |
| Hızlı_Atama_Ekrani | Elle veya otomatik atama (istasyon yetkisi + müsaitlik + iş yükü) |
| Başlangıç / İş Bitiş Fotoğrafı akışı | İşe başla → işi bitir → onaya gönder (fotoğraf zorunlu) |
| Lead Onay Ekranı, Malzeme Onayı | Onayla / geri gönder, onaylanan malzeme stoktan düşer |
| Malzeme önerisi (webhook / AI) | Arıza açıklamasından anahtar kelime ile öneri (`logic.MALZEME_KURALLARI`) |
| Müsait / Meşgul botları | İşe başlayınca Meşgul, bitirince Müsait; çalışan elle de değiştirebilir |
| Arıza / Araç / Risk haritaları | Harita sayfası (kronik arızalı trafolar dahil) |
| SAIDI, SAIFI, Durum, Kaynak, Sebep, İlçe analizleri, Performans | Analiz paneli (Plotly grafikler, il ve tarih filtresi) |
| Reports, Evidence, People, Takvim, Incident Chart | Olay/Kaza raporları, kanıt ve kişi ekleme, takvim, grafik |
| Görevlerim + TaskMessages | Görevler ve görev içi mesajlaşma |
| Araçlar, Aracım, AraçEkipman | Araç listesi, bakım/muayene uyarıları, çalışanın kendi aracı |
| Bakımlist (2./3. seviye) | Bakım listesi, il/yıl/seviye filtresi |
| Sayfa2 (Stok Takip) | Stok, kritik seviye uyarısı, kullanılan malzemeler |
| — | Veri Yönetimi: Excel/CSV içe aktarma, tüm veriyi Excel'e yedekleme, tüm tablolar için düzenleme |

## Kurulum

Python 3.10+ gerekir.

```bash
pip install -r requirements.txt
python seed.py          # isteğe bağlı: hayali örnek verilerle doldurur
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` açılır. Örnek veriyle gelen hesaplar:

| Rol | Kullanıcı | Şifre |
|---|---|---|
| Lead | lead@enerjisaha.local | lead123 |
| Worker | worker1@enerjisaha.local | worker123 |

`seed.py` çalıştırılmazsa ilk açılışta yönetici hesabı oluşturma ekranı gelir.
`python seed.py --reset` veritabanını silip örnek veriyi yeniden kurar.

## AppSheet verilerini taşıma

1. AppSheet'in bağlı olduğu Google Sheets dosyasını açın → **Dosya → İndir → Microsoft Excel (.xlsx)**.
2. Uygulamada Lead hesabıyla **🗄️ Veri Yönetimi** sayfasına girip dosyayı yükleyin.
3. Her sayfa aynı adlı tabloya eşlenir (ör. `Sayfa1`, `Users`, `Trafolar`); gerekirse elle seçin.
   Sütunlar başlık adıyla eşleşir, tanınmayanlar atlanır ve listelenir.

AppSheet'teki düz metin şifreler, kullanıcı ilk giriş yaptığında otomatik olarak özetlenir.

## Yapı

```
app.py       Ekranlar ve menü
schema.py    Tablo/sütun tanımları (AppSheet'teki şemanın karşılığı)
db.py        SQLite erişimi, içe aktarma, dosya yükleme
logic.py     İş kuralları: slice'lar, atama, onay, botlar, malzeme önerisi
ui.py        Şemadan otomatik form / tablo / detay üretimi
auth.py      Giriş ve şifre özetleme
seed.py      Hayali örnek veri
tests/       pytest duman testleri
```

Veriler ve yüklenen fotoğraflar `data/` klasöründe tutulur (git'e eklenmez).
Farklı bir konum için `ENERJISAHA_DATA` ortam değişkenini ayarlayın.

## Test

```bash
pip install pytest
python -m pytest -q
```

## AppSheet'ten farklar

- E-posta ve webhook otomasyonları (New Incident Reported vb.) taşınmadı; olaylar `AI_Logs` tablosuna kaydedilir.
- Yapay zekâ ile malzeme önerisi yerine düzenlenebilir anahtar kelime kuralları kullanılır.
- İmza alanı çizim yerine görsel yükleme olarak çalışır.
- `Araçlar.Plaka` AppSheet'te sayı tipindeydi; gerçek plakalar için metin yapıldı.
