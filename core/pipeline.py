"""RIP hattı — TIF'ten .PRT üretir.

Akış (MSY spesifikasyonu):
  TIF oku (RGBA)
    → ICC ile RGB→CMYK
    → renk yüzdelerini uygula
    → spot katmanı (alpha - N piksel choke)
    → halftone (her kanal kendi açısıyla)
    → kanal sırasına göre diz
    → pass interleave
    → .PRT yaz
"""
from __future__ import annotations

import io
import os

import numpy as np

from . import icc as icc_mod
from . import prt as prt_mod
from . import spot as spot_mod
from .halftone import halftone_kanal, halftone_sofm
try:
    from . import dither_native as _dn
except Exception:
    _dn = None
from .settings import Ayarlar
from .tif import piksel_oku


class RipHatasi(Exception):
    pass


def _kanal_adi_to_index(ad: str, cmyk: np.ndarray):
    """Kanal adını CMYK dizisinden ilgili kanala eşle."""
    ad = ad.strip().upper()
    idx = {'C': 0, 'M': 1, 'Y': 2, 'K': 3}
    if ad in idx:
        return cmyk[:, :, idx[ad]]
    return None  # spot/white ayrı ele alınır


def rip_isle(tif_yolu: str, daraltma: int, ayar: Ayarlar, log=None) -> str:
    """Bir TIF'i rip'le, oluşan .PRT yolunu döndür."""
    if log is None:
        log = lambda *a, **k: None  # noqa: E731

    if not os.path.exists(tif_yolu):
        raise RipHatasi(f"Dosya yok: {tif_yolu}")

    # 25/11 MSY: PDF ve PNG (JPG/BMP/WEBP) girdi destegi.
    # PDF: PyMuPDF (fitz) varsa ilk sayfa 300 dpi rasterize edilir.
    # PNG/JPG: Pillow ile RGBA'ya cevrilir, gecici TIF olarak normal akisa girer.
    # Her iki durumda da SPOT/beyaz katmani ayni sekilde uretilir (alpha kanali).
    _uzanti = os.path.splitext(tif_yolu)[1].lower()
    _gecici = None
    if _uzanti in ('.png', '.jpg', '.jpeg', '.bmp', '.webp'):
        try:
            from PIL import Image as _PIL
            import tempfile as _tmp
            _im = _PIL.open(tif_yolu)
            _im = _im.convert('RGBA')
            _fd, _gecici = _tmp.mkstemp(suffix='.tif')
            os.close(_fd)
            # PNG/JPG -> TIFF (RGBA), dpi=300 varsayilan
            _im.save(_gecici, format='TIFF', dpi=(300, 300))
            log(f"  {_uzanti.upper()[1:]} -> TIF'e cevrildi (RGBA, 300 dpi)")
            tif_yolu = _gecici
        except Exception as _e:
            raise RipHatasi(f"Gorsel acilamadi ({_uzanti}): {_e}")
    elif _uzanti == '.pdf':
        try:
            try:
                import pymupdf as fitz   # yeni API
            except Exception:
                import fitz              # eski API
        except Exception:
            raise RipHatasi(
                "PDF icin PyMuPDF gerekli. Kurulum: pip install pymupdf")
        try:
            from PIL import Image as _PIL
            import tempfile as _tmp
            _doc = fitz.open(tif_yolu)
            if _doc.page_count < 1:
                raise RipHatasi("PDF bos")
            _sayfa = _doc.load_page(0)
            # 300 dpi render (~ 72 pt/inch -> zoom = 300/72)
            _m = fitz.Matrix(300.0 / 72.0, 300.0 / 72.0)
            _pix = _sayfa.get_pixmap(matrix=_m, alpha=True)
            _fd, _gecici = _tmp.mkstemp(suffix='.tif')
            os.close(_fd)
            _img = _PIL.frombytes('RGBA', (_pix.width, _pix.height), _pix.samples)
            _img.save(_gecici, format='TIFF', dpi=(300, 300))
            log(f"  PDF sayfa 1/{_doc.page_count} -> TIF ({_pix.width}x{_pix.height}, 300 dpi)")
            _doc.close()
            tif_yolu = _gecici
        except RipHatasi:
            raise
        except Exception as _e:
            raise RipHatasi(f"PDF acilamadi: {_e}")

    log(f"okunuyor: {os.path.basename(tif_yolu)}")

    # 20/11 v7 (PM19 dogrulama): 5/6 kanalli CMYK TIF'lerde Pillow C,M,Y'yi
    # RGB sanip bozuk 'RGB->CMYK' donusumu yapiyordu (K=%81 tasmasi ->
    # renkler gidiyordu). CMYK TIF'ler artik HAM kanallardan dogrudan okunur:
    #   [C,M,Y,K,alpha(,spot)] — ICC donusumu ATLANIR.
    _ham = None
    try:
        import tifffile as _tf
        _a = _tf.imread(tif_yolu)
        # 17/11 duzeltme: sadece CMYK/SEPARATED TIF'ler ham okunur;
        # RGBA (fotometrik=RGB) TIF'lerde Pillow yolu (RGB->CMYK) kullanilir.
        _foto = None
        try:
            with _tf.TiffFile(tif_yolu) as _t:
                _foto = int(_t.pages[0].photometric)
        except Exception:
            _foto = None
        if _a.ndim == 3 and _a.shape[2] >= 4 and _a.dtype == np.uint8 and _foto == 5:  # 5 = SEPARATED (CMYK)
            _ham = _a
            log(f"  CMYK TIF: ham {_a.shape[2]} kanal dogrudan okundu (ICC donusumu atlandi)")
    except Exception:
        _ham = None

    if _ham is not None:
        h, w = _ham.shape[:2]
        log(f"  boyut: {w}x{h} px (ham CMYK)")
        rgba = None
    else:
        rgba, (dpi_x, _dpi_y) = piksel_oku(tif_yolu)
        h, w = rgba.shape[:2]
        log(f"  boyut: {w}x{h} px @ {dpi_x:.0f} dpi")

    # 16/11/2026 MSY (PM19 KARSILASTIRMASI):
    # PM19 TIF'i ~90 dpi'ye olcekler (TIF 300dpi iken genislik /3.33)
    # Orn: 6335 px @300dpi -> 1904 px. Hedef: hedef_dpi parametresi.
    # 16/11 v2 (PM19 dogrulandi): olcekleme SADECE YATAY.
    # PM19 dikeyde TIF yuksekligini korur (satir = TIF_yukseklik * pass).
    # Orn: TIF 308 satir -> PRT 1848 satir (308*6). Genislik 6335 -> 1904.
    # 16/11 v3 (PM19 birebir): yatay hedef = YAZICI BANT genisligi (px)
    # PM19 ornegi: TIF 6335px @300dpi -> PRT 1904px (bant genisligi, ~90.16dpi)
    # Dikey ASLA olceklenmez (satir = TIF_yukseklik * pass).
    # 17/11 PM19: bant genisligi = fiziksel genislik x ~90.16dpi, 8'in kati
    # (olcum: 53.5cm->1904px, 58cm->2056px); kullanici prt_bant_px ile asabilir
    _dpi_gelen = 300.0
    try:
        import tifffile as _tfd
        with _tfd.TiffFile(tif_yolu) as _t:
            _rx = _t.pages[0].tags.get('XResolution')
            if _rx is not None and _rx.value[1]:
                _dpi_gelen = float(_rx.value[0]) / float(_rx.value[1])
    except Exception:
        pass
    # 20/11 v11 (MSY: "nokta nokta, cozunurluk dusuk" — PM22'de 720x1800):
    # YATAY HEDEF = 720 dpi (basliktaki [1] ile ayni). Onceden sabit ~90 dpi
    # kullaniliyordu -> 6335px TIF 1904px'e iniyordu (yatay 3.3x bilgi kaybi,
    # tam olarak "nokta nokta" gorunumun sebebi).
    #   58 cm @720dpi -> 16441 px
    #   Bant genisligi = kullanicinin sectigi dpi (ayar.prt_genislik, vars. 720)
    # 20/11 v15 — OLCUM (MSY PM19 ciktisi: 6335 px TIF -> 1904 px PRT):
    #   YATAY olcek = 0.301  (= 90.16 dpi cikis, baslikta 720 yazsa da)
    #   DIKEY olcek = 6.0    (= 1800 dpi, 308 -> 1848 satir)
    # 720 dpi'ye zorlamak dosyayi 8x sisiriyordu (2.5 GB) ve makine zaten
    # 90 dpi bandini basiyor. Bant formulu PM19 ile birebir:
    #   bant_px = round(genislik_cm * 90.16 / 8) * 8
    _bant_px = int(ayar.prt_bant_px or 0)
    if _bant_px <= 0:
        _cm = w / max(_dpi_gelen, 1.0) * 2.54
        _istenen = _cm / 2.54 * 90.16
        _bant_px = max(8, 8 * int(round(_istenen / 8)))
        log(f"  bant: {w}px @ {_dpi_gelen:.0f}dpi -> {_bant_px}px "
            f"({round(_bant_px / max(w / _dpi_gelen, 1e-6))} dpi yatay, "
            f"{float(ayar.prt_yukseklik or 1800):.0f} dpi dikey)")
    if _bant_px > 0 and w != _bant_px:
        from PIL import Image as _PILImage
        # 21/11 v24 — PM22 ÖLÇÜMÜ: yatay küçültmede NEAREST kullanıyor.
        # Kanıt: TIF dolu piksellerin PRT'de karşılığı
        #   LANCZOS %85 | BICUBIC %92 | BILINEAR %90 | NEAREST %99
        # NEAREST kenarları yumuşatmıyor -> fotoğraf netliği koruyor.
        _rs = _PILImage.NEAREST
        if _ham is not None:
            _ham = np.stack([
                np.array(_PILImage.fromarray(_ham[:, :, i])
                         .resize((_bant_px, h), _rs))
                for i in range(_ham.shape[2])], axis=2)
        else:
            _img = _PILImage.fromarray(rgba)
            _img = _img.resize((_bant_px, h), _rs)   # dikey KORUNUR
            rgba = np.array(_img, dtype=np.uint8)
        log(f"  olcek: {w}x{h} -> {_bant_px}x{h} (bant genisligi)")
        w = _bant_px

    # 1) RGB → CMYK
    # 16/11 v2 (PM19 dogrulandi): 6 kanalli Photoshop TIF'lerde
    # [C,M,Y,K,alpha,spot] sirasi var. Pillow RGBA convert, alpha'yi
    # SON kanaldan (SPOT) aliyordu -> YANLIS. Dogrusu:
    #   alpha = TIF kanal 4 (gorunurluk)
    #   spot  = TIF kanal 5 (Spot_1 kATMANI — spot ici dolu)
    # PM19 spot'u TIF kanal 5'ten degil ALPHA'dan uretiyor (karsilastirma:
    # PM19 spot %24.08 = TIF alpha dolu %26.35 - daraltma)
    _tif_alpha = None
    _tif_spot = None
    if _ham is not None:
        if _ham.shape[2] >= 5:
            _tif_alpha = _ham[:, :, 4]       # gorunurluk maskesi (design alani)
            log("  alpha: ham kanal 4 (beyaz alani)")
        if _ham.shape[2] >= 6:
            _tif_spot = _ham[:, :, 5]
    else:
        try:
            import tifffile as _tf
            with _tf.TiffFile(tif_yolu) as _t:
                _pg = _t.pages[0]
                _nc = _pg.shape[-1] if len(_pg.shape) == 3 else 0
            if _nc >= 6:
                _arr = _tf.imread(tif_yolu)
                _tif_alpha = _arr[..., 4]
                _tif_spot = _arr[..., 5]
                log(f"  6+ kanalli TIF: alpha=k4, spot=k5 ayri okundu")
        except Exception:
            pass

    if _ham is not None:
        cmyk = _ham[:, :, :4].copy()
        if _ham.shape[2] >= 5:
            _alh = _ham[:, :, 4] > 127
            if not _alh.all():
                cmyk[~_alh] = 0
        # 20/11 MSY: renk profili yukleyen kullanici icin CMYK kaynagi da
        # profil uzerinden donusturulur (kaynak = TIF'in gomulu profili veya
        # varsayilan CMYK; hedef = kullanicinin yukledigi yazici profili).
        _profil_donusum = False
        if (ayar.icc_yol and bool(getattr(ayar, 'icc_aktif', True))
                and getattr(ayar, 'icc_cmyk_donusum', True)):
            try:
                from core.settings import ayarlar_profil_yolu
                _dst_yol = ayarlar_profil_yolu(ayar.icc_yol)
                if _dst_yol and os.path.exists(_dst_yol):
                    from PIL import Image as _PILC, ImageCms as _IC
                    _src = None
                    # 1) TIF'in gomulu profili (etiket 34675)
                    try:
                        import tifffile as _tf2
                        _iccp_bytes = None
                        with _tf2.TiffFile(tif_yolu) as _t2:
                            _tag = _t2.pages[0].tags.get(34675)
                            if _tag is not None:
                                try:
                                    _iccp_bytes = _tag.value   # dosya acikken al
                                except Exception:
                                    _iccp_bytes = None
                        if _iccp_bytes:
                            _src = _IC.ImageCmsProfile(io.BytesIO(_iccp_bytes))
                    except Exception:
                        _src = None
                    # 2) yoksa eski yol (PIL info)
                    if _src is None:
                        try:
                            with _PILC.open(tif_yolu) as _im:
                                _iccp = _im.info.get('icc_profile')
                            if _iccp:
                                _src = _IC.ImageCmsProfile(io.BytesIO(_iccp))
                        except Exception:
                            _src = None
                    # 3) hala yoksa: hedef profilin kendisi (CMYK->CMYK, sadece
                    # lineerizasyon/duzeltme uygular), en son sRGB
                    if _src is None:
                        try:
                            _kaynak_uzayi = _IC.getOpenProfile(_dst_yol).profile.xcolor_space
                            _src = _IC.getOpenProfile(_dst_yol) if _kaynak_uzayi == 'CMYK' \
                                else _IC.createProfile('sRGB')
                        except Exception:
                            _src = _IC.createProfile('sRGB')
                    _dst = _IC.getOpenProfile(_dst_yol)
                    _img = _PILC.fromarray(cmyk, mode='CMYK')
                    _flags = _IC.Flags.BLACKPOINTCOMPENSATION if ayar.icc_bpc else _IC.Flags.NONE
                    _out = _IC.profileToProfile(
                        _img, _src, _dst,
                        renderingIntent=_IC.Intent.PERCEPTUAL,
                        outputMode='CMYK',
                        flags=_flags)
                    cmyk = np.array(_out, dtype=np.uint8).copy()
                    _profil_donusum = True
            except Exception as _ie:
                log(f"  ICC (CMYK) donusum atlandi: {str(_ie)[:60]}")
        log("  CMYK: TIF kanallarindan okundu"
            + (" + renk profili uygulandi" if _profil_donusum else ""))
    else:
        rgb = rgba[:, :, :3]
        # 24/11 MSY: "renk profilini kullan / kullanma" anahtari.
        # Isaretsizse ICC yolu dolu olsa da donusum YAPILMAZ.
        _icc_kullan = bool(getattr(ayar, 'icc_aktif', True)) and bool(ayar.icc_yol)
        cmyk = icc_mod.rgb_to_cmyk(
            rgb, (ayar.icc_yol or None) if _icc_kullan else None,
            intent=ayar.icc_intent, bpc=bool(ayar.icc_bpc))
        # 17/11: seffaf bolgelerde murekkep YOK (alpha ile maskele) —
        # onceden seffaf arka plan K=1 uretip her yeri murekkeple dolduruyordu
        _al = rgba[:, :, 3] > 127
        if not _al.all():
            cmyk = cmyk.copy()
            cmyk[~_al] = 0
        _prf = (os.path.basename(ayar.icc_yol)
                if (_icc_kullan and ayar.icc_yol) else 'basit (profil KAPALI)')
        log(f"  CMYK dönüşümü tamam (profil: {_prf}"
            f"{' + alpha maske' if not _al.all() else ''})")

    # 17/11 PM19: siyah = zengin siyah (C+M+Y). K kanali yazilmadiginda
    # K murekkebi C/M/Y'ye dagitilir (undercolor), yoksa siyah cizgiler
    # sadece beyaz katta kalir.
    # 20/11 SIRA DUZELTMESI (MSY: "renkler yine soluk"): K dagitimi ve renk
    # yuzdeleri ONCEDEN burada (spot'tan once) yapiliyordu; sonuc: beyaz katman
    # tonlanmis C/M/Y'den uretiliyor ve renk kanallari kayboluyordu.
    # Artik once spot HAM kanallardan uretilir, sonra K dagitimi + yuzdeler
    # uygulanir -> asagida "3b" bolumu.

    # 3) Spot katmanı
    # 16/11 v2: PM19 davranisi — 6 kanalli TIF'de ALPHA kanalindan spot uretilir.
    # Alpha = gorunur bolge; PM19 bu bolgeyi (daraltilmis) beyaz olarak basar.
    if _tif_alpha is not None:
        _am = (_tif_alpha >= 128)
        if daraltma > 0:
            _am = spot_mod.erode(_am, int(daraltma))
        # olcekleme yatayda yapildi; spot'u da ayni genislige getir
        if _am.shape[1] != w:
            # 16/11: numpy ile yatay yeniden ornekleme (PIL resize hatasi gecerdi)
            _xs = np.linspace(0, _am.shape[1] - 1, w).astype(int)
            _am = _am[:, _xs]
        spot = (_am.astype(np.uint16) * 65535)
        oran = spot_mod.kapsama_orani(_am)
        log(f"  spot: {ayar.spot_adi} (alpha tabanli, daraltma {daraltma}px, kapsama %{oran*100:.1f})")
    elif _ham is not None:
        # CMYK TIF ama alpha yok -> beyaz = murekkepli alan birlesimi
        _m = ((_ham[:, :, :4] > 0).any(axis=2))
        if daraltma > 0:
            _m = spot_mod.erode(_m, int(daraltma))
        spot = (_m.astype(np.uint16) * 65535)
        oran = spot_mod.kapsama_orani(_m)
        log(f"  spot: {ayar.spot_adi} (murekkep maskesi, daraltma {daraltma}px, kapsama %{oran*100:.1f})")
    else:
        spot = spot_mod.spot_kanali(rgba, daraltma=int(daraltma))
        oran = spot_mod.kapsama_orani(spot > 0)
        log(f"  spot: {ayar.spot_adi} (daraltma {daraltma} px, kapsama %{oran*100:.1f})")

    # 4) Ham (devamli) kanallar — halftone DIKEY OLCEKLEME SONRASI uygulanir.
    # 19/11 v5 (PM19 dtf_test.prt analiz): PM19 once icerigi 1800 dpi'ye
    # duzgun olcekluyor, SONRA ~5px hucreli ekran uyguluyor (satir korelasyonu:
    # corr(j,j+5)=0.87, corr(j,j+1)=0.05). Bizde halftone 300dpi'de yapilip
    # sonra LANCZOS ile 6x uzatiliyordu -> noktalar simsiyah cizgiye donusuyor.
    # 3b) K dagitimi + renk yuzdeleri (spot artik HAM kanallardan uretildi)
    _k_yazili = any(str(_ad).strip().upper() == 'K' for _ad in ayar.kanal_sirasi)
    if not _k_yazili and cmyk.shape[2] >= 4:
        # 20/11 v16 (MSY: "siyah beyaz yazdi"): K -> max() ile C/M/Y'ye
        # eziliyordu; siyah alanlar C=M=Y=K olunca notr gri/siyaha donuyordu.
        # Dogru UCR/GCR: renk kanallarindan K kadar cikar, K'yi ayri bas.
        _K = cmyk[:, :, 3].astype(np.float32)
        cmyk = cmyk.copy()
        # 24/11 MSY: UCR orani ayarlanabilir (0.6 -> 1.0). Yuksek oran =
        # renklerden daha cok siyah cikarilir (daha temiz renk, daha az camur).
        _ucr = float(getattr(ayar, 'ucr_orani', 0.6) or 0.6)
        for _i in range(3):
            cmyk[:, :, _i] = np.clip(
                cmyk[:, :, _i].astype(np.float32) - _K * _ucr, 0, 255).astype(np.uint8)
        log("  siyah: K -> C+M+Y'den UCR ile cikarildi (renk korunur)")
    # 24/11 MSY (KRITIK — "renkler cok koyu ve karanlik"):
    # TOPLAM MÜREKKEP LİMİTİ (Total Ink Limit). DTF'de 4 kanal ust uste
    # basildiginda toplam murekkep %300-400'e cikabiliyor -> baski koyu ve
    # camur gibi. PM22/PM19 kendi profilinde TIL uyguluyor; biz hic
    # uygulamiyorduk. Varsayilan %250 (DTF icin yaygin), kullanici
    # `toplam_murekkep_limiti` ile degistirebilir.
    # 24/11: `or 250.0` yuzunden 0 (kapali) degeri 250'ye donuyordu.
    # Artik 0 = KAPALI, gecersiz deger gelirse varsayilan 250.
    try:
        _til = float(getattr(ayar, 'toplam_murekkep_limiti', 250.0))
    except (TypeError, ValueError):
        _til = 250.0
    if _til < 0:
        _til = 250.0
    if _til > 0:
        _cm = cmyk.astype(np.float32)
        _top = _cm[:, :, :4].sum(axis=2)
        _fazla = _top > _til
        if _fazla.any():
            _olcek = np.ones_like(_top)
            _olcek[_fazla] = _til / np.maximum(_top[_fazla], 1e-6)
            for _i in range(4):
                _cm[:, :, _i] = _cm[:, :, _i] * _olcek
            cmyk = np.clip(_cm, 0, 255).astype(np.uint8)
            log(f"  toplam murekkep limiti: %{_til:.0f} uygulandi "
                f"({int(_fazla.sum()):,} piksel kisildi)")
    # 24/11 MSY (2. tur — "yine cok koyu"): TIL tek basina yetmedi.
    # BASKI GAMMASI: algilanan parlaklik = (murekkep)^(1/gamma). Ton degerini
    # dogrudan yukseltmek baskiyi acar. PM22 renk profili de boyle bir
    # duzeltme uygular. Varsayilan 1.35; kullanici ayarlardan degistirebilir.
    _gam = float(getattr(ayar, 'baski_gamma', 1.0) or 1.0)
    if abs(_gam - 1.0) > 0.01:
        _g = cmyk.astype(np.float32) / 255.0
        cmyk = np.clip(255.0 * np.power(_g, 1.0 / _gam), 0, 255).astype(np.uint8)
        # 25/11 MSY: log YANILTICIYDI — gamma<1 KOYULASTIRIR, >1 acar.
        if _gam > 1.0:
            log(f"  baski gammasi: {_gam:.2f} uygulandi (koyuluk ACILDI)")
        elif _gam < 1.0:
            log(f"  baski gammasi: {_gam:.2f} uygulandi (DIKKAT: koyulastirir)")
        else:
            log(f"  baski gammasi: {_gam:.2f} uygulandi")
    yzd = ayar.renk_yuzde
    for i, ad in enumerate(('C', 'M', 'Y', 'K')):
        p = float(yzd.get(ad, 100)) / 100.0
        if p != 1.0:
            cmyk[:, :, i] = np.clip(cmyk[:, :, i].astype(np.float32) * p, 0, 255).astype(np.uint8)
    if any(float(yzd.get(k, 100)) != 100.0 for k in ('C', 'M', 'Y', 'K')):
        log("  renk yuzdeleri uygulandi: " + ", ".join(
            f"{k}=%{float(yzd.get(k, 100)):.0f}" for k in ('C', 'M', 'Y', 'K')))

    hucre = max(2, int(ayar.halftone_hucre))   # PRT pikselinde hucre (PM19: ~5)
    sev = max(2, int(ayar.halftone_seviye))
    kanallar = []
    for ad in ayar.kanal_sirasi:
        ad_norm = ad.strip()
        gri = _kanal_adi_to_index(ad_norm, cmyk)
        if gri is None:
            gri16 = (spot.astype(np.float32) / 65535.0)  # 0..1 normalize
        else:
            gri16 = (gri.astype(np.float32) / 255.0)  # 0..1 normalize
        kanallar.append({'ad': ad_norm, 'gri': gri16})
    # 18/11: K kanali ayri da tutulur (slot0 = K olcu ile kanitlandi)
    if not any(k['ad'].strip().upper() == 'K' for k in kanallar) and cmyk.shape[2] >= 4:
        kanallar.append({'ad': 'K', 'gri': cmyk[:, :, 3].astype(np.float32) / 255.0})
    # 17/11 PM19: goruntu YATAY AYNALI yazilir (DTF transfer icin)
    for _k in kanallar:
        _k['gri'] = _k['gri'][:, ::-1].copy()
        _k['gri'] = np.where(_k['gri'] < 1e-4, 0.0, _k['gri']).astype(np.float32)
    log(f"  ham kanal: {len(kanallar)} adet (yatay aynalandi)")

    # 18/11: ESKI 8-duzlem mirror yapisi KALDIRILDI — blok yazici
    # kanallari ISIMLE aliyor (C, M, Y, K, Spot). K artik kaybolmuyor.

    # 17/11 FINAL: blok bazli yazici — dikey tekrar + halftone + PRT yazimi
    # tek geciste, duzlem duzlem akisla (buyuk dosyalar icin bellek dostu).
    # Kanallar: kaynak cozunurlukte float 0..1, YATAY AYNALI (yukarida yapildi).
    # 20/11 v13 (MSY: "500 MB'a dusurelim"): dikey olcek dpi oranindan gelir
    # (1800/300 = 6), pass sayisindan degil. Dosya boyutu = kanal x W x H x 2.
    pass_s = max(1, int(round(float(ayar.prt_yukseklik or 1800) / max(_dpi_gelen, 1.0))))
    log(f"  dikey: {float(ayar.prt_yukseklik or 1800):.0f} dpi / {_dpi_gelen:.0f} dpi"
        f" = x{pass_s} (pass sayisi ayardan bagimsiz)")
    H_src, W_PRT = kanallar[0]['gri'].shape
    H_PRT = H_src * pass_s
    pad = (-H_PRT) % 8
    H_PAD = H_PRT + pad
    BLK = H_PAD // 8
    if pad:
        log(f"  pad: {H_PRT} -> {H_PAD} satir (8'in kati, alt {pad} bos satir)")
    kan = {k['ad'].strip().upper(): k['gri'] for k in kanallar}
    C = kan.get('C'); M = kan.get('M'); Y = kan.get('Y'); Kch = kan.get('K')
    W_ = kan.get('SPOT_1')
    if W_ is None:
        W_ = kan.get('WHITE')
    if W_ is None:
        W_ = kan.get('W')
    # 18/11 v4 SAF RENK ANALIZI (renk-kelime ayrimi ile) — KANITLI HARITA:
    #   slot0 = K  (siyah kare satir0'da dolu; CMY yok)
    #   slot1 = C  (mavi C+M -> satir1; yesil C+Y -> satir1; saf cyan satir1)
    #   slot2 = M  (kirmizi M+Y -> satir2; saf magenta satir2)
    #   slot3 = Y  (saf yellow satir3; kirmizi satir3)
    #   slot4 = W  (beyaz solid — tum digitler 2-3)
    # ESKI v1.0.20 HARITASI (1=C 2=M 3=Y 4=W) DOGRUYDU ama K eksikti
    #   ve nokta kelimeleri 65535 (tum banklar max) idi -> asiri doygun
    #   'karisik' renkler. PM19 kelime stili: C=~%55 alt-kolon, M/Y/K=0x5555.
    YW = None
    _hz = max(2, int(getattr(ayar, 'halftone_hucre', 5) or 5))
    _sev = max(2, int(ayar.halftone_seviye))
    _tur = str(getattr(ayar, 'halftone_tur', 'sofm') or 'sofm').lower()

    cikis = ayar.cikis_klasoru or os.path.dirname(tif_yolu)
    os.makedirs(cikis, exist_ok=True)
    ad = os.path.splitext(os.path.basename(tif_yolu))[0]
    hedef = os.path.join(cikis, f"{ad}.prt")
    sb = W_PRT * 2
    # 20/11: blok formulu PM19 olcumuyle ayni (satir_bayt*4-28)
    blok_alan = {3808: 15204, 4112: 16440}.get(sb, sb * 4 - 28)
    # 20/11 v12 (MSY: "400 MB dosya 4 GB oldu"): PM19 dosyada baslik[7] kadar
    # duzlem yaziyor (ornek: 5 kanal -> 5 duzlem, 291.9 MB = 48+5*W*H*2).
    # Biz 8 yaziyorduk -> dosya 1.6x + 8x buyume = 4 GB. Artik duzlem sayisi
    # = kanal sayisi (PM19 ile birebir).
    # 21/11 v18 — PM22 ÖLÇÜMÜ: gerçek PRT (spotsuz.prt) HER ZAMAN 8 düzlem
    # yazıyor (baslik[7]=8), dosya = 48 + 8*W*H*2. v1.0.33'te "5 düzlem"
    # yapmıştık — YANLIŞ. PM22 ile birebir olması için 8.
    _duzlem_sayisi = 8
    baslik = np.array([0x5555, int(ayar.prt_genislik), int(ayar.prt_yukseklik),
                       sb, H_PAD, blok_alan, 0, _duzlem_sayisi, 2, 0, 0, 0],
                      dtype='<u4')

    # 20/11 v7 (MSY: "cozunurluk cok dusuyor"): Ayri halftone katmani KALDIRILDI.
    # 16-bit kelime zaten ton kodluyor; ustune halftone uygulaninca ton x ton
    # carpiliyordu -> gercek ton 0.17-0.52 iken baski 0.11 cikiyordu (SOLUK +
    # NOKTALI/COZUNURSUZ gorunum).
    def _ht(rows_f, seed=0):
        return (rows_f.clip(0.0, 1.0) * 65535.0).astype(np.uint16)

    # ---- 21/11 PM dither maskeleri (dither.dll RCDATA 101-108) ----
    try:
        from . import dither as _dm
    except Exception:
        try:
            import core.dither as _dm
        except Exception:
            _dm = None

    def _mask_id(slot):
        return 101 + (int(slot) % 4)

    # 30/11 MSY — 512x512 12-BIT BLUE-NOISE MASKE (PM22 gercek dosyasi)
    # OLCUM: masks16 (512x512, 12-bit) vs masks (256x256, 8-bit)
    #   masks    corr_h=-0.349  HF/LF=   56.6
    #   masks16  corr_h=-0.554  HF/LF=  868.9   <- 15x daha iyi blue-noise
    # 512 periyot + 12-bit esik -> desen tekrari ve KUM gurultusu azalir.
    _M16_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'masks16')
    _M16_CACHE = {}

    def _m16_yukle(idx):
        """512x512 uint16 (0..4095) blue-noise maskesi yukle."""
        if idx in _M16_CACHE:
            return _M16_CACHE[idx]
        yol = os.path.join(_M16_DIR, f'STOCH0Mask_1x{idx}.bin')
        if not os.path.exists(yol):
            _M16_CACHE[idx] = None
            return None
        try:
            with open(yol, 'rb') as f:
                raw = f.read()
            hh = np.frombuffer(raw[:4], dtype=np.uint16)
            g = np.frombuffer(raw[4:], dtype=np.uint16)
            if len(g) != int(hh[0]) * int(hh[1]):
                _M16_CACHE[idx] = None
                return None
            m = g.reshape(int(hh[0]), int(hh[1]))
            _M16_CACHE[idx] = m
            return m
        except Exception:
            _M16_CACHE[idx] = None
            return None

    def _dither_maske16(h, w, slot, ofs_x=0, ofs_y=0):
        """512x512 blue-noise esik matrisi (0..1 float32)."""
        m = _m16_yukle(1 + (int(slot) % 13))
        if m is None:
            return None
        ys = (np.arange(h) + ofs_y) % m.shape[0]
        xs = (np.arange(w) + ofs_x) % m.shape[1]
        return (m[np.ix_(ys, xs)].astype(np.float32) / 4095.0)

    # 23/11: 256x256 maske onbellegi — blok basina disk okuma yok.
    _maske_onbellek = {}

    def _maske_cache(slot):
        _n = _mask_id(slot)
        if _n in _maske_onbellek:
            return _maske_onbellek[_n]
        _m = None
        if _dm is not None:
            try:
                _m = _dm.maske_yukle(_n)
            except Exception:
                _m = None
        _maske_onbellek[_n] = _m
        return _m

    def _dither_maske(h, w, slot, blok):
        n_ = _mask_id(slot)
        if _dm is None or not _dm.maske_var(n_):
            yy, xx = np.mgrid[0:h, 0:w]
            return ((yy * 137 + xx * 71) % 255).astype(np.uint8)
        return _dm.esik_matrisi(h, w, n_, ofs_x=(blok * 37) % 256,
                                ofs_y=(blok * 53) % 256)

    _POZ = np.array([4 ** d for d in range(8)], dtype=np.uint32)

    _POZ = np.array([4 ** d for d in range(8)], dtype=np.uint32)

    def _kelime_ton(ton, tip, x0=0, y0=0):
        """20/11 v5 — TON KODLAMA (olculdu): 16-bit kelimede her 2-bit grup bir
        DIKEY ALT-SATIR. Grup sayisi = ton x 8 (PM19 olcumu: M/Y/K dolu tonlarda
        0x5555 = 8/8, dusuk tonda tek-digit).
        Halftone YOK — kelimenin kendisi tani kodluyor.
        Digit secimi x'e gore kaydirilir (kosegen desen) -> dikey bant olusmaz.
        """
        t = np.clip(np.asarray(ton, dtype=np.float32), 0.0, 1.0)
        t = np.where(t < 1e-4, 0.0, t).astype(np.float32)   # tam sifir -> bos
        # 20/11 v7: gercek ton x 8 = dolu alt-satir sayisi (ayri halftone YOK)
        _lim = float(getattr(ayar, 'murekkep_limiti', 1.0) or 1.0)
        t8 = np.clip(t * _lim * 8.0, 0.0, 8.0)
        n = np.floor(t8).astype(np.int32)               # tam dolu alt-satir
        pay = (np.random.default_rng(abs(hash((int(x0), 7))) % (2**31))
               .random(t.shape) < (t8 - n))
        n = n + pay.astype(np.int32)                    # kesirli kisim olasiliksal
        n = np.clip(n, 0, 8)
        # digit secimi RASTGELE — x0 + y0 tohumu ile her satir FARKLI desen
        # 21/11 v38 (MSY: "dikey cizgiler var"): y0 eklenerek alt-satirlar
        # arasinda fark yaratilir, dikey cizgi kirilir.
        rng = np.random.default_rng(int(x0) * 7919 + int(y0) * 104729 + 13)
        w = np.zeros(t.shape, dtype=np.uint32)
        for d in range(8):
            r = rng.random(t.shape)
            mask = r < (n / 8.0)
            w += mask.astype(np.uint32) * _POZ[d]
        return w.astype('>u2')

    with open(hedef, 'wb') as f:
        f.write(baslik.tobytes())
        for p in range(_duzlem_sayisi):
            blok_alt = (8 - p) * BLK
            plane = np.zeros((H_PAD, W_PRT), dtype='>u2')
            Ls = blok_alt - 1 - np.arange(BLK)            # ters yon
            gecerli = np.where(Ls < H_PRT)[0]
            # 23/11 KRITIK FIX (Kimi denetimi, dogrulandi): maske fazi MUTLAK
            # cikti satirina baglanmali. Eski kod _dither_maske(...) icinde
            # blok*37/blok*53 ofseti kullaniyordu -> maske her blokta SIFIRDAN
            # basliyordu -> blok siniri periyodu = YATAY RENK DALGASI.
            _r_mutlak = Ls[gecerli].astype(np.int64)      # mutlak cikti satiri
            # 20/11: blok p, dosya ici [p*BLK,(p+1)*BLK) araligini ters yazar.
            src = np.clip(Ls[gecerli], 0, H_PRT - 1) // pass_s

            if len(gecerli):
                # 21/11 v18 — PM22 BİREBİR (gerçek PRT ölçümü, spotsuz.prt):
                #   satir0 == satir8 birebir (corr=0.999) -> 8 çıkış satırı AYNI
                #   satir0 ort 5.67 digit, satir1-3 ~5.4-6.0, satir4 = 8.0 (tam)
                #   Alt-satır 0..4 veri, 5/6/7 boş
                # v1.0.37'deki faz kaydırma PM22'de YOK -> kaldırıldı.
                # ==================================================
                # 01/12 MSY (KRITIK — "renkler cok soluk / kumlu"):
                # ESKI SIRALAMA HATALIYDI:
                #   (0,Kch),(1,C),(2,M),(3,Y)  -> C slot1'e, M slot2'ye kayiyor
                #   ama kanal_sirasi = [C,M,Y,Spot_1] -> C slot0'da olmali.
                # Sonuc: PRT'de C kanali slot0'a YAZILMIYOR (bos),
                #   M slot1'e (C yerine), Y slot2'ye (M yerine) gidiyor,
                #   slot3'e hicbir renk yazilmiyor -> RENKLER EZILIYOR.
                #
                # YENI: kanal_sirasi ile BIREBIR hizali.
                #   slot 0 = C, slot 1 = M, slot 2 = Y, slot 3 = K (varsa)
                # ==================================================
                _sl_dizi = ((0, C), (1, M), (2, Y), (3, Kch))
                for _sl, _kay in _sl_dizi:
                    if _kay is None:
                        continue
                    _g = np.asarray(_kay)[src]
                    # 21/11 v22 — GERİ DÖNÜŞ: v1.0.38 (MSY onaylı) tam lineer.
                    # v1.0.39'daki gamma 0.38 ve v1.0.21'deki eşleme denendi,
                    # ikisi de baskıyı bozdu -> v1.0.38 davranışı geri getirildi.
                    # 21/11 v30 — PM22 TON ÖLÇÜMÜ (kesin):
                    #   TIF 0.759 -> PM ton 0.75  (NEREDEYSE AYNI!)
                    #   TIF 0.84  -> PM 0.60-0.76
                    # => ton_out ≈ ton_in (LINEER, katsayı 1.0)
                    # Önceki denemelerdeki gamma/katsayı tamamen kaldırıldı.
                    # 21/11 v36 — ICC kapalı + hafif doygunluk eşlemesi.
                    # Ölçüm: PM22 ton 0.67/0.75/0.75, biz 0.59/0.68/0.70
                    # -> kalan farkı kapatmak için 1.07 çarpanı (tepe 1.0)
                    # 25/11: dunku 1.07 çarpanı (ayarlanabilir: ton_carpani)
                    # 01/12: 1.07 carpani da tonu bozuyordu -> 1.0 (notr)
                    _tc46 = float(getattr(ayar, 'ton_carpani', 1.0) or 1.0)
                    _g3 = np.clip(np.clip(_g, 0.0, 1.0) * _tc46, 0.0, 1.0)
                    _t = _g3 * 8.0
                    _m8 = _dither_maske(_t.shape[0], _t.shape[1], _sl, p).astype(np.float32)
                    _mf = _m8 / 254.0                    # 0..1 eşik
                    # 30/11: 512x512 12-bit blue-noise maske varsa onu kullan
                    _mf16 = _dither_maske16(_t.shape[0], _t.shape[1], _sl, p, p)
                    if _mf16 is not None:
                        _mf = _mf16
                    # 25/11: dolu alt-satir sayisi (ton x 8 + dither) — 0..8
                    _t8v = _t
                    _nf2 = np.floor(_t8v).astype(np.int32)
                    _nf2 = _nf2 + ((_t8v - _nf2) > _mf).astype(np.int32)
                    _nf2 = np.clip(_nf2, 0, 8)
                    # 25/11 MSY (CIZGI COZUMU — OLCULDU): kelime CESITLILIGI.
                    # Olcum: PM22 1.244 farkli kelime uretiyor, bizim eski kod
                    # sadece 89 -> desen kisa surede tekrar ediyor -> DIKEY CIZGI.
                    # COZUM: her 4-bit grubun dolu bit SAYISI = _nb (ton, degismez),
                    # KONUMU ise x/y/slot/blok tohumlu RASTGELE secilir. Boylece
                    # kombinasyon uzayi patlar, tekrar olmaz, TON DEGISMEZ.
                    # 25/11 MSY (TON KALIBRASYONU): eski kodda TOPLAM dolu bit
                    # sayisi _nf2 (0..8) idi. 4 gruba bolununce grup basina
                    # _nf2/4 dusuyor. Onceki denemede her gruba _nf2/2 koydugum
                    # icin murekkep 4 katina cikti (ton 0.17 -> 0.24).
                    # 25/11 MSY TON KALIBRASYONU (olcum): _nf2//4 ile ton 0.1428
                    # cikti, hedef 0.172. Olcek 1.20x -> grup basina bit sayisi
                    # 1.20 ile carpalim; kesirli kismi hash ile olasiliksal yap.
                    # 01/12: 0.96 ton kisici -> 1.0 (notr)
                    _nb_f = np.clip((_nf2.astype(np.float32) / 4.0) * 1.0, 0, 4)
                    _nb = np.floor(_nb_f).astype(np.int32)
                    _nb = _nb + (np.random.default_rng(1234).random(_nb.shape)
                                 < (_nb_f - _nb)).astype(np.int32)
                    _nb = np.clip(_nb, 0, 4)   # grup basina dolu bit (artik kullanilmiyor)
                    # ==================================================================
                    # 30/11 MSY — KUM (GRAIN) COZUMU — PM22 GERCEK DAGILIMI
                    # ==================================================================
                    # OLCUM (00009pm22.prt, 5.838.300 kelime):
                    #   4-bit grup degeri dagilimi (HER grupta ayni):
                    #     0x0 = BOS       %91.90  <- kelimelerin %92'si tamamen bos
                    #     0x5 = bit 0+2   % 3.44
                    #     0x1 = bit 0     % 2.32
                    #     0x4 = bit 2     % 2.20
                    #     0x6 = bit 1+2   % 0.07
                    #     0x9 = bit 0+3   % 0.06
                    #
                    # ESKI CIKTIMIZ: 0xF = %18.8, toplam doluluk %39
                    #   -> PM22'de 4.3 KAT fazla murekkep -> KUM.
                    #   Sebep: her grupta 0..4 RASTGELE bit dolduruluyordu,
                    #   bitler ust uste binince 0xF olusuyordu.
                    #
                    # YENI: bit SAYISINA gore degil, PM22'nin olculen
                    # OLASILIKLARINA gore grup degeri secilir.
                    # Ton = "bos kalma olasiligi" (1 - ton).
                    # ==================================================================
                    _PV = np.array([0x0, 0x5, 0x1, 0x4, 0x6, 0x9], dtype=np.uint32)
                    _PW = np.array([0.9190, 0.0344, 0.0232, 0.0220, 0.0007, 0.0006],
                                   dtype=np.float64)
                    _PW = _PW / _PW.sum()

                    _H, _W = _t.shape
                    _sl_i = int(_sl)
                    _p_i = int(p)
                    _kel = np.zeros((_H, _W), dtype=np.uint32)

                    # ----------------------------------------------------------
                    # 30/11 KALIBRASYON: t = g3*8. Piksel 0.5 -> t=4 -> ton01=0.5
                    # ama PM22'de 0.5 ton ~%40 dolu. Bizim 1. denemede 0.5 ton
                    # %100 dolu cikti -> ton OLCEGI PM22'den ~2.5x buyuk.
                    # Olcum: PM22 dolu orani %9.39 -> ortalama ton ~0.094.
                    # Kalibrasyon: 0.3445 (olculen dogrusal eslemeden hesaplandi).
                    # ----------------------------------------------------------
                    # 30/11 v3: sabit _KAL carpani KALDIRILDI (goruntuye gore
                    # degisiyordu -> renkleri olduruyordu). Ton dogrudan.
                    _ton01 = np.clip(np.asarray(_t, dtype=np.float64) / 8.0,
                                     0.0, 1.0)
                    # 30/11 v3: PM22 dolu %8, bizim %3.24 -> ton eslemesini
                    # gamma ile guclendir (koyu/orta tonlar daha cok murekkep).
                    # 01/12 MSY ("renkler cok soluk, kullanici ICC'si kullanilsin"):
                    # ESKI: ton_gamma varsayilan 0.50 -> ton^0.5 -> 0.25 ton
                    #   iki katina cikiyordu (0.25 -> 0.50). C/M/Y hepsi ayni
                    #   oranda koyulasinca doygunluk dusuyor, RENKLER SOLUK.
                    # YENI: varsayilan 1.0 (lineer). Kullanici isterse ayarlar.
                    _GAM = float(getattr(ayar, 'ton_gamma', 1.0) or 1.0)
                    _ton01 = np.power(_ton01, _GAM)
                    # bos kalma olasiligi: 1 - ton (PM22 %90.6 bos)
                    _p_bos = np.clip(1.0 - _ton01, 1e-4, 1.0)

                    # ==================================================
                    # 01/12 MSY (KRITIK — "renkler cok soluk"):
                    # ESKI KOD _PW tablosu SABIT olasiliklarla grup degeri
                    # seciyordu: grup basina ortalama 1.44 bit -> 4 grup x 1.44
                    # = 5.77/16 = TON TAVANI %29. Ton 0.815 (koyu kirmizi)
                    # bile %29 basiliyordu -> RENKLER SOLUK, doygunluk yok.
                    #
                    # YENI: ton dogrudan bit ORANINA cevrilir:
                    #   hedef_dolu_bit = ton01 * 16   (ton 1.0 -> 16 bit dolu)
                    #   her 4-bit gruba ton oraninda RASTGELE bit doldurulur.
                    # Ton korunur, desen dagilmis kalir (kum yok).
                    # ==================================================
                    _H_, _W_ = _t.shape
                    # ton -> dolu bit orani (0..1)
                    _pdolu = np.clip(_ton01, 0.0, 1.0)
                    # PM22 tarzi: 4-bit gruplar halinde, her grupta bagimsiz
                    _kel = np.zeros((_H_, _W_), dtype=np.uint32)
                    for _g in range(4):
                        _rng = np.random.default_rng(
                            (_g + 1) * 2654435761
                            + _sl_i * 40503 + _p_i * 2246822519
                            + int(_H_))
                        # her bit icin olasiliksal karar (ton orani)
                        _bits = (_rng.random((_H_, _W_, 4))
                                 < _pdolu[..., None]).astype(np.uint32)
                        # 4 biti 4-bit gruba paketle (bit0..bit3)
                        _grup = (_bits[..., 0] * 1 + _bits[..., 1] * 2
                                 + _bits[..., 2] * 4 + _bits[..., 3] * 8)
                        _kel |= (_grup << (4 * _g))
                    _kel = _kel.astype(np.uint32)
                    # 28/11 v1.6.0 — PM22 GERCEK MOTORU (dither.dll):
                    # DLL yuklenebiliyorsa StochasticHalftone.Action16
                    # cikisini kullan. Yuklenemezse yukaridaki yerel dither
                    # (Bayer/hash) aynen gecerli -> BOZULMA RISKI YOK.
                    if _dn is not None:
                        try:
                            if _dn.kullanilabilir():
                                _key = ('nd', _sl_i, _g3.shape)
                                _nd = _dn._CACHE.get(_key)
                                if _nd is None:
                                    _nd = _dn.Pm22Dither(kanal_sayisi=8,
                                                         seviye=16)
                                    _dn._CACHE[_key] = _nd
                                _mask8 = _nd.uygula(_g3)
                                if _mask8 is not None and _mask8.any():
                                    # 28/11 v1.6.1 — KUM COZUMU: onceki kod
                                    # 16 alt-satirin HEPSINE AYNI 8-bit maskeyi
                                    # basiyordu -> dikey tekrar + kum.
                                    # Artik her alt-satir icin maskeyi KAYDIR
                                    # (satir + bit bazli ofset) -> 16 farkli
                                    # desen, tekrar yok, ton ayni kalir.
                                    _m0 = _mask8
                                    _Hm, _Wm = _m0.shape
                                    _kel = np.zeros((_Hm, _Wm), dtype=np.uint32)
                                    _yy16 = np.arange(_Hm, dtype=np.int64)[:, None]
                                    _xx16 = np.arange(_Wm, dtype=np.int64)[None, :]
                                    for _b in range(16):
                                        # her alt-satir icin farkli faz (altin
                                        # oranli kayma -> periyot kirilir)
                                        _oy = int((_b * 71 + _sl_i * 37) % _Hm)
                                        _ox = int((_b * 113 + _p_i * 53) % _Wm)
                                        _s = np.roll(_m0, (_oy, _ox), axis=(0, 1))
                                        _bit = _s.astype(np.uint32)
                                        _kel |= (_bit << _b)
                                    _kel = _kel.astype(np.uint32)
                                    if log is not None and p == 0 and _sl == 0:
                                        log('PM22 native dither: %d/%d dolu'
                                            % (int(_mask8.sum()),
                                               _mask8.size))
                        except Exception as _nde:
                            if log is not None and p == 0 and _sl == 0:
                                log('native dither atlandi: %s'
                                    % str(_nde)[:80])
                    # 25/11 MSY: _kel yukarida (PM22 desen tablosu + x/y faz)
                    # uretildi. v1.0.44'un eski "ilk n cift + permutasyon"
                    # blogu BURADAYDI ve _kat'i yeniden hesaplayip _kel'in
                    # uzerine yaziyordu -> tum desen denemeleri bosa gidiyordu.
                    # KALDIRILDI. Adresleme v1.0.44 ile ayni (renk korunur).
                    # 01/12 MSY (KRITIK): `gecerli` HER BLOKTA 0..224 arasi
                    # (blok ici indeks). 8*gecerli -> her blok ayni satirlara
                    # yaziyor, 8 blok birbirini EZIYOR.
                    # DOGRU: mutlak cikti satiri = p*BLK + gecerli
                    #   p=0 -> 0..224, p=1 -> 225..449, ... p=7 -> 1575..1799
                    # ==================================================
                    # 01/12 MSY (RENK EZILMESI KOK NEDENI — BULUNDU):
                    # PRT yapisi: 8 DUZLEM (kanal), her duzlem H_PAD satir.
                    #   duzlem = _sl  (0=C, 1=M, 2=Y, 3=K)
                    #   satir  = Ls[gecerli]  (0..1799, MUTLAK cikti satiri)
                    #   hucre  = _kel[satir]  (16-bit kelime = 8 alt-satir x 2 bit)
                    #
                    # ESKI HATA: `8 * Ls + _sl` -> satir 1799*8+3 = 14395
                    #   H_PAD=1800 sinirina takilip TUM VERI ATILIYORDU.
                    #   Sonuc: C/M/Y ayni bos satirlara yazildi -> RENKLER EZILDI,
                    #   doluluk %10-14'te kaldi ("yuzde 10 gibi basiliyor").
                    #
                    # DOGRU: _sl DUZLEM indeksi, satir icinde degil.
                    # ==================================================
                    _hedef_r = Ls[gecerli].astype(np.int64)
                    _ok = (_hedef_r >= 0) & (_hedef_r < H_PAD)
                    plane[_hedef_r[_ok]] = _kel[_ok].astype('>u2')
            # 20/11: beyaz katman (slot 4) — alpha maskesi, 8 alt-satir
            if W_ is not None:
                # 21/11 v18 (PM22 ölçümü): beyaz slot4, 8 alt-satır aynı,
                # dolu piksel = 65535 (tam). satir4'te %100 dolu.
                _ws = np.asarray(W_[src], dtype=np.float32).reshape(-1, W_PRT)
                _vm = _ws > 0.5
                # 23/11 v3: beyaz da HER satirin kendi 8 alt-satirina yazilir
                # (onceden yalniz 1/8 dolu -> kalan satirlarda bosluk = cizgi).
                _idx2 = 8 * np.arange(_vm.shape[0], dtype=np.intp) + 4
                _ok = _idx2 < H_PAD
                plane[_idx2[_ok]] = ((_vm[_ok].astype(np.uint32))
                                     * np.uint32(65535)).astype('>u2')
            f.write(plane.tobytes())
            del plane
    if W_ is not None:
        log(f"  beyaz katman: kapsama %{float((W_ > 0).mean()) * 100:.1f}, "
            f"tepe {float(W_.max()):.2f}")
    log(f"  yazim: 8 duzlem x {BLK} dongu (akis bazli)")
    log(f"  yazildi: {hedef} ({os.path.getsize(hedef):,} bayt)")
    # 25/11 MSY: PDF/PNG'den cevrilen gecici TIF'i sil (disk sismesin)
    if _gecici and os.path.exists(_gecici):
        try:
            os.remove(_gecici)
        except Exception:
            pass
    return hedef
