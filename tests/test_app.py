"""Duman testleri: python -m pytest -q"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["ENERJISAHA_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, ROOT)

import pytest  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

import auth  # noqa: E402
import db  # noqa: E402
import logic  # noqa: E402
import seed  # noqa: E402

seed.seed()
APP = os.path.join(ROOT, "app.py")


def run_as(email, page=None):
    at = AppTest.from_file(APP, default_timeout=30)
    user = auth.login(email, "lead123" if email.startswith("lead") else "worker123")
    at.session_state["user"] = user
    at.run()
    if page:
        at.sidebar.radio[0].set_value(page).run()
    return at


def test_login_and_password_hash():
    assert auth.login("lead@enerjisaha.local", "lead123")["Role"] == "Lead"
    assert auth.login("lead@enerjisaha.local", "yanlis") is None
    assert db.get("Users", "lead@enerjisaha.local")["Password"].startswith("pbkdf2$")


def test_plaintext_password_upgraded():
    db.insert("Users", {"Username": "eski@x.local", "UserID": "E", "Role": "Worker",
                        "Active": "TRUE", "Password": "duz"})
    assert auth.login("eski@x.local", "duz") is not None
    assert db.get("Users", "eski@x.local")["Password"].startswith("pbkdf2$")


@pytest.mark.parametrize("page", ["🏠 Panel", "⚠️ Arızalar", "🗺️ Harita", "📊 Analiz", "📝 Olay Raporları",
                                  "📋 Görevler", "🚚 Araçlar", "🔧 Bakımlar", "📦 Stok Takip", "👷 Çalışanlar",
                                  "🗄️ Veri Yönetimi"])
def test_lead_pages(page):
    at = run_as("lead@enerjisaha.local", page)
    assert not at.exception, at.exception


@pytest.mark.parametrize("page", ["🏠 Panel", "🛠️ Görevlerim", "📝 Olay Raporları", "📋 Görevler", "🚚 Aracım",
                                  "🗺️ Harita", "🔧 Bakımlar", "📦 Stok Takip"])
def test_worker_pages(page):
    at = run_as("worker1@enerjisaha.local", page)
    assert not at.exception, at.exception


def test_fault_lifecycle():
    aid = logic.create_fault({"İstasyon": "TR-MAMAK-04", "Kesinti Başlama Zamanı": "2026-12-01 10:00",
                              "Kesinti Nedenine İlişkin Açıklama": "Sigorta attı",
                              "TOPLAM Etkilenen Kullanıcı": 100, "TOPLAM-SAIDI": 0.01, "TOPLAM-SAIFI": 0.001})
    assert db.get("Sayfa1", aid)["Harita_Konumu"]
    assert "Bıçaklı sigorta" in db.get("Sayfa1", aid)["Malzeme Önerisi"]
    w = logic.auto_assign(aid)
    assert w
    logic.start_work(aid, "a.jpg", w)
    assert db.get("Users", w)["Worker"] == "Meşgul"
    logic.finish_work(aid, "b.jpg", None, "", w)
    assert db.get("Sayfa1", aid)["Durum"] == "ONAY BEKLENİYOR"
    before = db.get("Sayfa2", "Bıçaklı sigorta")["Mevcut Adet"]
    logic.approve(aid, ["Bıçaklı sigorta"])
    assert db.get("Sayfa1", aid)["Durum"] == "TAMAMLANDI"
    assert db.get("Sayfa2", "Bıçaklı sigorta")["Mevcut Adet"] == before - 3


def test_new_fault_form():
    from datetime import date
    at = run_as("lead@enerjisaha.local", "⚠️ Arızalar")
    before = db.count("Sayfa1")
    p = "newfault_Sayfa1_"
    at.selectbox(key=p + "İstasyon").set_value("TR-MAMAK-04")
    at.date_input(key=p + "Kesinti Başlama Zamanı_d").set_value(date(2026, 12, 10))
    at.text_area(key=p + "Kesinti Nedenine İlişkin Açıklama").input("Kablo arızası")
    at.number_input(key=p + "TOPLAM Etkilenen Kullanıcı").set_value(250.0)
    at.number_input(key=p + "TOPLAM-SAIDI").set_value(0.02)
    at.number_input(key=p + "TOPLAM-SAIFI").set_value(0.0025)
    next(b for b in at.button if b.label == "Arıza kaydını oluştur").click().run()
    assert not at.exception, at.exception
    assert db.count("Sayfa1") == before + 1
    new = db.df("Sayfa1", "ORDER BY ID DESC LIMIT 1").iloc[0]
    assert new["Durum"] == "BEKLENİYOR" and "Ek muf" in new["Malzeme Önerisi"]


def test_import_excel_sheet():
    import pandas as pd
    frame = pd.DataFrame({"İstasyon": ["TR-YENİ-99"], "Konum": ["40.0, 33.0"], "Bölge": ["Test"],
                          "Bilinmeyen": ["x"]})
    n, skipped = db.import_frame("Trafolar", frame)
    assert n == 1 and skipped == ["Bilinmeyen"]
    assert db.get("Trafolar", "TR-YENİ-99")["Bölge"] == "Test"
