"""MSY Rip — Ayarlar penceresi (⚙).

MSY isteği:
  - CMYK + White için her renk yüzdesi
  - Kanal sıralamasını değiştir
  - Import ile renk profili yükle
  - Spot ismi yaz
  - Ripli dosyaların kaydedileceği klasörü seç
  - Kaydet → tekrar değişene kadar kalıcı
"""
from __future__ import annotations

import os

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)

from core.icc import profil_bilgi
from core.machines import MAKINELER, uygula
from core.settings import Ayarlar

KANAL_SECENEK = ['C', 'M', 'Y', 'K', 'White', 'Spot_1', 'Spot_2', 'Spot_3', 'Spot_4']


class AyarlarPenceresi(QDialog):
    def __init__(self, ayar: Ayarlar, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MSY Rip — Ayarlar")
        self.resize(620, 700)
        self.ayar = Ayarlar(**{})  # kopya
        # kopyala
        for k, v in vars(ayar).items():
            setattr(self.ayar, k, v if not isinstance(v, (list, dict)) else type(v)(v))
        self._kur()

    # ------------------------------------------------------------------
    def _kur(self):
        v = QVBoxLayout(self)

        # 0) Makine seçimi (PM19 'Printer Setup' benzeri)
        g0 = QGroupBox("Makine profili")
        h0 = QHBoxLayout(g0)
        self.makine_combo = QComboBox()
        self.makine_combo.addItems(list(MAKINELER.keys()))
        _cur = self.ayar.makine or "JLHS600EPS3200 (DTF 6PASS)"
        if _cur in MAKINELER:
            self.makine_combo.setCurrentText(_cur)
        h0.addWidget(self.makine_combo, 1)
        self.makine_lbl = QLabel("")
        self.makine_lbl.setStyleSheet("color:#666; font-size:11px;")
        h0.addWidget(self.makine_lbl)
        b_makine = QPushButton("Uygula")
        b_makine.setStyleSheet("background:#2563eb;color:white;padding:6px 16px;border-radius:5px;")
        b_makine.clicked.connect(self._makine_uygula)
        h0.addWidget(b_makine)
        # 23/11 MSY: PM22'deki gibi KULLANICI PROFILI olusturma
        # ("Mevcut ayarlari yeni profil olarak kaydet")
        b_kaydet = QPushButton("Profili Kaydet")
        b_kaydet.setToolTip("Mevcut ayarlari yeni bir makine profili olarak kaydet")
        b_kaydet.clicked.connect(self._profil_olustur)
        h0.addWidget(b_kaydet)
        b_sil = QPushButton("Sil")
        b_sil.setToolTip("Secili OZEL profili sil (fabrika profilleri silinemez)")
        b_sil.clicked.connect(self._profil_sil)
        h0.addWidget(b_sil)
        self.makine_combo.currentTextChanged.connect(self._makine_bilgi)
        # makine secimi degisir degimez tum ayarlar otomatik guncellenir
        self.makine_combo.currentIndexChanged.connect(self._makine_uygula)
        v.addWidget(g0)
        self._makine_bilgi(self.makine_combo.currentText())

        # 1) Kanal sıralaması
        g1 = QGroupBox("1) Kanal sıralaması")
        h1 = QHBoxLayout(g1)
        self.kanal_liste = QListWidget()
        self.kanal_liste.addItems(self.ayar.kanal_sirasi)
        h1.addWidget(self.kanal_liste, 1)

        kv = QVBoxLayout()
        self.kanal_combo = QComboBox()
        self.kanal_combo.addItems(KANAL_SECENEK)
        kv.addWidget(self.kanal_combo)

        b_degistir = QPushButton("Seçileni değiştir")
        b_degistir.clicked.connect(self._kanal_degistir)
        kv.addWidget(b_degistir)

        b_yukari = QPushButton("▲ Yukarı")
        b_yukari.clicked.connect(lambda: self._kanal_tasi(-1))
        kv.addWidget(b_yukari)

        b_asagi = QPushButton("▼ Aşağı")
        b_asagi.clicked.connect(lambda: self._kanal_tasi(1))
        kv.addWidget(b_asagi)
        kv.addStretch(1)
        h1.addLayout(kv)
        v.addWidget(g1)

        # 2) Renk yüzdeleri
        g2 = QGroupBox("2) Renk yüzdeleri (%)")
        f2 = QFormLayout(g2)
        self.yuzde = {}
        for ad in ('C', 'M', 'Y', 'K', 'White'):
            sb = QDoubleSpinBox()
            sb.setRange(0, 100)
            sb.setDecimals(0)
            sb.setSuffix(" %")
            sb.setValue(float(self.ayar.renk_yuzde.get(ad, 100)))
            self.yuzde[ad] = sb
            f2.addRow(ad, sb)
        v.addWidget(g2)

        # 2b) Genel renk doygunlugu (tum renkleri birlikte olcekler)
        from PyQt6.QtWidgets import QSlider
        from PyQt6.QtCore import Qt as _Qt
        g2b = QGroupBox("2b) Renk doygunlugu (tum renkler)")
        h2b = QHBoxLayout()
        self.doygun_slider = QSlider(_Qt.Orientation.Horizontal)
        self.doygun_slider.setRange(50, 120)
        self.doygun_slider.setValue(int(round(float(getattr(self.ayar, 'murekkep_limiti', 1.0)) * 100)))
        self.doygun_lbl = QLabel(f"%{self.doygun_slider.value()}")
        self.doygun_slider.valueChanged.connect(
            lambda v: self.doygun_lbl.setText(f"%{v}"))
        h2b.addWidget(self.doygun_slider, 1)
        h2b.addWidget(self.doygun_lbl)
        v.addWidget(g2b)
        # 24/11 MSY: toplam murekkep limiti + UCR (koyuluk ayarlari)
        h2c = QHBoxLayout()
        self.til_spin = QSpinBox()
        self.til_spin.setRange(100, 400)
        self.til_spin.setSuffix(" %")
        self.til_spin.setRange(0, 400)   # 0 = kapali
        self.til_spin.setValue(int(float(getattr(self.ayar, 'toplam_murekkep_limiti', 250.0))))
        self.til_spin.setToolTip(
            "Toplam murekkep limiti (C+M+Y+K). DTF icin ~%250 onerilir.\n"
            "Dusuk deger = daha acik baskı.")
        h2c.addWidget(QLabel("Toplam mürekkep limiti:"))
        h2c.addWidget(self.til_spin)
        h2c.addSpacing(16)
        self.ucr_spin = QDoubleSpinBox()
        self.ucr_spin.setRange(0.0, 1.0)
        self.ucr_spin.setSingleStep(0.1)
        self.ucr_spin.setDecimals(1)
        self.ucr_spin.setValue(float(getattr(self.ayar, 'ucr_orani', 0.6)))
        self.ucr_spin.setToolTip(
            "UCR orani: siyahi C/M/Y'den ne kadar cikaracagi (0-1).\n"
            "Yuksek = daha temiz renk, daha az camur.")
        h2c.addWidget(QLabel("UCR oranı:"))
        h2c.addWidget(self.ucr_spin)
        h2c.addSpacing(16)
        self.gamma_spin = QDoubleSpinBox()
        self.gamma_spin.setRange(0.7, 2.5)
        self.gamma_spin.setSingleStep(0.05)
        self.gamma_spin.setDecimals(2)
        self.gamma_spin.setValue(float(getattr(self.ayar, 'baski_gamma', 1.0)))
        self.gamma_spin.setToolTip(
            "Baskı gamması: 1.0 = degisiklik yok, buyuk deger = DAHA ACIK baskı.\n"
            "Koyu cikiyorsa 1.5-1.8 deneyin.")
        h2c.addWidget(QLabel("Baskı gamması:"))
        h2c.addWidget(self.gamma_spin)
        h2c.addSpacing(16)
        self.ton_spin = QDoubleSpinBox()
        self.ton_spin.setRange(0.5, 1.2)
        self.ton_spin.setSingleStep(0.02)
        self.ton_spin.setDecimals(2)
        self.ton_spin.setValue(float(getattr(self.ayar, 'ton_carpani', 0.81)))
        self.ton_spin.setToolTip(
            "Ton carpani (PM22 olcumu 0.81). Kucuk = daha acik baskı.")
        h2c.addWidget(QLabel("Ton çarpanı:"))
        h2c.addWidget(self.ton_spin)
        h2c.addStretch(1)
        v2b = QVBoxLayout(g2b)
        v2b.addLayout(h2b)
        v2b.addLayout(h2c)
        v.addWidget(g2b)

        # 3) ICC profili
        g3 = QGroupBox("3) Renk profili (ICC)")
        v3 = QVBoxLayout(g3)
        h3 = QHBoxLayout()
        self.icc_edit = QLineEdit(self.ayar.icc_yol)
        self.icc_edit.setReadOnly(True)
        h3.addWidget(self.icc_edit, 1)
        b_icc = QPushButton("Import…")
        b_icc.clicked.connect(self._icc_sec)
        h3.addWidget(b_icc)
        # 24/11 MSY: "renk profilini kullan / kullanma" isaretlemesi
        h3b = QHBoxLayout()
        self.icc_aktif = QCheckBox("Renk profilini KULLAN")
        self.icc_aktif.setChecked(bool(getattr(self.ayar, 'icc_aktif', True)))
        self.icc_aktif.setToolTip(
            "Isaretli: RGB->CMYK donusumu ICC profiliyle yapilir\n"
            "Isaretsiz: profil yok sayilir (hizli, renkler farkli cikabilir)")
        h3b.addWidget(self.icc_aktif)
        self.icc_bpc_chk = QCheckBox("Siyah nokta telafisi (BPC)")
        self.icc_bpc_chk.setChecked(bool(getattr(self.ayar, 'icc_bpc', True)))
        h3b.addWidget(self.icc_bpc_chk)
        h3b.addStretch(1)
        # ICC profili CMYK TIF'lerde de uygulanacak mi?
        self.icc_cmyk_chk = QCheckBox("CMYK dosyalarda da uygula")
        self.icc_cmyk_chk.setChecked(bool(getattr(self.ayar, 'icc_cmyk_donusum', False)))
        h3b.addWidget(self.icc_cmyk_chk)
        v3.addLayout(h3)
        v3.addLayout(h3b)
        v.addWidget(g3)

        # 4) Spot ismi + pass
        g4 = QGroupBox("4) Spot ve pass")
        f4 = QFormLayout(g4)
        self.spot_edit = QLineEdit(self.ayar.spot_adi)
        f4.addRow("Spot adı (beyaz katman)", self.spot_edit)
        self.pass_spin = QSpinBox()
        self.pass_spin.setRange(1, 16)
        self.pass_spin.setValue(int(self.ayar.pass_sayisi))
        f4.addRow("Pass sayısı", self.pass_spin)
        self.hucre_spin = QSpinBox()
        self.hucre_spin.setRange(2, 32)
        self.hucre_spin.setValue(int(self.ayar.halftone_hucre))
        f4.addRow("Halftone hücresi (px)", self.hucre_spin)
        from PyQt6.QtWidgets import QComboBox as _QCB
        self.htur_combo = _QCB()
        self.htur_combo.addItems(['sofm', 'am'])
        self.htur_combo.setCurrentText(getattr(self.ayar, 'halftone_tur', 'sofm') or 'sofm')
        f4.addRow("Halftone türü", self.htur_combo)
        v.addWidget(g4)

        # 5) Çıkış klasörü
        g5 = QGroupBox("5) Çıkış klasörü")
        h5 = QHBoxLayout(g5)
        self.cikis_edit = QLineEdit(self.ayar.cikis_klasoru)
        self.cikis_edit.setReadOnly(True)
        h5.addWidget(self.cikis_edit, 1)
        b_cikis = QPushButton("Gözat…")
        b_cikis.clicked.connect(self._cikis_sec)
        h5.addWidget(b_cikis)
        v.addWidget(g5)

        # 6) Kaydet / İptal
        bb = QDialogButtonBox()
        b_kaydet = bb.addButton("Kaydet", QDialogButtonBox.ButtonRole.AcceptRole)
        b_kaydet.setStyleSheet("background:#2563eb;color:white;padding:6px 18px;border-radius:5px;")
        b_iptal = bb.addButton("İptal", QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self._kaydet)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ------------------------------------------------------------------
    def _makine_bilgi(self, ad):
        m = MAKINELER.get(ad)
        if not m:
            return
        parcalar = [m.get('aciklama', ad),
                    f"{m['pass_sayisi']} pass",
                    f"bant {m['prt_bant_px']}px"]
        dll = m.get('surucu_dll') or ''
        if dll:
            parcalar.append(f"sürücü: {dll}")
        coz = m.get('cozunurlukler') or ''
        if coz:
            ilk = ', '.join(coz.split(',')[:3])
            parcalar.append(f"çözünürlük: {ilk}…")
        self.makine_lbl.setText(' — '.join(parcalar))

    def _makine_uygula(self):
        ad = self.makine_combo.currentText()
        if uygula(self.ayar, ad):
            # UI alanlarini da guncelle
            self.kanal_liste.clear()
            self.kanal_liste.addItems(self.ayar.kanal_sirasi)
            for k, sb in self.yuzde.items():
                sb.setValue(float(self.ayar.renk_yuzde.get(k, 100)))
            self.spot_edit.setText(self.ayar.spot_adi)
            self.pass_spin.setValue(int(self.ayar.pass_sayisi))
            self.hucre_spin.setValue(int(self.ayar.halftone_hucre))

    def _kanal_degistir(self):
        i = self.kanal_liste.currentRow()
        if i < 0:
            return
        self.kanal_liste.item(i).setText(self.kanal_combo.currentText())

    def _kanal_tasi(self, yon):
        i = self.kanal_liste.currentRow()
        j = i + yon
        if i < 0 or j < 0 or j >= self.kanal_liste.count():
            return
        item = self.kanal_liste.takeItem(i)
        self.kanal_liste.insertItem(j, item)
        self.kanal_liste.setCurrentRow(j)

    def _icc_sec(self):
        yol, _ = QFileDialog.getOpenFileName(
            self, "ICC profili seç", "", "ICC (*.icc *.icm)")
        if not yol:
            return
        b = profil_bilgi(yol)
        if not b.get('ok'):
            QMessageBox.warning(self, "Geçersiz profil", b.get('hata', 'okunamadı'))
            return
        if b.get('renk_uzayi') != 'CMYK':
            QMessageBox.warning(
                self, "Uyumsuz profil",
                f"Bu profil {b.get('renk_uzayi')} — CMYK yazıcı profili gerekli.")
            return
        # Profili kurulum klasorundeki profiles/ altina kopyala:
        # 23/11 MSY: "profil secince uygulama kapaniyor" — kopyalama/dialog
        # zinciri korumasizdi. Artik her adim korumali; hata olsa da pencere
        # KAPANMAZ, kullaniciya sebep gosterilir.
        try:
            import shutil
            from core.settings import profil_klasoru
            klasor = profil_klasoru()
            try:
                os.makedirs(klasor, exist_ok=True)
            except Exception:
                pass
            hedef = os.path.join(klasor, os.path.basename(yol))
            try:
                if os.path.abspath(yol) != os.path.abspath(hedef):
                    shutil.copy2(yol, hedef)
                self.icc_edit.setText(os.path.basename(yol))
            except Exception as e:
                self.icc_edit.setText(os.path.abspath(yol))
                QMessageBox.warning(
                    self, "Profil kopyalanamadi",
                    "Profil klasore kopyalanamadi (" + str(e) + ").\n"
                    "Mutlak yol kullanilacak.")
                return
            try:
                QMessageBox.information(
                    self, "Profil kaydedildi",
                    "Profil program klasorune kopyalandi:\n" + hedef +
                    "\n\nOrijinal dosyayi silebilirsin - rip yine calisir.")
            except Exception:
                pass
        except Exception as e:
            try:
                self.icc_edit.setText(os.path.abspath(yol))
                QMessageBox.warning(self, "Profil", "Beklenmeyen hata: " + str(e))
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 23/11 MSY: PROFIL OLUSTURMA (PM22 "Profile Manager" benzeri)
    # Kullanici mevcut ayarlari yeni bir profil olarak kaydedebilir;
    # ozel profiller kullanici klasorunde JSON olarak saklanir.
    # ------------------------------------------------------------------
    def _profil_olustur(self):
        try:
            from PyQt6.QtWidgets import QInputDialog
            ad, ok = QInputDialog.getText(
                self, "Yeni makine profili", "Profil adi:")
            if not ok or not ad.strip():
                return
            ad = ad.strip()
            from core.machines import profil_kaydet
            veri = {
                'aciklama': 'Kullanici profili',
                'kanal_sirasi': list(self.ayar.kanal_sirasi),
                'mirror': True,
                'pass_sayisi': int(self.ayar.pass_sayisi),
                'prt_bant_px': int(self.ayar.prt_bant_px),
                'prt_genislik': int(self.ayar.prt_genislik),
                'prt_yukseklik': int(self.ayar.prt_yukseklik),
                'halftone_hucre': int(self.ayar.halftone_hucre),
                'halftone_seviye': int(self.ayar.halftone_seviye),
                'spot_adi': self.ayar.spot_adi,
                'renk_yuzde': dict(self.ayar.renk_yuzde),
            }
            if profil_kaydet(ad, veri):
                if ad not in [self.makine_combo.itemText(i)
                              for i in range(self.makine_combo.count())]:
                    self.makine_combo.addItem(ad)
                self.makine_combo.setCurrentText(ad)
                QMessageBox.information(
                    self, "Profil kaydedildi",
                    "Profil olusturuldu:\n" + ad)
        except Exception as e:
            try:
                QMessageBox.warning(self, "Profil", "Kaydedilemedi: " + str(e))
            except Exception:
                pass

    def _profil_sil(self):
        try:
            ad = self.makine_combo.currentText()
            from core.machines import profil_sil, ozel_profil_mi
            if not ozel_profil_mi(ad):
                QMessageBox.warning(
                    self, "Silinemez",
                    "Fabrika profilleri silinemez. Sadece kendi olusturdugunuz "
                    "profiller silinebilir.")
                return
            from PyQt6.QtWidgets import QMessageBox as _MB
            if _MB.question(self, "Sil", "'" + ad + "' silinsin mi?") != _MB.StandardButton.Yes:
                return
            if profil_sil(ad):
                i = self.makine_combo.currentIndex()
                self.makine_combo.removeItem(i)
                QMessageBox.information(self, "Silindi", "Profil silindi.")
        except Exception as e:
            try:
                QMessageBox.warning(self, "Profil", "Silinemedi: " + str(e))
            except Exception:
                pass

    def _cikis_sec(self):
        d = QFileDialog.getExistingDirectory(self, "Çıkış klasörü seç")
        if d:
            self.cikis_edit.setText(d)

    def _kaydet(self):
        self.ayar.makine = self.makine_combo.currentText()
        kanallar = [self.kanal_liste.item(i).text()
                    for i in range(self.kanal_liste.count())]
        if not kanallar:
            QMessageBox.warning(self, "Hata", "Kanal listesi boş olamaz.")
            return
        self.ayar.kanal_sirasi = kanallar
        self.ayar.renk_yuzde = {k: sb.value() for k, sb in self.yuzde.items()}
        self.ayar.murekkep_limiti = self.doygun_slider.value() / 100.0
        self.ayar.icc_yol = self.icc_edit.text().strip()
        # 24/11 MSY: profil kullan/kullanma isaretlemesi
        try:
            self.ayar.icc_aktif = bool(self.icc_aktif.isChecked())
            self.ayar.toplam_murekkep_limiti = float(self.til_spin.value())
            self.ayar.ucr_orani = float(self.ucr_spin.value())
            self.ayar.baski_gamma = float(self.gamma_spin.value())
            self.ayar.ton_carpani = float(self.ton_spin.value())
            self.ayar.icc_bpc = bool(self.icc_bpc_chk.isChecked())
            self.ayar.icc_cmyk_donusum = bool(self.icc_cmyk_chk.isChecked())
        except Exception:
            pass
        self.ayar.spot_adi = self.spot_edit.text().strip() or 'Spot_1'
        self.ayar.pass_sayisi = int(self.pass_spin.value())
        self.ayar.halftone_hucre = int(self.hucre_spin.value())
        self.ayar.halftone_tur = self.htur_combo.currentText()
        self.ayar.cikis_klasoru = self.cikis_edit.text().strip()

        hatalar = self.ayar.dogrula()
        if hatalar:
            QMessageBox.warning(self, "Ayarlar hatalı",
                                "\n".join(f"• {h}" for h in hatalar))
            return
        self.accept()
