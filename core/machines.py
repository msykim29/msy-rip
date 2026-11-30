"""MSY Rip — makine profilleri.

Her makine kendi PRT parametreleriyle gelir.
Kullanici ayarlardan makine secer; tum parametreler otomatik dolar.
Yeni makine eklemek icin MAKINELER sozlugune kayit ekle.
"""

MAKINELER = {
    "JLHS600EPS3200 (DTF 6PASS)": {
        "aciklama": "JLHS600 EPS3200 DTF — 6 pass (varsayilan)",
        "kanal_sirasi": ["C", "M", "Y", "Spot_1"],
        "mirror": True,          # 8 kanal: [c0,c1,c2,c3, c3,c2,c1,c0]
        "pass_sayisi": 6,
        "prt_bant_px": 0,     # PRT piksel genisligi (bant)
        "prt_genislik": 720,     # baslik [1]
        "prt_yukseklik": 1800,   # baslik [2]
        "halftone_hucre": 5,
        "halftone_seviye": 4,
        "spot_adi": "Spot_1",
        "renk_yuzde": {"C": 100, "M": 100, "Y": 100, "K": 100, "White": 100},
    },
    "JLHS600EPS3200 (DTF 8PASS)": {
        "aciklama": "JLHS600 EPS3200 DTF — 8 pass",
        "kanal_sirasi": ["C", "M", "Y", "Spot_1"],
        "mirror": True,
        "pass_sayisi": 8,
        "prt_bant_px": 0,
        "prt_genislik": 720,
        "prt_yukseklik": 2400,
        "halftone_hucre": 5,
        "halftone_seviye": 4,
        "spot_adi": "Spot_1",
        "renk_yuzde": {"C": 100, "M": 100, "Y": 100, "K": 100, "White": 100},
    },
    "JLHS600EPS3200 (DTF 4PASS)": {
        "aciklama": "JLHS600 EPS3200 DTF — 4 pass",
        "kanal_sirasi": ["C", "M", "Y", "Spot_1"],
        "mirror": True,
        "pass_sayisi": 4,
        "prt_bant_px": 0,
        "prt_genislik": 720,
        "prt_yukseklik": 1200,
        "halftone_hucre": 5,
        "halftone_seviye": 4,
        "spot_adi": "Spot_1",
        "renk_yuzde": {"C": 100, "M": 100, "Y": 100, "K": 100, "White": 100},
    },
    "Ozel (manuel ayarlar)": {
        "aciklama": "Tum parametreleri elle ayarla",
        "kanal_sirasi": ["C", "M", "Y", "Spot_1"],
        "mirror": True,
        "pass_sayisi": 6,
        "prt_bant_px": 0,
        "prt_genislik": 720,
        "prt_yukseklik": 1800,
        "halftone_hucre": 5,
        "halftone_seviye": 4,
        "spot_adi": "Spot_1",
        "renk_yuzde": {"C": 100, "M": 100, "Y": 100, "K": 100, "White": 100},
    },
}

# ---------------------------------------------------------------------------
# 20/11/2026: PM19'un makine tanim dosyalarindaki TUM modeller eklendi.
# Gongzheng: /tmp/AmGZBKDes.xml (Signature 0x5555, ColorOrder 2, HeadStruct 1)
# Uretici listesi: Ditherparams.xml (AllWin, Mimaki, Mutoh, Roland, Epson, ...)
#
# NOT: PM19'da sadece model ADI ve cozunurluk secenekleri var; pass sayisi ve
# bant genisligi yazici DLL'inde kilitli. Bu yuzden varsayilan olarak dikey
# 1800 dpi + 6 pass + otomatik bant genisligi kullanilir. Kullanici kendi
# makinesinde test edip sonucu bildirdikce ilgili profil guncellenir.
# ---------------------------------------------------------------------------

_DTF_VARSAYILAN = {
    "kanal_sirasi": ["C", "M", "Y", "Spot_1"],
    "mirror": True,
    "pass_sayisi": 6,
    "prt_bant_px": 0,
    "prt_genislik": 720,
    "prt_yukseklik": 1800,
    "halftone_hucre": 5,
    "halftone_seviye": 4,
    "spot_adi": "Spot_1",
    "renk_yuzde": {"C": 100, "M": 100, "Y": 100, "K": 100, "White": 100},
}

# (gorunen ad, uretici grubu, dikey dpi, not)
_EK_MODELLER = [
    # --- Gongzheng (DTF / rulo) ---
    ("Gongzheng GZBK-DX5 (DTF)",            "Gongzheng", 1080, "PM19 modeli"),
    ("Gongzheng GZBK-DX7 (DTF)",            "Gongzheng", 1080, "PM19 modeli"),
    ("Gongzheng GZBK-DX10 (DTF)",           "Gongzheng", 1080, "PM19 modeli"),
    ("Gongzheng GZBK-DX5113 (DTF)",         "Gongzheng", 1800, "PM19 modeli"),
    ("Gongzheng GZBK-X5 (DTF)",             "Gongzheng", 1080, "PM19 modeli"),
    ("Gongzheng GZBK-XP600-4C (DTF)",       "Gongzheng", 1080, "XP600 kafa"),
    ("Gongzheng GZBK-A3-3452 (DTF A3)",     "Gongzheng", 1080, "A3 masaustu"),
    ("Gongzheng GZBK-BJBK-DX5-7",           "Gongzheng", 1080, "BJBK serisi"),
    ("Gongzheng GZBK-BJBK-DX1201",          "Gongzheng", 1800, "BJBK serisi"),
    ("Gongzheng GZBK-BJBK-DX5113-4720",     "Gongzheng", 1200, "BJBK serisi"),
    ("Gongzheng GZBK-BJBK-JINDIE",          "Gongzheng", 1200, "BJBK serisi"),
    # --- Gongzheng UV ---
    ("Gongzheng GZBK-UV-DX5",               "Gongzheng UV", 1080, "UV, 8 kafa"),
    ("Gongzheng GZBK-UV-DX7",               "Gongzheng UV", 1080, "UV, 8 kafa"),
    ("Gongzheng GZBK-UV-DX10",              "Gongzheng UV", 1080, "UV, 8 kafa"),
    ("Gongzheng GZBK-UV-DX10-X",            "Gongzheng UV", 1080, "UV, 10 kafa"),
    ("Gongzheng GZBK-UV-DX10-X2",           "Gongzheng UV", 1080, "UV, 8 kafa"),
    ("Gongzheng GZBK-UV-X5",                "Gongzheng UV",  540, "UV"),
    ("Gongzheng GZBK-UV-X5-X",              "Gongzheng UV",  540, "UV"),
    ("Gongzheng SZ-UV-DX10",                "Gongzheng UV", 1080, "UV, 6 kafa"),
    ("Gongzheng SZ-UV-BK-DX10",             "Gongzheng UV", 1080, "UV, 8 kafa"),
    # --- AllWin / Allen (320 Allen ailesi) ---
    ("AllWin / Allen 320 (DTF 6PASS)",      "AllWin", 1800, "320 Allen ailesi"),
    ("AllWin / Allen 320 (DTF 8PASS)",      "AllWin", 2400, "320 Allen ailesi"),
    ("AllWin / Allen 320 (DTF 4PASS)",      "AllWin", 1200, "320 Allen ailesi"),
    ("AllWin / Allen 60cm (DTF 6PASS)",     "AllWin", 1800, "60 cm media"),
    # --- Diger yaygin DTF markalari (PM19 uretici listesi) ---
    ("YongLi DTF (6PASS)",                  "YongLi", 1800, "PM19 uretici"),
    ("ZhongYe DTF (6PASS)",                 "ZhongYe", 1800, "PM19 uretici"),
    ("ChiTing DTF (6PASS)",                 "ChiTing", 1800, "PM19 uretici"),
    ("CJET DTF (6PASS)",                    "CJET", 1800, "PM19 uretici"),
    ("SID Signs DTF (6PASS)",               "SID Signs", 1800, "PM19 uretici"),
    ("DGI DTF (6PASS)",                     "DGI", 1800, "PM19 uretici"),
    ("AIC / Epson DTF (i3200)",             "AIC", 1800, "i3200 tabanli"),
    ("Mimaki DTF (6PASS)",                  "Mimaki", 1800, "PM19 uretici"),
    ("Mutoh DTF (6PASS)",                   "Mutoh", 1800, "PM19 uretici"),
    ("Roland DTF (6PASS)",                  "Roland", 1800, "PM19 uretici"),
    ("Matan DTF (6PASS)",                   "Matan", 1800, "PM19 uretici"),
    ("Neolt DTF (6PASS)",                   "Neolt", 1800, "PM19 uretici"),
    ("Astro DTF (6PASS)",                   "Astro", 1800, "PM19 uretici"),
    ("Azero DTF (6PASS)",                   "Azero", 1800, "PM19 uretici"),
    ("Grapo DTF (6PASS)",                   "Grapo", 1800, "PM19 uretici"),
]

for _ad, _grup, _dpi, _not in _EK_MODELLER:
    if _ad in MAKINELER:
        continue
    _m = dict(_DTF_VARSAYILAN)
    _m["aciklama"] = f"{_grup} — {_not} ({_dpi} dpi dikey)"
    _m["prt_yukseklik"] = _dpi
    _m["renk_yuzde"] = dict(_DTF_VARSAYILAN["renk_yuzde"])
    _m["kanal_sirasi"] = list(_DTF_VARSAYILAN["kanal_sirasi"])
    MAKINELER[_ad] = _m



# ---------------------------------------------------------------------------
# 01/12/2026 — PM22 GERCEK DRIVER VERISI
# Kaynak: FLEXI22/OutputDrivers/{AmGZBKDes,AmAudleyDes}.xml
# Her model icin ColorOrder, Signature, HeadStruct, DLL adi ve gecerli
# cozunurluk listesi XML'den OKUNDU (uydurma degil).
# Ayristirici: workspace/scripts/pm22_driver_parse.py
# JSON: workspace/knowledge/projects/msy-rip/pm22_drivers/machines_full.json
# (model, marka, maks_dikey_dpi, dll, gecerli_cozunurlukler)
# ---------------------------------------------------------------------------
_DRIVER_MODELLER = [
    ('AUDLEY-1313CE4M', 'Audley', 1800, 'HTPrintAPI.dll', 'V300x600,V600x600,V600x900,V600x1200,V600x1800'),
    ('AUDLEY-4C', 'Audley', 4320, '', '720x720,720x1080,720x1440,720x1800,720x2160,720x2880'),
    ('AUDLEY-6C', 'Audley', 4320, '', '720x720,720x1080,720x1440,720x1800,720x2160,720x2880'),
    ('AUDLEY-DX-4C', 'Audley', 2880, 'PrinterPort.dll', '360x360,360x720,360x1080,360x1440,360x2160,360x2880'),
    ('AUDLEY-EP5113', 'Audley', 3000, 'HTPrintAPI_5113.dll', 'v360x600,v360x1200,v360x1800,v360x2400,v720x600,v720x1200'),
    ('AUDLEY-GEN5', 'Audley', 3600, 'PrinterPort.dll', '635x300,635x600,635x900,635x1200,635x1800,635x2400'),
    ('AUDLEY-H1-XP600-4H', 'Audley', 1800, 'Hanson.dll', ''),
    ('AUDLEY-HS-F3', 'Audley', 1800, 'Hanson.dll', 'v720x900,v720x1200,v720x1800,v360x1200,v360x1800'),
    ('AUDLEY-HS-F6', 'Audley', 2400, 'Hanson.dll', 'v720x600,v720x1200,v720x2400,v360x1200,v360x2400'),
    ('AUDLEY-NC-DX', 'Audley', 2160, 'HTPrintAPI.dll', 'V360x1080(3Pass),V360x1440(4Pass),V360x2160(6Pass),V720x720(4Pass),V720x1080(6Pass),V720x1440(8Pass)'),
    ('AUDLEY-NC-DX-WV', 'Audley', 2160, 'HTPrintAPI06092.dll', 'V360x1080(3Pass),V360x1440(4Pass),V360x2160(6Pass),V720x720(4Pass),V720x1080(6Pass),V720x1440(8Pass)'),
    ('AUDLEY-S3200-UV5B', 'Audley', 2400, 'PrinterPort.dll', 'v720x1200,v720x1800,v720x2400,V720x720,V720x1080,V720x1440'),
    ('AUDLEY-S8', 'Audley', 1800, 'PrinterPort.dll', ''),
    ('AUDLEY-TY-700', 'Audley', 2400, 'PrinterPort.dll', 'v720x1200,v720x1800,v720x2400'),
    ('AUDLEY-TY-700_F1080', 'Audley', 2880, 'HTPrintAPI_XP600.dll', 'V360x1440,V360x2160,V360x2880,V720x720,V720x1080,V720x1440'),
    ('AUDLEY-UV-D8', 'Audley', 2160, 'HTPrintAPI_TX800_2.dll', 'v360x720,v360x1080,v360x1440,v360x2160,v720x720,v720x1080'),
    ('AUDLEY-UV2513-4C-WV', 'Audley', 1800, 'RECI.dll', '720x600,720x900,720x1200,720x1800'),
    ('GZBK-A3-3452', 'Gongzheng', 2160, 'HTPrintAPI0406.dll', 'v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-BJBK-DX1201', 'Gongzheng', 2400, 'PrinterPort.dll', 'v360x1200,v360x1800,v360x2400,v720x600,v720x900,v720x1200'),
    ('GZBK-BJBK-DX5-7', 'Gongzheng', 1440, 'PrinterPort.dll', 'v360x1080,v720x360,v720x720,v720x1080,v720x1440'),
    ('GZBK-BJBK-DX5113-4720', 'Gongzheng', 2400, 'PrinterPort.dll', 'v720x600,v720x900,v720x1200,v720x1800,v720x2400,v360x1200'),
    ('GZBK-BJBK-JINDIE', 'Gongzheng', 2400, 'PrinterPort.dll', 'v720x600,v720x900,v720x1200,v720x1800,v720x2400'),
    ('GZBK-DX10', 'Gongzheng', 2160, 'GZBK-DX10.dll', 'v360x1080 6Pass,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-DX5', 'Gongzheng', 2160, 'GZBK-DX5.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-DX5113', 'Gongzheng', 3600, 'GZBK-DX5113.dll', 'v360x1800,v720x1200,v720x1800,v720x2400,v720x3600'),
    ('GZBK-DX7', 'Gongzheng', 2160, 'GZBK-DX7.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-UV-DX10', 'Gongzheng', 1440, 'GZBK-UV-DX10.dll', 'v360x1080,v720x720,v720x1080,v720x1440'),
    ('GZBK-UV-DX10-X', 'Gongzheng', 2160, 'GZBK-UV-DX10.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v360x1440,v360x2160'),
    ('GZBK-UV-DX10-X2', 'Gongzheng', 1440, 'GZBK-UV-DX10.dll', 'v360x1080,v720x720,v720x1080,v720x1440'),
    ('GZBK-UV-DX5', 'Gongzheng', 2160, 'GZBK-UV-DX5.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-UV-DX5-X', 'Gongzheng', 2160, 'GZBK-UV-DX5.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-UV-DX7', 'Gongzheng', 2160, 'GZBK-UV-DX7.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-UV-DX7-X', 'Gongzheng', 2160, 'GZBK-UV-DX7.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('GZBK-UV-X5', 'Gongzheng', 2880, 'GZBK-UV-X5.dll', 'v360x540,v360x720,v360x1080,v360x1440,v360x2160,v360x2880'),
    ('GZBK-UV-X5-X', 'Gongzheng', 2160, 'GZBK-UV-X5.dll', 'v360x540,v360x720,v360x1080,v360x1440,v360x2160'),
    ('GZBK-X5', 'Gongzheng', 2160, 'GZBK-X5.dll', 'v360x540,v360x720,v360x1080,v360x1440,v360x2160'),
    ('GZBK-XP600-4C', 'Gongzheng', 2160, 'HTPrintAPI0406.dll', 'v360x1080,v720x720,v720x1080,v720x1440,v720x2160'),
    ('SZ-UV-BK-DX10', 'Gongzheng', 1800, '', ''),
    ('SZ-UV-DX10', 'Gongzheng', 1800, '', ''),
]

_DRIVER_TABLO = {}
for _ad, _marka, _dpi, _dll, _res in _DRIVER_MODELLER:
    _DRIVER_TABLO[_ad] = {
        'marka': _marka,
        'mak_dpi': _dpi,
        'dll': _dll,
        'cozunurlukler': _res,
    }
    if _ad not in MAKINELER:
        _m = dict(_DTF_VARSAYILAN)
        _m['aciklama'] = f'{_marka} — PM22 surucusu (maks {_dpi} dpi dikey)'
        _m['prt_yukseklik'] = _dpi
        _m['surucu_dll'] = _dll
        _m['cozunurlukler'] = _res
        _m['renk_yuzde'] = dict(_DTF_VARSAYILAN['renk_yuzde'])
        _m['kanal_sirasi'] = list(_DTF_VARSAYILAN['kanal_sirasi'])
        MAKINELER[_ad] = _m
    else:
        MAKINELER[_ad]['surucu_dll'] = _dll
        MAKINELER[_ad]['cozunurlukler'] = _res


def surucu_bilgisi(makine_adi: str) -> dict:
    """PM22 surucu tablosundan model bilgisi don (yoksa {})."""
    return dict(_DRIVER_TABLO.get(makine_adi, {}))


def uygula(ayar, makine_adi):
    """Makine profilini Ayarlar nesnesine uygula."""
    m = MAKINELER.get(makine_adi)
    if not m:
        return False
    ayar.makine = makine_adi
    ayar.kanal_sirasi = list(m["kanal_sirasi"])
    ayar.pass_sayisi = m["pass_sayisi"]
    ayar.prt_bant_px = m["prt_bant_px"]  # 0 = otomatik
    ayar.prt_genislik = m["prt_genislik"]
    ayar.prt_yukseklik = m["prt_yukseklik"]
    ayar.halftone_hucre = m["halftone_hucre"]
    ayar.halftone_seviye = m["halftone_seviye"]
    ayar.spot_adi = m["spot_adi"]
    ayar.renk_yuzde = dict(m["renk_yuzde"])
    return True


# ---------------------------------------------------------------------------
# 23/11 MSY: KULLANICI PROFILLERI (PM22 "Profile Manager" karsiligi)
# Ozel profiller kullanici klasorunde saklanir:
#   Windows: %APPDATA%\MSYRip\profiles\*.json
#   Linux/macOS: ~/.config/MSYRip/profiles/*.json
# Fabrika profilleri (MAKINELER) her zaman yuklenir; kullanici profilleri
# ustune eklenir (ayni ad varsa kullanici profili kazanir).
# ---------------------------------------------------------------------------

def _profil_dizini() -> str:
    """Kullanici profilleri dizini (yazilabilir olmak ZORUNDA)."""
    import os
    try:
        from core.settings import profil_klasoru
        d = os.path.join(profil_klasoru(), 'machines')
    except Exception:
        d = os.path.join(os.path.expanduser('~'), '.config', 'MSYRip', 'profiles', 'machines')
    try:
        os.makedirs(d, exist_ok=True)
        _t = os.path.join(d, '.yazma_testi')
        with open(_t, 'w') as _f:
            _f.write('ok')
        os.remove(_t)
        return d
    except Exception:
        # Program Files yazilamaz -> kullanici klasoru
        try:
            _ap = os.environ.get('APPDATA') or os.path.expanduser('~/.config')
            d2 = os.path.join(_ap, 'MSYRip', 'profiles', 'machines')
            os.makedirs(d2, exist_ok=True)
            return d2
        except Exception:
            return d


def _profil_yolu(ad: str) -> str:
    import os
    import re as _re
    guvenli = _re.sub(r'[^A-Za-z0-9._ -]+', '_', ad).strip() or 'profil'
    return os.path.join(_profil_dizini(), guvenli + '.json')


def profil_kaydet(ad: str, veri: dict) -> bool:
    """Kullanici profilini JSON olarak kaydet ve MAKINELER'e ekle."""
    import json
    try:
        with open(_profil_yolu(ad), 'w', encoding='utf-8') as f:
            json.dump(veri, f, indent=2, ensure_ascii=False)
        MAKINELER[ad] = veri
        return True
    except Exception:
        return False


def profil_sil(ad: str) -> bool:
    """Kullanici profilini sil (fabrika profili silinemez)."""
    import os
    try:
        if not ozel_profil_mi(ad):
            return False
        yol = _profil_yolu(ad)
        if os.path.exists(yol):
            os.remove(yol)
        MAKINELER.pop(ad, None)
        return True
    except Exception:
        return False


def ozel_profil_mi(ad: str) -> bool:
    """Verilen ad kullanici tarafindan olusturulmus bir profil mi?"""
    import os
    try:
        return os.path.exists(_profil_yolu(ad))
    except Exception:
        return False


def kullanici_profillerini_yukle():
    """Baslangicta kullanici profillerini MAKINELER'e ekle."""
    import glob
    import json
    import os
    try:
        for yol in glob.glob(os.path.join(_profil_dizini(), '*.json')):
            try:
                with open(yol, encoding='utf-8') as f:
                    veri = json.load(f)
                ad = os.path.splitext(os.path.basename(yol))[0]
                # dosya adi ile aciklama adi farkliysa dosya adi gecerli
                veri.setdefault('aciklama', 'Kullanici profili')
                MAKINELER[ad] = veri
            except Exception:
                continue
    except Exception:
        pass


# modul yuklenirken kullanici profillerini de ekle
try:
    kullanici_profillerini_yukle()
except Exception:
    pass
