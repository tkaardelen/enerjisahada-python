"""EnerjiSahada — AppSheet uygulamasının Python (Streamlit) sürümü.

Çalıştırma:  streamlit run app.py
"""
import io
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

import auth
import db
import logic
import ui
from schema import DURUMLAR, TABLES

st.set_page_config(page_title="EnerjiSahada", page_icon="⚡", layout="wide")
db.init_db()

DURUM_RENK = {"BEKLENİYOR": "🟡", "ARIZA GİDERİLİYOR": "🔵", "ONAY BEKLENİYOR": "🟣",
              "TAMAMLANDI": "🟢", "ARIZALI": "🔴"}


# ======================================================================
# Giriş
# ======================================================================
def login_page():
    st.title("⚡ EnerjiSahada")
    st.caption("Saha arıza, bakım ve İSG yönetimi")
    if db.count("Users") == 0:
        st.warning("Henüz kullanıcı yok. Örnek verileri yüklemek için terminalde `python seed.py` çalıştırın "
                   "veya aşağıdan ilk yönetici hesabını oluşturun.")
        with st.form("first_admin"):
            email = st.text_input("E-posta")
            name = st.text_input("Ad Soyad")
            pw = st.text_input("Şifre", type="password")
            if st.form_submit_button("Yönetici oluştur", type="primary") and email and pw:
                db.insert("Users", {"Username": email.strip().lower(), "UserID": "LEAD01", "Name": name,
                                    "Role": "Lead", "Active": "TRUE", "Password": auth.hash_password(pw)})
                st.success("Oluşturuldu, şimdi giriş yapabilirsiniz.")
                st.rerun()
        return
    with st.form("login"):
        u = st.text_input("Kullanıcı adı (e-posta)")
        p = st.text_input("Şifre", type="password")
        if st.form_submit_button("Giriş", type="primary"):
            user = auth.login(u, p)
            if user:
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Kullanıcı adı veya şifre hatalı ya da hesap pasif.")


# ======================================================================
# Ortak parçalar
# ======================================================================
def fault_card(row, show_assignee=True):
    durum = row.get("Durum") or "—"
    title = f"{DURUM_RENK.get(durum, '⚪')} #{row['ID']} · {row.get('İstasyon') or '-'} · {durum}"
    with st.container(border=True):
        st.markdown(f"**{title}**")
        c1, c2, c3 = st.columns(3)
        c1.caption(f"Başlama: {row.get('Kesinti Başlama Zamanı') or '-'}")
        c2.caption(f"Etkilenen: {int(row['TOPLAM Etkilenen Kullanıcı'] or 0) if not ui.empty(row.get('TOPLAM Etkilenen Kullanıcı')) else '-'} kullanıcı")
        if show_assignee:
            c3.caption(f"Atanan: {row.get('AtananWorkerEmail') or 'atanmadı'}")
        if row.get("Kesinti Nedenine İlişkin Açıklama"):
            st.write(row["Kesinti Nedenine İlişkin Açıklama"])
        if row.get("Malzeme Önerisi"):
            st.caption(f"🧰 Malzeme önerisi: {row['Malzeme Önerisi']}")


def map_frame(frame, col, label_col):
    pts = []
    for _, r in frame.iterrows():
        ll = ui.parse_latlong(r.get(col))
        if ll:
            pts.append({"lat": ll[0], "lon": ll[1], "Ad": r.get(label_col)})
    return pd.DataFrame(pts)


# ======================================================================
# Sayfalar
# ======================================================================
def page_panel(user):
    st.header(f"Merhaba, {user.get('Name') or user['Username']}")
    f = db.df("Sayfa1")
    if user["Role"] == "Lead":
        c = st.columns(5)
        for i, d in enumerate(DURUMLAR):
            c[i].metric(f"{DURUM_RENK[d]} {d.title()}", int((f["Durum"] == d).sum()) if not f.empty else 0)
        c = st.columns(4)
        c[0].metric("Atanmamış arıza", len(logic.unassigned()))
        c[1].metric("Müsait çalışan", len(logic.workers(only_available=True)))
        stok = db.df("Sayfa2")
        c[2].metric("Kritik stok", int((stok["Mevcut Adet"] <= stok["Kritik Seviye"]).sum()) if not stok.empty else 0)
        ar = db.df("Araçlar")
        c[3].metric("Bakım/muayene uyarısı", sum(1 for a in logic.vehicle_alerts(ar) if a) if not ar.empty else 0)
        st.subheader("Onay bekleyen işler")
        w = logic.waiting_approval()
        if w.empty:
            st.info("Onay bekleyen iş yok.")
        for _, r in w.head(5).iterrows():
            fault_card(r.to_dict())
    else:
        t = logic.my_tasks(user["Username"])
        me = db.get("Users", user["Username"]) or {}
        c = st.columns(3)
        c[0].metric("Açık işlerim", len(t))
        c[1].metric("Durumum", me.get("Worker") or "Müsait")
        done = f[(f["AtananWorkerEmail"] == user["Username"]) & (f["Durum"] == "TAMAMLANDI")] if not f.empty else f
        c[2].metric("Tamamladığım", len(done))
        if t.empty:
            st.success("Size atanmış açık arıza yok. 🎉")
        for _, r in t.iterrows():
            fault_card(r.to_dict(), show_assignee=False)


def page_my_tasks(user):
    """Çalışanın Görevlerim (MyTasks) ekranı: işe başla / işi bitir."""
    st.header("🛠️ Görevlerim")
    t = logic.my_tasks(user["Username"])
    if t.empty:
        st.success("Size atanmış açık arıza yok.")
        return
    for _, r in t.iterrows():
        r = r.to_dict()
        fault_card(r, show_assignee=False)
        aid = r["ID"]
        ll = ui.parse_latlong(r.get("Harita_Konumu"))
        if ll:
            st.link_button("📍 Yol tarifi", f"https://www.google.com/maps/dir/?api=1&destination={ll[0]},{ll[1]}")
        if r["Durum"] == "BEKLENİYOR":
            with st.expander("▶️ İşe başla"):
                foto = st.file_uploader("Başlangıç fotoğrafı *", type=["png", "jpg", "jpeg", "webp"], key=f"bf_{aid}")
                cam = None
                if st.checkbox("📷 Kamerayı kullan", key=f"bcam_{aid}"):
                    cam = st.camera_input("Fotoğraf çek", key=f"bc_{aid}")
                if st.button("İşe başla", key=f"start_{aid}", type="primary"):
                    src = foto or cam
                    if not src:
                        st.error("Başlangıç fotoğrafı zorunlu.")
                    else:
                        logic.start_work(aid, db.save_upload(src), user["Username"])
                        st.rerun()
        else:
            with st.expander("✅ İşi bitir"):
                mats = db.df("IsMalzemeleri", "WHERE ArizaID=?", (aid,))
                if not mats.empty:
                    st.caption("Önerilen malzemeler")
                    st.dataframe(mats[["Malzeme", "Miktar", "Birim", "Kaynak"]], hide_index=True)
                foto = st.file_uploader("İş bitiş fotoğrafı *", type=["png", "jpg", "jpeg", "webp"], key=f"ef_{aid}")
                foto2 = st.file_uploader("İş bitiş fotoğrafı 2", type=["png", "jpg", "jpeg", "webp"], key=f"ef2_{aid}")
                ek = st.text_area("Ek kullanılan malzemeler", key=f"ek_{aid}",
                                  help="Önerilerde olmayan malzemeleri virgülle ayırarak yazın (ör. Klemens 4 adet)")
                if st.button("İşi bitir, onaya gönder", key=f"fin_{aid}", type="primary"):
                    if not foto:
                        st.error("İş bitiş fotoğrafı zorunlu.")
                    else:
                        if ek:
                            for item in [x.strip() for x in ek.split(",") if x.strip()]:
                                db.insert("IsMalzemeleri", {"ArizaID": aid, "Malzeme": item, "Birim": "adet",
                                                            "Miktar": 1, "Kaynak": "Manuel", "Onaylandı": 0})
                        logic.finish_work(aid, db.save_upload(foto), db.save_upload(foto2), ek, user["Username"])
                        st.success("Onaya gönderildi.")
                        st.rerun()


def page_faults(user):
    st.header("⚠️ Arızalar")
    tab_list, tab_new, tab_assign, tab_approve = st.tabs(["Liste", "Yeni Arıza", "Hızlı Atama", "Lead Onay Ekranı"])

    with tab_list:
        sel = st.multiselect("Durum filtresi", DURUMLAR, default=[d for d in DURUMLAR if d != "TAMAMLANDI"])
        where = f"WHERE Durum IN ({','.join('?' * len(sel))}) ORDER BY ID DESC" if sel else "ORDER BY ID DESC"
        ui.crud_page("Sayfa1", where, tuple(sel), allow_add=False, prefix="faults")

    with tab_new:
        vals = ui.form("Sayfa1", skip=("Durum", "Atama Zamanı", "Başlangıç Fotoğrafı", "İş Bitiş Zamanı",
                                       "İş Bitiş Fotoğrafı", "İş Bitiş Fotoğrafı_2", "Malzeme Önerisi",
                                       "Malzeme Onayı", "Malzeme Ekleme"),
                       key_prefix="newfault", submit="Arıza kaydını oluştur")
        if vals is not None:
            aid = logic.create_fault(vals)
            st.success(f"Arıza #{aid} oluşturuldu. Malzeme önerisi: {db.get('Sayfa1', aid).get('Malzeme Önerisi') or 'yok'}")

    with tab_assign:
        un = logic.unassigned()
        ws = logic.workers()
        if un.empty:
            st.success("Atanmamış arıza yok.")
        else:
            st.caption(f"{len(un)} atanmamış arıza · {len(logic.workers(True))} müsait çalışan")
            if st.button("⚡ Hepsini otomatik ata", type="primary"):
                for aid in un["ID"]:
                    logic.auto_assign(int(aid))
                st.rerun()
            labels = {r["Username"]: f"{r['Name'] or r['Username']} · {r['Worker'] or 'Müsait'}" for _, r in ws.iterrows()}
            for _, r in un.iterrows():
                r = r.to_dict()
                fault_card(r)
                c1, c2, c3 = st.columns([3, 1, 1])
                w = c1.selectbox("Çalışan", list(labels), format_func=labels.get, key=f"as_{r['ID']}",
                                 label_visibility="collapsed")
                if c2.button("Ata", key=f"asb_{r['ID']}"):
                    logic.assign(r["ID"], w)
                    st.rerun()
                if c3.button("Otomatik", key=f"aut_{r['ID']}"):
                    logic.auto_assign(r["ID"])
                    st.rerun()

    with tab_approve:
        w = logic.waiting_approval()
        if w.empty:
            st.info("Onay bekleyen iş yok.")
        for _, r in w.iterrows():
            r = r.to_dict()
            fault_card(r)
            ui.detail("Sayfa1", {k: r[k] for k in ("Başlangıç Fotoğrafı", "İş Bitiş Fotoğrafı", "İş Bitiş Fotoğrafı_2",
                                                   "İş Bitiş Zamanı", "Kesinti/Kademe Süresi", "Malzeme Ekleme")})
            mats = db.df("IsMalzemeleri", "WHERE ArizaID=?", (r["ID"],))
            names = mats["Malzeme"].tolist()
            chosen = st.multiselect("Onaylanan malzemeler", names, default=names, key=f"mo_{r['ID']}")
            c1, c2 = st.columns(2)
            if c1.button("✅ Onayla (TAMAMLANDI)", key=f"ok_{r['ID']}", type="primary"):
                logic.approve(r["ID"], chosen)
                st.rerun()
            if c2.button("↩️ Geri gönder", key=f"rej_{r['ID']}"):
                logic.reject(r["ID"])
                st.rerun()


def page_map(user):
    st.header("🗺️ Harita")
    t1, t2, t3 = st.tabs(["Arıza Haritası", "Araç Konumları", "Risk Haritası (Kronik Arızalı Trafolar)"])
    with t1:
        f = db.df("Sayfa1")
        if not f.empty:
            durum = st.multiselect("Durum", DURUMLAR, default=["BEKLENİYOR", "ARIZA GİDERİLİYOR", "ONAY BEKLENİYOR"])
            f = f[f["Durum"].isin(durum)]
        m = map_frame(f, "Harita_Konumu", "ID") if not f.empty else pd.DataFrame()
        if m.empty:
            st.info("Konum bilgisi olan arıza yok.")
        else:
            st.map(m, latitude="lat", longitude="lon", size=300)
            st.dataframe(ui.display_frame("Sayfa1", f[["ID", "İstasyon", "Durum", "AtananWorkerEmail",
                                                       "Kesinti Başlama Zamanı"]]), hide_index=True)
    with t2:
        a = db.df("Araçlar")
        if user["Role"] != "Lead":
            a = a[a["Kullanıcı Adı"] == user["Username"]]
        m = map_frame(a, "Son Konum", "Plaka") if not a.empty else pd.DataFrame()
        if m.empty:
            st.info("Konum bilgisi olan araç yok.")
        else:
            st.map(m, latitude="lat", longitude="lon", size=400, color="#0044ff")
            st.dataframe(a[["Plaka", "Make", "Model", "Kullanıcı Adı", "Son Konum", "Son Guncelleme"]], hide_index=True)
    with t3:
        n = st.slider("En az arıza sayısı", 1, 10, 2)
        k = logic.chronic_transformers(n)
        if k.empty:
            st.info("Bu eşikte kronik arızalı trafo yok.")
        else:
            m = map_frame(k, "Konum", "İstasyon")
            if not m.empty:
                st.map(m, latitude="lat", longitude="lon", size=600, color="#ff0000")
            st.dataframe(k, hide_index=True)


def page_analysis(user):
    st.header("📊 Arıza Analiz Paneli")
    f = logic.analysis_frame()
    if f.empty:
        st.info("Veri yok.")
        return
    c1, c2, c3 = st.columns(3)
    il = c1.multiselect("İl", sorted(f["İl"].dropna().unique()))
    if il:
        f = f[f["İl"].isin(il)]
    rng = c2.date_input("Tarih aralığı", value=(), format="DD.MM.YYYY")
    if len(rng) == 2:
        f = f[(f["baslama"].dt.date >= rng[0]) & (f["baslama"].dt.date <= rng[1])]
    c3.metric("Kayıt", len(f))

    k = st.columns(4)
    k[0].metric("Toplam SAIDI", f"{f['TOPLAM-SAIDI'].sum():.4f}")
    k[1].metric("Toplam SAIFI", f"{f['TOPLAM-SAIFI'].sum():.4f}")
    k[2].metric("Etkilenen kullanıcı", f"{int(f['TOPLAM Etkilenen Kullanıcı'].sum()):,}".replace(",", "."))
    ort = f["Onarım Süresi (saat)"].mean()
    k[3].metric("Ort. onarım süresi", f"{ort:.1f} sa" if pd.notna(ort) else "-")

    g1, g2 = st.columns(2)
    monthly = f.groupby("Ay")[["TOPLAM-SAIDI", "TOPLAM-SAIFI"]].sum().reset_index()
    g1.plotly_chart(px.line(monthly, x="Ay", y="TOPLAM-SAIDI", markers=True, title="SAIDI Analiz (aylık)"),
                    use_container_width=True)
    g2.plotly_chart(px.bar(monthly, x="Ay", y="TOPLAM-SAIFI", title="SAIFI Analiz (aylık)"), use_container_width=True)

    g1, g2, g3 = st.columns(3)
    for g, col, title in ((g1, "Durum", "Durum Analiz"), (g2, "Kaynağa Göre", "Kaynağa Göre Analiz"),
                          (g3, "Sebebe Göre", "Sebebe Göre Analiz")):
        s = f[col].fillna("Belirtilmemiş").value_counts().reset_index()
        s.columns = [col, "Adet"]
        g.plotly_chart(px.pie(s, names=col, values="Adet", hole=0.5, title=title), use_container_width=True)

    g1, g2 = st.columns(2)
    s = f["İlçe"].fillna("Belirtilmemiş").value_counts().reset_index()
    s.columns = ["İlçe", "Adet"]
    g1.plotly_chart(px.pie(s, names="İlçe", values="Adet", hole=0.5, title="İlçe Analizi"), use_container_width=True)
    done = f[f["Durum"].isin(["TAMAMLANDI", "ONAY BEKLENİYOR"]) & f["bitis"].notna()]
    if not done.empty:
        perf = done.groupby("AtananWorkerEmail").agg(
            İş=("ID", "count"), Ort_Süre_saat=("Onarım Süresi (saat)", "mean")).reset_index()
        g2.plotly_chart(px.bar(perf, x="AtananWorkerEmail", y="İş", color="Ort_Süre_saat",
                               title="Performans Analizi"), use_container_width=True)


def page_reports(user):
    st.header("📝 Olay / Kaza Raporları")
    is_lead = user["Role"] == "Lead"
    tabs = st.tabs(["Raporlar", "Rapor Oluştur", "Takvim", "Grafik"])
    with tabs[0]:
        where, params = ("", ()) if is_lead else ("WHERE \"Submitted by\"=?", (user["Username"],))
        ui.crud_page("Reports", where, params, allow_add=False, allow_edit=True, prefix="rep")
        r = db.df("Reports", where, params)
        if not r.empty:
            sel = st.session_state.get("rep_sel")
            if sel:
                st.subheader("Kanıtlar ve olaya karışan kişiler")
                c1, c2 = st.columns(2)
                with c1:
                    ev = db.df("Evidence", "WHERE Report=?", (sel,))
                    for _, e in ev.iterrows():
                        st.caption(f"{e['Type']} · {e['Date/Time']} · {e['Submitted By']}")
                        p = db.file_path(e["Photo"])
                        if p:
                            st.image(p, width=200)
                    with st.form(f"ev_{sel}", clear_on_submit=True):
                        typ = st.selectbox("Tür", ["Fotoğraf", "Belge", "Video", "Diğer"])
                        ph = st.file_uploader("Fotoğraf", type=["png", "jpg", "jpeg", "webp"])
                        fl = st.file_uploader("Dosya")
                        if st.form_submit_button("Kanıt ekle"):
                            db.insert("Evidence", {"Report": sel, "Type": typ, "Photo": db.save_upload(ph),
                                                   "File": db.save_upload(fl), "Date/Time": datetime.now(),
                                                   "Submitted By": user["Username"]})
                            st.rerun()
                with c2:
                    pp = db.df("People", "WHERE Report=?", (sel,))
                    if not pp.empty:
                        st.dataframe(pp[["Name", "Phone", "Email"]], hide_index=True)
                    with st.form(f"pp_{sel}", clear_on_submit=True):
                        n = st.text_input("Ad Soyad")
                        ph = st.text_input("Telefon")
                        em = st.text_input("E-posta")
                        if st.form_submit_button("Kişi ekle") and n and ph and em:
                            db.insert("People", {"Report": sel, "Name": n, "Phone": ph, "Email": em})
                            st.rerun()
    with tabs[1]:
        vals = ui.form("Reports", skip=("Submitted by",) if not is_lead else (), key_prefix="newrep",
                       submit="Raporu kaydet")
        if vals is not None:
            if not is_lead:
                vals["Submitted by"] = user["Username"]
            rid = db.insert("Reports", vals)
            if vals.get("Status") == "Submitted":
                db.insert("AI_Logs", {"Gorev_ID": rid, "Rapor_Ref": rid, "Atanan_Arac": vals.get("Atanan Araç"),
                                      "Gorev_Aciklamasi": f"Olay raporu: {vals.get('KazaTürü') or ''}",
                                      "Oncelik": vals.get("Öncelik"), "Durum": "Atandı"})
            st.success("Rapor kaydedildi.")
    r = db.df("Reports")
    with tabs[2]:
        if r.empty:
            st.info("Rapor yok.")
        else:
            r["tarih"] = pd.to_datetime(r["Tarih/zaman"], errors="coerce")
            ay = st.selectbox("Ay", sorted(r["tarih"].dt.to_period("M").dropna().astype(str).unique(), reverse=True))
            sub = r[r["tarih"].dt.to_period("M").astype(str) == ay].sort_values("tarih")
            for d, grp in sub.groupby(sub["tarih"].dt.date):
                st.markdown(f"**{d.strftime('%d.%m.%Y')}**")
                for _, x in grp.iterrows():
                    st.write(f"• {x['KazaTürü'] or '-'} · {x['Öncelik'] or '-'} · {x['Status']}")
    with tabs[3]:
        s = r[r["Status"] == "Submitted"] if not r.empty else r
        if s.empty:
            st.info("Gönderilmiş rapor yok.")
        else:
            c = s["KazaTürü"].fillna("Belirtilmemiş").value_counts().reset_index()
            c.columns = ["KazaTürü", "Adet"]
            st.plotly_chart(px.pie(c, names="KazaTürü", values="Adet", title="Incident Chart"), use_container_width=True)


def page_tasks(user):
    st.header("📋 Görevler")
    is_lead = user["Role"] == "Lead"
    if is_lead:
        where, params = "", ()
    else:
        where, params = "WHERE Assignee=? OR CreatedBy=?", (user["Username"], user["Username"])
    t1, t2 = st.tabs(["Görev listesi", "Verdiğim Görevler"])
    with t1:
        ui.crud_page("Görevlerim", where, params, prefix="tasks")
        sel = st.session_state.get("tasks_sel")
        if sel:
            st.subheader("💬 Mesajlar")
            m = db.df("TaskMessages", "WHERE TaskID=? ORDER BY MessageTime", (sel,))
            for _, x in m.iterrows():
                with st.chat_message("user" if x["Sender"] == user["Username"] else "assistant"):
                    st.caption(f"{x['Sender']} · {x['MessageTime']}")
                    st.write(x["MessageText"])
            msg = st.chat_input("Mesaj yaz")
            if msg:
                db.insert("TaskMessages", {"TaskID": sel, "Sender": user["Username"], "MessageText": msg,
                                           "MessageTime": datetime.now()})
                st.rerun()
    with t2:
        mine = db.df("Görevlerim", "WHERE CreatedBy=?", (user["Username"],))
        st.dataframe(ui.display_frame("Görevlerim", mine), hide_index=True, use_container_width=True)


def page_vehicles(user):
    st.header("🚚 Araçlar")
    a = db.df("Araçlar")
    if user["Role"] != "Lead":
        st.subheader("Aracım")
        a = a[a["Kullanıcı Adı"] == user["Username"]]
        if a.empty:
            st.info("Size kayıtlı araç yok.")
            return
        for _, v in a.iterrows():
            v = v.to_dict()
            ui.detail("Araçlar", v)
            uy = logic.vehicle_alerts(pd.DataFrame([v]))[0]
            if uy:
                st.warning(uy)
            with st.form(f"km_{v['Plaka']}"):
                km = st.number_input("Güncel KM", value=int(v["Guncel KM"] or 0), step=1)
                konum = st.text_input("Son konum (enlem, boylam)", value=v.get("Son Konum") or "")
                if st.form_submit_button("Güncelle"):
                    db.update("Araçlar", v["Plaka"], {"Guncel KM": km, "Son Konum": konum,
                                                      "Son Guncelleme": datetime.now()})
                    st.rerun()
        return
    if not a.empty:
        a = a.assign(Uyarı=logic.vehicle_alerts(a))
        al = a[a["Uyarı"] != ""]
        if not al.empty:
            st.warning(f"{len(al)} araçta bakım/muayene uyarısı var.")
            st.dataframe(al[["Plaka", "Make", "Model", "Kullanıcı Adı", "Uyarı"]], hide_index=True)
    t1, t2 = st.tabs(["Araçlar", "Araç Ekipmanları"])
    with t1:
        ui.crud_page("Araçlar", prefix="veh")
    with t2:
        ui.crud_page("AraçEkipman", prefix="vehq")


def page_maintenance(user):
    st.header("🔧 Bakımlar")
    b = db.df("Bakımlist")
    c1, c2, c3 = st.columns(3)
    il = c1.selectbox("İl", [""] + sorted(b["İL"].dropna().unique().tolist())) if not b.empty else ""
    yil = c2.selectbox("Yıl", [""] + sorted(b["YIL"].dropna().astype(int).unique().tolist())) if not b.empty else ""
    evre = c3.selectbox("Seviye (Evre)", ["", 2, 3])
    cond, params = [], []
    if il:
        cond.append("\"İL\"=?"); params.append(il)
    if yil:
        cond.append("YIL=?"); params.append(int(yil))
    if evre:
        cond.append("Evre=?"); params.append(evre)
    where = ("WHERE " + " AND ".join(cond)) if cond else ""
    ui.crud_page("Bakımlist", where, tuple(params), allow_edit=user["Role"] == "Lead",
                 allow_add=user["Role"] == "Lead", prefix="bak")


def page_stock(user):
    st.header("📦 Stok Takip")
    s = db.df("Sayfa2")
    if not s.empty:
        kr = s[s["Mevcut Adet"] <= s["Kritik Seviye"]]
        if not kr.empty:
            st.error("Kritik seviyedeki malzemeler: " + ", ".join(kr["Ekipman Adı"]))
        st.plotly_chart(px.bar(s, x="Ekipman Adı", y=["Mevcut Adet", "Kritik Seviye"], barmode="group"),
                        use_container_width=True)
    ui.crud_page("Sayfa2", allow_edit=user["Role"] == "Lead", allow_add=user["Role"] == "Lead", prefix="stk")
    st.subheader("Kullanılan malzemeler")
    m = db.df("IsMalzemeleri", "WHERE Onaylandı=1")
    if m.empty:
        st.caption("Henüz onaylanmış malzeme kullanımı yok.")
    else:
        st.dataframe(m.groupby(["Malzeme", "Birim"])["Miktar"].sum().reset_index(), hide_index=True)


def page_users(user):
    st.header("👷 Çalışanlar")
    ui.crud_page("Users", prefix="usr")
    st.subheader("Şifre belirle / yeni kullanıcı şifresi")
    us = db.df("Users")
    with st.form("pw"):
        who = st.selectbox("Kullanıcı", us["Username"].tolist() if not us.empty else [])
        pw = st.text_input("Yeni şifre", type="password")
        if st.form_submit_button("Şifreyi kaydet") and who and pw:
            db.update("Users", who, {"Password": auth.hash_password(pw)})
            st.success("Şifre güncellendi.")


def page_data(user):
    st.header("🗄️ Veri Yönetimi")
    st.markdown(
        "AppSheet verileriniz Google Sheets'te duruyor. **Dosya → İndir → Microsoft Excel (.xlsx)** ile "
        "indirip buradan yükleyin. Her sayfa, aynı addaki tabloya sütun başlıklarına göre aktarılır.")
    up = st.file_uploader("Excel (.xlsx) veya CSV", type=["xlsx", "csv"])
    if up is not None:
        if up.name.lower().endswith(".csv"):
            sheets = {"CSV": pd.read_csv(up)}
        else:
            sheets = pd.read_excel(up, sheet_name=None)
        sheet_to_table = {t: t for t in TABLES}
        sheet_to_table.update({m.get("sheet"): t for t, m in TABLES.items() if m.get("sheet")})
        replace = st.checkbox("Mevcut kayıtları sil ve yerine yaz", value=False)
        plan = []
        for sh, frame in sheets.items():
            default = sheet_to_table.get(sh, "")
            tbl = st.selectbox(f"'{sh}' sayfası ({len(frame)} satır) →", [""] + list(TABLES),
                               index=([""] + list(TABLES)).index(default) if default else 0, key=f"imp_{sh}")
            if tbl:
                plan.append((sh, tbl, frame))
        if plan and st.button("İçe aktar", type="primary"):
            for sh, tbl, frame in plan:
                try:
                    n, skipped = db.import_frame(tbl, frame, replace)
                    st.success(f"{sh} → {tbl}: {n} satır aktarıldı." + (f" Atlanan sütunlar: {', '.join(skipped)}" if skipped else ""))
                except ValueError as e:
                    st.error(f"{sh}: {e}")

    st.subheader("Dışa aktar")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for t, m in TABLES.items():
            frame = db.df(t)
            if t == "Users":
                frame = frame.drop(columns=["Password"])
            frame.to_excel(xw, sheet_name=(m.get("sheet") or t)[:31], index=False)
    st.download_button("Tüm verileri Excel olarak indir", buf.getvalue(), "enerjisahada_yedek.xlsx")

    st.subheader("Tablolar")
    t = st.selectbox("Tablo", list(TABLES), format_func=lambda x: f"{TABLES[x]['title']} ({x})")
    ui.crud_page(t, prefix=f"data_{t}")


# ======================================================================
# Yönlendirme
# ======================================================================
LEAD_PAGES = {
    "🏠 Panel": page_panel, "⚠️ Arızalar": page_faults, "🗺️ Harita": page_map, "📊 Analiz": page_analysis,
    "📝 Olay Raporları": page_reports, "📋 Görevler": page_tasks, "🚚 Araçlar": page_vehicles,
    "🔧 Bakımlar": page_maintenance, "📦 Stok Takip": page_stock, "👷 Çalışanlar": page_users,
    "🗄️ Veri Yönetimi": page_data,
}
WORKER_PAGES = {
    "🏠 Panel": page_panel, "🛠️ Görevlerim": page_my_tasks, "📝 Olay Raporları": page_reports,
    "📋 Görevler": page_tasks, "🚚 Aracım": page_vehicles, "🗺️ Harita": page_map, "🔧 Bakımlar": page_maintenance,
    "📦 Stok Takip": page_stock,
}


def main():
    user = st.session_state.get("user")
    if not user:
        login_page()
        return
    pages = LEAD_PAGES if user["Role"] == "Lead" else WORKER_PAGES
    with st.sidebar:
        st.markdown(f"### ⚡ EnerjiSahada\n{user.get('Name') or ''}  \n`{user['Username']}` · {user['Role']}")
        choice = st.radio("Menü", list(pages), label_visibility="collapsed")
        if user["Role"] == "Worker":
            me = db.get("Users", user["Username"]) or {}
            durum = st.toggle("Müsaitim", value=(me.get("Worker") or "Müsait") == "Müsait")
            new = "Müsait" if durum else "Meşgul"
            if new != (me.get("Worker") or "Müsait"):
                logic.set_worker_status(user["Username"], new)
        if st.button("Çıkış"):
            st.session_state.clear()
            st.rerun()
    pages[choice](user)


main()
