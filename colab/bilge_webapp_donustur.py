#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Halk'ın Kararı webapp'ini (Algebra V1.2.0 / Qwen3.8-27B) Bilge-9B gövdesine çevirir.

Mevcut dört dosyayı (arka uç .py, JS, HTML, CSS) OKUR, yalnızca gövdeye bağlı satırları değiştirir ve
sonucu AYRI bir klasöre yazar. Kaynak dosyalara dokunmaz. Her değişiklik tam olarak beklenen sayıda
eşleşmezse hiçbir şey yazmadan durur; böylece dosyalar sessizce yarım dönüşmez.

Kullanım:
    python bilge_webapp_donustur.py <kaynak_klasor> <cikis_klasor>
        [--ad "Algebra-Bilge-9B-Decision"] [--kosu Bilge_D02] [--taban-klasor BILGE_TABAN] [--kosu-klasor BilgeV1]

Kaynak klasörde dosyalar içerikten tanınır (adları önemli değil):
    arka uç : "@app.route" içeren .py      JS  : "getWebAppBackendUrl" içeren dosya
    HTML    : '<div id="tkm">' içeren      CSS : ":root" ile "#tkm" içeren (değişmeden kopyalanır)

Çıkış: backend.py, app.js, body.html, style.css ve DONUSUM_KAYDI.json (kaynak/çıkış sha256'ları, uygulanan değişiklikler).

Ayraçlar D02 koşusuna aittir (bilge_kumanda.py 1.7, deney D02_v5o_e2_s42_bos):
    <state> = <|im_start|>, diğer dördü Bilge ayrılmış token 3..6.
Başka bir koşu dağıtılacaksa --ayrac ile o koşunun TANIM.json'ındaki listeyi ver.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

D02_AYRAC = ["<|im_start|>"] + [f"<|bilge_reserved_special_token_{i}|>" for i in (3, 4, 5, 6)]


class Donusum:
    def __init__(self, ad, metin):
        self.ad, self.metin, self.kayit = ad, metin, []

    def degistir(self, eski, yeni, adet=1, aciklama=""):
        n = self.metin.count(eski)
        if n != adet:
            raise SystemExit(f"[{self.ad}] beklenen {adet}, bulunan {n} eşleşme: {eski[:90]!r}\n"
                             "Kaynak dosya beklenen sürüm değil (v4-AlgebraV12); hiçbir şey yazılmadı.")
        self.metin = self.metin.replace(eski, yeni)
        self.kayit.append({"tur": "metin", "adet": n, "eski": eski[:120], "aciklama": aciklama})

    def duzenli(self, desen, yeni, adet=1, aciklama=""):
        self.metin, n = re.subn(desen, lambda _m: yeni, self.metin, flags=re.S)
        if n != adet:
            raise SystemExit(f"[{self.ad}] beklenen {adet}, bulunan {n} eşleşme (desen): {desen[:90]!r}\n"
                             "Kaynak dosya beklenen sürüm değil (v4-AlgebraV12); hiçbir şey yazılmadı.")
        self.kayit.append({"tur": "desen", "adet": n, "eski": desen[:120], "aciklama": aciklama})


def arka_uc(metin, a):
    d = Donusum("backend", metin)
    # --- modül belge dizgisini koru; başına sürüm satırı ekle, kalan kodda model adını değiştir
    bas = d.metin.index('"""')
    son = d.metin.index('"""', bas + 3) + 3
    belge, govde = d.metin[:son], d.metin[son:]
    belge = belge[:bas + 3] + (
        f"\nv5-Bilge ({datetime.now(timezone.utc):%d.%m.%Y}): GÖVDE DEĞİŞTİ - Qwen3.8-27B yerine TÜBİTAK BİLGEM Bilge-9B-base + Kev LoRA "
        f"({a.ad}, koşu {a.kosu}). Taban yerel klasörden yüklenir (hf_cache yok); Kev ayraçları ve head.pt'deki taban yolu "
        "ÇALIŞMA ANINDA çevrilir (kev_ref dosyalarına dokunulmaz). bilge_webapp_donustur.py üretti. Aşağıdaki eski sürüm notları tarihçedir.\n"
    ) + belge[bas + 3:]
    n_ad = govde.count("Algebra V1.2.0")
    govde = govde.replace("Algebra V1.2.0", a.ad)
    d.metin = belge + govde
    d.kayit.append({"tur": "metin", "adet": n_ad, "eski": "Algebra V1.2.0 (belge dizgisi dışında)", "aciklama": "görünen model adı"})

    d.degistir('os.environ.get("TKM_FOLDER", "AlgebraV12")', f'os.environ.get("TKM_FOLDER", "{a.kosu_klasor}")', aciklama="yardımcı dosyalar klasörü")
    d.degistir('os.environ.get("TKM27B_FOLDER", "TKM27B_TABAN")', f'os.environ.get("TKM27B_FOLDER", "{a.taban_klasor}")', aciklama="taban model klasörü")
    d.degistir('os.environ.get("TKM27B_RUN_FOLDER", "AlgebraV12")', f'os.environ.get("TKM27B_RUN_FOLDER", "{a.kosu_klasor}")', aciklama="koşu klasörünün bulunduğu klasör")
    d.degistir('os.environ.get("TKM27B_RUN", "Algebra_v1.2")', f'os.environ.get("TKM27B_RUN", "{a.kosu}")', aciklama="koşu klasörü")
    d.degistir("MAKS_STATE_KARAKTER = 20000\n",
               "MAKS_STATE_KARAKTER = 20000\n"
               'TABAN_ALT = os.environ.get("BILGE_TABAN_ALT", "Bilge-9B-base")       # FOLDER_27B içinde taban model klasörü (config.json, model.safetensors, tokenizer*.json)\n'
               f"BILGE_AYRAC = {a.ayrac!r}   # koşunun eğitildiği Kev ayraçları: <state>, <q>, <opt>, </opt>, <decide>\n",
               aciklama="yeni ayarlar: TABAN_ALT, BILGE_AYRAC")
    d.duzenli(r'"\(3 tohum çorbası r48 \+ hesap katmanı 2\.0\.0\)"|\(3 tohum çorbası r48 \+ hesap katmanı 2\.0\.0\)',
              "(Bilge-9B-base + Kev LoRA + hesap katmanı 2.0.0)", aciklama="durum metni")

    # --- yükleme bloğu: hf_cache denetimi yerine taban klasörü denetimi + iki çalışma-anı yaması
    yeni_blok = (
        '            taban = os.path.join(_klasor(FOLDER_27B), TABAN_ALT)\n'
        '            eksik = [g for g in ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json") if not os.path.exists(os.path.join(taban, g))]\n'
        '            if eksik:\n'
        '                raise FileNotFoundError(f"Bilge-9B-base klasöründe eksik: {eksik} (klasör: {taban})")\n'
        '            import kev.checkpoint as _kc\n'
        '            import kev.model as _km\n'
        '            _km.SPECIAL[:] = BILGE_AYRAC           # (a) Kev ayraçları: liste yerinde değişir, kev_ref dosyasına dokunulmaz\n'
        '            if not getattr(_kc.read_meta, "_bilge", False):   # (b) head.pt\'deki taban yolu eğitim ortamına aittir; buradaki klasöre çevir\n'
        '                _oku = _kc.read_meta\n'
        '                def _oku_tabanli(r):\n'
        '                    m = _oku(r); m.base, m.base_revision = taban, None\n'
        '                    return m\n'
        '                _oku_tabanli._bilge = True\n'
        '                _kc.read_meta = _oku_tabanli\n'
    )
    d.duzenli(r'            if not os\.path\.isdir\(os\.environ\.get\("HF_HUB_CACHE", ""\)\):\s*\n\s*raise FileNotFoundError\([^\n]*\)\n',
              yeni_blok, aciklama="taban klasörü denetimi + ayraç ve taban yolu yamaları")
    d.degistir("(27B sınırı: state 1024 token, soru+seçenekler 1664)", "(servis bağlamı aşıldı)", aciklama="yanlış sınır metni")
    d.degistir('{"max_state": 1024, "sicaklik": dict(_T27)}', '{"sicaklik": dict(_T27)}', aciklama="yanlış max_state alanı")
    return d


def js(metin, a):
    d = Donusum("js", metin)
    d.degistir("var ilkDurum = true;", 'var ilkDurum = true, modelAd = "";', aciklama="model adı arka uçtan okunur")
    d.degistir("var m = seciliModel(), dm = d[m] || {};", "var m = seciliModel(), dm = d[m] || {}; modelAd = dm.ad || modelAd;", aciklama="model adı arka uçtan okunur")
    d.degistir('rozet("yükleniyor… (27B: birkaç dakika)", "sari")', 'rozet("yükleniyor… (birkaç dakika)", "sari")')
    d.degistir('hataGoster("Algebra V1.2.0 yüklenemedi: " + dm.hata)', 'hataGoster((modelAd || "Model") + " yüklenemedi: " + dm.hata)')
    d.degistir('"27B CPU\'da hesaplıyor… (dakikalar sürebilir)"', '"model hesaplıyor… (CPU\'da uzun sürebilir)"')
    d.degistir('"Algebra V1.2.0 · " + r.ms', '(modelAd || r.model) + " · " + r.ms')
    d.degistir('" · state ≤ 1024 token"', '""', aciklama="yanlış sınır metni")
    return d


def html(metin, a):
    d = Donusum("html", metin)
    d.degistir('<div class="baslik">Algebra V1.2.0 - Karar Motoru</div>', f'<div class="baslik">{a.ad} - Karar Motoru</div>')
    d.degistir('<option value="tkm_27b">Algebra V1.2.0 (27B, CPU)</option>', f'<option value="tkm_27b">{a.ad} (9B, CPU)</option>',
               aciklama="value aynı kalır: arka uçtaki model anahtarı")
    d.degistir("Model CPU'da bir istek (3 soru) için 30-40 sn çalışır; GPU gelince saniyenin altına iner.",
               "Bu gövdede CPU yanıt süresi henüz ölçülmedi.", aciklama="27B'ye ait süre bilgisi kaldırıldı")
    d.degistir("(en fazla 50)", "(en fazla 10)", aciklama="arka uç sınırıyla tutarlı")
    d.duzenli(r'<footer class="alt-bilgi">.*?</footer>',
              f'<footer class="alt-bilgi">Halk\'ın Kararı · {a.ad} (Bilge-9B-base + Kev LoRA + hesap katmanı 2.0.0) · Kapalı devre, dış erişim yok · '
              'Bilge ile geliştirilmiştir (bilge.gov.tr/license)</footer>', aciklama="alt bilgi + lisans ibaresi")
    return d


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kaynak")
    ap.add_argument("cikis")
    ap.add_argument("--ad", default="Algebra-Bilge-9B-Decision", help="arayüzde görünen model adı")
    ap.add_argument("--kosu", default="Bilge_D02", help="managed folder içindeki koşu klasörü (kontrol_noktasi kopyası)")
    ap.add_argument("--taban-klasor", dest="taban_klasor", default="BILGE_TABAN", help="Bilge-9B-base/ klasörünü tutan managed folder")
    ap.add_argument("--kosu-klasor", dest="kosu_klasor", default="BilgeV1", help="koşu klasörü, kev_ref zip, peft wheel, tkm_hesap.py için managed folder")
    ap.add_argument("--ayrac", nargs=5, default=D02_AYRAC, help="koşunun beş Kev ayracı (varsayılan: D02)")
    a = ap.parse_args()
    if not re.fullmatch(r"[^\"'<>\\\n]{1,80}", a.ad):
        raise SystemExit("--ad tırnak, < > ya da ters bölü içeremez")
    kaynak, cikis = Path(a.kaynak), Path(a.cikis)
    if cikis.resolve() == kaynak.resolve():
        raise SystemExit("çıkış klasörü kaynakla aynı olamaz")

    bulunan = {}
    for yol in sorted(p for p in kaynak.rglob("*") if p.is_file() and p.stat().st_size < 5_000_000):
        try:
            t = yol.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        tur = ("backend" if "@app.route" in t and yol.suffix == ".py" else "js" if "getWebAppBackendUrl" in t and "(function ()" in t
               else "html" if '<div id="tkm">' in t and "<header" in t else "css" if ":root" in t and "#tkm" in t and "{" in t and "function" not in t else None)
        if tur:
            if tur in bulunan:
                raise SystemExit(f"{tur} için iki aday var: {bulunan[tur][0]} ve {yol}; kaynak klasörü tek sürüme indir")
            bulunan[tur] = (yol, t)
    eksik = [k for k in ("backend", "js", "html", "css") if k not in bulunan]
    if eksik:
        raise SystemExit(f"kaynak klasörde bulunamadı: {eksik}")

    sonuc = {"backend": arka_uc(bulunan["backend"][1], a), "js": js(bulunan["js"][1], a), "html": html(bulunan["html"][1], a)}
    compile(sonuc["backend"].metin.replace("@app.route", "@_app_yok.route"), "backend.py", "exec")   # sözdizimi denetimi
    adlar = {"backend": "backend.py", "js": "app.js", "html": "body.html", "css": "style.css"}
    cikis.mkdir(parents=True, exist_ok=True)
    kayit = {"zaman": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "ad": a.ad, "kosu": a.kosu, "taban_klasor": a.taban_klasor,
             "kosu_klasor": a.kosu_klasor, "ayrac": a.ayrac, "donusturucu_sha256": sha(Path(__file__).read_bytes()), "dosyalar": {}}
    for tur, ad in adlar.items():
        yol, eski = bulunan[tur]
        yeni = sonuc[tur].metin if tur in sonuc else eski
        (cikis / ad).write_text(yeni, encoding="utf-8", newline="\n")
        kayit["dosyalar"][ad] = {"kaynak": str(yol), "kaynak_sha256": sha(yol.read_bytes()), "cikis_sha256": sha((cikis / ad).read_bytes()),
                                 "degisiklikler": sonuc[tur].kayit if tur in sonuc else []}
        print(f"{ad:10s} <- {yol.name:28s} {len(kayit['dosyalar'][ad]['degisiklikler'])} değişiklik")
    (cikis / "DONUSUM_KAYDI.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    print("yazıldı:", cikis)


if __name__ == "__main__":
    sys.exit(main())
