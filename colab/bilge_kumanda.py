#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BİLGE KUMANDA — Bilge-9B-base üzerinde Algebra (Kev) tarifiyle karar modeli eğitimi. TEK DOSYA.

Colab'da her seferinde AYNI hücre çalıştırılır:

    from google.colab import drive; drive.mount("/content/drive")
    !python -u /content/drive/MyDrive/bilge_kev/bilge_kumanda.py

Çalışma mantığı ("ekle ve yeniden çalıştır"):
  * Bu dosya Drive'da durur. Yeni bir deney için aşağıdaki DENEYLER listesine bir kayıt EKLENİR
    (eskiler silinmez, değiştirilmez) ve aynı hücre yeniden çalıştırılır.
  * Biten aşamalar Drive'daki DURUM.json'dan okunur ve atlanır; yalnızca eksik olan çalışır.
  * Oturum koparsa aynı hücre yeniden çalıştırılır; ölçüm kaldığı satırdan sürer.
    (Kev'de LoRA eğitimi yarıda kalırsa baştan başlar; ön uçuş süre tahmini bu yüzden var.)

Kanıt izi (her aşama için, Drive'da -> Drive masaüstü uygulamasıyla PC'ye de iner):
  KAYIT/defter.jsonl      her aşama olayı: zaman, deney, durum, süre, kod özeti (sha256), ölçülen değerler
  KAYIT/NOTLAR.md         aynı olayların okunur Türkçe günlüğü
  KAYIT/kod/              bu dosyanın çalıştırılan HER sürümünün birebir kopyası (zaman + sha256 adlı)
  KAYIT/ortam/            Kev sürümü, yama farkı, paket listesi, GPU, taban model sha256
  KAYIT/pc/               PC'deki yükleme betiğinin kaydı (indirilen dosyaların sha256'ları) — pc_yukle.ps1 yazar
  deneyler/<ad>/          KANIT.json (girdi/çıktı sha256'ları), training_config.json, günlükler,
                          kontrol_noktasi/ (LoRA + head.pt + SICAKLIK_devT.json; webapp'e konacak klasör),
                          olcum/ (ham logitler, SONUC.md, SONUC.json)

Algebra V1.1 tarifinden bilinçli sapmalar (TARIF içinde işaretli):
  ayraç token'ları  Qwen <|fim_*|>/<|box_*|>  ->  Bilge ayrılmış token 2..6 (Qwen token'ları Bilge sözlüğünde yok)
  special_embeddings 0 -> 1                    (Bilge'nin ayrılmış token'ları eğitilmemiş)
  epochs 1 -> 2                                (Kev'in kendi 9B tarifi 2 tur)
"""
import argparse
import glob
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

KUMANDA_SURUM = "1.1"

# =============================================================================================
# 1. AYARLAR  (ortam değişkenleri yalnızca yerel deneme içindir; Colab'da varsayılanlar geçerli)
# =============================================================================================
SURUCU = os.environ.get("BILGE_SURUCU", "/content/drive/MyDrive")
KOK = os.environ.get("BILGE_KOK", f"{SURUCU}/bilge_kev")                      # kanıt izi + deney çıktıları
TABAN_DRIVE = os.environ.get("BILGE_TABAN", f"{KOK}/taban/Bilge-9B-base")     # PC'den yüklenen model klasörü
TABAN_HUB = "BILGEM-AI/Bilge-9B-base"
TABAN_HUB_SURUM = "80a1afc"                 # indirme anındaki Hugging Face commit'i (Files sekmesi)
YEREL = os.environ.get("BILGE_YEREL", "/content/bilge")                       # Colab yerel diski (hızlı, geçici)
TABAN_YEREL = f"{YEREL}/Bilge-9B-base"
KEV = os.environ.get("BILGE_KEV", f"{YEREL}/kev")
KEV_PY = f"{KEV}/.venv/bin/python"
KEV_DEPO = "https://github.com/jaredpalmer/kev.git"
KEV_SURUM = "3e1cd3bb588a388a06827443380befece23e68c7"   # Algebra'nın sabitlediği Kev sürümü (kev_ref_3e1cd3bb)
PANEL_DEPO = "https://github.com/drumutbsby/sunum.git"
PANEL_DAL = "claude/vibrant-einstein-klf5sy"
PANEL = os.environ.get("BILGE_PANEL", f"{YEREL}/sunum")
VERI = f"{YEREL}/veri_panel"
CIHAZ = os.environ.get("BILGE_CIHAZ", "cuda")
DTYPE = "bf16" if CIHAZ == "cuda" else "fp32"
OLCUM_LIMIT = int(os.environ.get("BILGE_OLCUM_LIMIT", "0"))     # 0 = tüm satırlar
AZAMI_ADIM = int(os.environ.get("BILGE_AZAMI_ADIM", "0"))       # 0 = tam eğitim (yalnızca yerel deneme için)
ON_UCUS_ADIM = 24
OLCUM_KUMELERI = ["dev", "gel", "gel2", "arkadas", "train_gorulmemis"]

# Algebra V1.1 training_config.json ile aynı; sapmalar yorumda
TARIF = {
    "epochs": 2,                 # V1.1: 1
    "lr": 5e-5, "lora": 16, "accum": 8, "batch": 1,
    "dtype": DTYPE, "weights_dtype": DTYPE, "checkpointing": 1,
    "head_dim": 256, "lora_targets": "all",
    "p_none": 0.1, "p_none_distract": 0.12, "p_distract": 0.15, "p_none_pair": 0.25,
    "max_state": 1024,
    "special_embeddings": 1,     # V1.1: 0 (Bilge için gerekli)
    "seed": 42,
}

# =============================================================================================
# 2. DENEYLER  — yeni deney = listeye yeni kayıt EKLE, aynı Colab hücresini yeniden çalıştır.
#    ad    : benzersiz, değişmez (klasör adı). Bitmiş bir deneyin kaydını DEĞİŞTİRME; yenisini ekle.
#    veri  : Drive'a göre Kev veri klasörü (içinde train.jsonl) ya da "panel" (sunum deposunun eğitim dilimi)
#    tarif : TARIF üzerine yazılacak değerler
#    asama : çalışacak aşamalar (varsayılan: hepsi)
#    not   : neden yapıldığı — NOTLAR.md'ye ve KANIT.json'a aynen yazılır
# =============================================================================================
DENEYLER = [
    {"ad": "D01_kevv5_e2_s42", "veri": "tkm/kev_v5", "tarif": {"seed": 42},
     "not": "İlk koşu: Algebra V1.1 ile aynı veri (kev_v5) ve aynı tarif; sapmalar yalnızca ayraç token'ları, "
            "special_embeddings=1 ve 2 tur. Amaç: Bilge-9B'nin panel kümelerinde Algebra V1.1'e göre yeri."},
    # --- yeni deneyleri bu satırın ALTINA ekle -------------------------------------------------
    # {"ad": "D02_kevv5_e2_s43", "veri": "tkm/kev_v5", "tarif": {"seed": 43}, "not": "Tohum gürültüsü ölçümü (2/3)."},
    # {"ad": "D03_kevv5_e2_s44", "veri": "tkm/kev_v5", "tarif": {"seed": 44}, "not": "Tohum gürültüsü ölçümü (3/3)."},
]
ASAMALAR = ["veri", "on_ucus", "egitim", "olcum"]

# =============================================================================================
# 3. KANIT İZİ
# =============================================================================================
BU_DOSYA = Path(__file__).resolve()


def simdi():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_dosya(yol, parca=1 << 24):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        while blok := f.read(parca):
            h.update(blok)
    return h.hexdigest()


KOD_SHA = sha256_dosya(BU_DOSYA)


def json_yaz(yol, veri):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    gecici = f"{yol}.yaziliyor"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(gecici, yol)


def json_oku(yol, yoksa=None):
    try:
        with open(yol, encoding="utf-8-sig") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return yoksa


def kod_anlik():
    """Çalıştırılan dosyanın birebir kopyasını KAYIT/kod altına koyar (aynı içerik bir kez saklanır)."""
    hedef_dizin = Path(KOK, "KAYIT", "kod")
    hedef_dizin.mkdir(parents=True, exist_ok=True)
    if not list(hedef_dizin.glob(f"*_{KOD_SHA[:12]}_bilge_kumanda.py")):
        hedef = hedef_dizin / f"{simdi().replace(':', '')}_{KOD_SHA[:12]}_bilge_kumanda.py"
        shutil.copyfile(BU_DOSYA, hedef)
        print("kod anlık kopyası:", hedef, flush=True)


def kayit(asama, durum, deney=None, **bilgi):
    """defter.jsonl'e bir satır ve NOTLAR.md'ye bir paragraf ekler. durum: basladi | bitti | atlandi | HATA"""
    olay = {"zaman": simdi(), "deney": deney, "asama": asama, "durum": durum, "kod_sha256": KOD_SHA,
            "kumanda_surum": KUMANDA_SURUM, **bilgi}
    Path(KOK, "KAYIT").mkdir(parents=True, exist_ok=True)
    with open(Path(KOK, "KAYIT", "defter.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(olay, ensure_ascii=False) + "\n")
    ek = "; ".join(f"{k}: {v}" for k, v in bilgi.items() if not isinstance(v, (dict, list)))
    with open(Path(KOK, "KAYIT", "NOTLAR.md"), "a", encoding="utf-8") as f:
        f.write(f"- `{olay['zaman']}` **{deney or 'ortam'} / {asama}** — {durum}" + (f" — {ek}" if ek else "") + f" _(kod {KOD_SHA[:12]})_\n")
    print(f"[kayıt] {deney or 'ortam'} / {asama}: {durum}" + (f" | {ek}" if ek else ""), flush=True)


def calistir(komut, cwd=None, gunluk=None, env=None):
    """Komutu çalıştırır, çıktıyı satır satır gösterir (ve istenirse Drive günlüğüne ekler); hata kodunda durur."""
    goster = komut if isinstance(komut, str) else " ".join(map(str, komut))
    print("$", goster, flush=True)
    dosya = None
    if gunluk:
        Path(gunluk).parent.mkdir(parents=True, exist_ok=True)
        dosya = open(gunluk, "a", encoding="utf-8")
        dosya.write(f"\n===== {simdi()} $ {goster}\n")
    surec = subprocess.Popen(komut, shell=isinstance(komut, str), cwd=cwd, env={**os.environ, **(env or {})},
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, errors="replace")
    for satir in surec.stdout:
        print(satir, end="", flush=True)
        if dosya:
            dosya.write(satir)
            dosya.flush()
    if dosya:
        dosya.close()
    if surec.wait() != 0:
        raise RuntimeError(f"komut {surec.returncode} koduyla bitti: {goster[:200]}")


def cikti_al(komut, cwd=None):
    return subprocess.run(komut, shell=isinstance(komut, str), cwd=cwd, capture_output=True, text=True, errors="replace").stdout.strip()


def alt_json(*arg):
    """Bu dosyanın bir alt komutunu Kev ortamında çalıştırır; son çıktı satırını JSON olarak döndürür."""
    s = subprocess.run([KEV_PY, str(BU_DOSYA), *arg], cwd=KEV, capture_output=True, text=True, errors="replace")
    if s.returncode != 0 or not s.stdout.strip():
        raise RuntimeError(f"alt komut {arg[0]} başarısız ({s.returncode}):\n{s.stdout[-1500:]}\n{s.stderr[-3000:]}")
    return json.loads(s.stdout.strip().splitlines()[-1])


# =============================================================================================
# 4. KEV–BİLGE YAMASI
#    Kev beş Qwen özel token'ını ayraç olarak kullanır; Bilge sözlüğünde bunlar yoktur.
#    Sıra Kev'deki sırayla aynı: <state>, <q>, <opt>, </opt>, <decide>
# =============================================================================================
BILGE_AYRAC = [f"<|bilge_reserved_special_token_{i}|>" for i in (2, 3, 4, 5, 6)]
_SPECIAL_SATIR = re.compile(r"^SPECIAL = \[.*\]$", re.M)


def yama_uygula():
    yol = Path(KEV, "kev", "model.py")
    kaynak = yol.read_text(encoding="utf-8")
    yeni = "SPECIAL = " + repr(BILGE_AYRAC)
    if yeni in kaynak:
        return
    bulunan = _SPECIAL_SATIR.findall(kaynak)
    if len(bulunan) != 1:
        raise SystemExit(f"{yol}: 'SPECIAL = [...]' satırı {len(bulunan)} kez bulundu (1 bekleniyordu); Kev sürümü değişmiş")
    yol.write_text(_SPECIAL_SATIR.sub(lambda _: yeni, kaynak), encoding="utf-8")
    print("yama uygulandı:", yol, flush=True)


def alt_yama_dogrula(a):
    """[Kev ortamında çalışır] Beş ayracın tokenizer'da ayrı, tek parça ve bilinen kimlikler olduğunu denetler."""
    from transformers import AutoTokenizer
    from kev.model import SPECIAL

    assert SPECIAL == BILGE_AYRAC, f"Kev yamasız: {SPECIAL}"
    tok = AutoTokenizer.from_pretrained(a.taban)
    kimlik = [tok.convert_tokens_to_ids(t) for t in BILGE_AYRAC]
    if any(k is None or k == tok.unk_token_id for k in kimlik) or len(set(kimlik)) != 5:
        raise SystemExit(f"HATA: ayraç token'ları tokenizer'da yok ya da çakışıyor: {kimlik}")
    for t, k in zip(BILGE_AYRAC, kimlik):
        if tok(t, add_special_tokens=False).input_ids != [k]:
            raise SystemExit(f"HATA: {t} tek token olarak ayrışmıyor")
    if set(tok("Kayıt no: FAT-96241; tutar 1.577.352,27 TL", add_special_tokens=False).input_ids) & set(kimlik):
        raise SystemExit("HATA: düz metin ayraç kimliği üretiyor")
    print(json.dumps({"ayrac_kimlikleri": dict(zip(BILGE_AYRAC, kimlik)), "sozluk": len(tok)}, ensure_ascii=False))


# =============================================================================================
# 5. PANEL VERİSİ -> KEV BİÇİMİ   (sunum deposu, docs/tkm_full/*.json; 112.328 satır)
# =============================================================================================
PANEL_SISTEMLER = ("jev", "clef", "v10", "v11", "tkme")


def panel_satir(satir_id, r, durumlar):
    q, tip = r["q"], r["q"]["type"]
    soru = {"type": tip, "instructions": q.get("instructions")}
    if tip == "noul":
        if r["a"] not in ("evet", "hayır"):
            raise ValueError(f"{satir_id}: noul altın etiketi beklenmedik: {r['a']!r}")
        if q.get("criteria"):
            soru["criteria"] = q["criteria"]
        soru["label"] = r["a"] == "evet"
    elif tip == "score":
        soru["criteria"], soru["label"] = q["criteria"], int(r["a"])
        if not 0 <= soru["label"] < len(q["criteria"]):
            raise ValueError(f"{satir_id}: puan etiketi düzey sayısının dışında")
    elif tip == "choice":
        soru["criteria"], soru["label"] = q["criteria"], r["a"]
        if r["a"] not in q["criteria"]:
            raise ValueError(f"{satir_id}: altın seçenek ölçütlerde yok")
    else:
        raise ValueError(f"{satir_id}: bilinmeyen soru tipi {tip!r}")
    kume, arketip, tuzak, dil, bant, _ = r["m"]
    panel = {s: r["s"][s]["d"] for s in PANEL_SISTEMLER if s in r.get("s", {})}
    return kume, {"state": durumlar[r["st"]], "questions": {"q": soru},
                  "_meta": {"id": satir_id, "group_id": r["st"], "kume": kume, "arketip": arketip, "tuzak": tuzak,
                            "dil": dil, "bant": bant, "tip": tip, "panel": panel}}


def panel_cevir(girdi, cikis):
    """Test kümeleri + (yedek) eğitim dilimi. Durum metni bir test kümesiyle ortak olan satır eğitime alınmaz."""
    dosyalar = sorted(glob.glob(str(Path(girdi) / "*.json")))
    if not dosyalar:
        raise SystemExit(f"{girdi}: panel parça dosyası bulunamadı")
    Path(cikis).mkdir(parents=True, exist_ok=True)
    yazici, sayac, egitim, test_durumlari = {}, Counter(), [], set()

    def yaz(ad, k):
        if ad not in yazici:
            yazici[ad] = open(Path(cikis) / f"{ad}.jsonl", "w", encoding="utf-8")
        yazici[ad].write(json.dumps(k, ensure_ascii=False) + "\n")
        sayac[ad] += 1

    for yol in dosyalar:
        with open(yol, encoding="utf-8") as f:
            parca = json.load(f)
        for satir_id in sorted(parca["rows"]):
            kume, k = panel_satir(satir_id, parca["rows"][satir_id], parca["states"])
            if kume == "train":   # v11 ölçülmüşse Algebra V1.1 bu satırı eğitimde görmemiştir
                kume = "train_gorulmemis" if "v11" in k["_meta"]["panel"] else "train_egitim"
            if kume == "train_egitim":
                egitim.append(k)
            else:
                test_durumlari.add(k["_meta"]["group_id"])
                yaz(kume, k)
    for k in egitim:
        if k["_meta"]["group_id"] not in test_durumlari:
            yaz("train_egitim", k)
    for f in yazici.values():
        f.close()
    return dict(sayac)


# =============================================================================================
# 6. ÖLÇÜM  (Kev ortamında çalışan alt komutlar: _tahmin, _ozet, _veri_sina)
# =============================================================================================
SISTEM_AD = {"v11": "Algebra V1.1", "v10": "TKM-27B v1.0", "jev": "Jev 1.13", "clef": "Clef", "tkme": "TKM-E"}


def altin_anahtar(soru):
    if soru["type"] == "choice":
        return soru["label"]
    if soru["type"] == "noul":
        return "true" if soru["label"] else "false"
    return str(int(soru["label"]))


def alt_veri_sina(a):
    """[Kev ortamında] Eğitim dosyasını Kev'in kendi okuyucusuyla sınar; sayıları JSON olarak basar."""
    from kev.data import load_records, materialize

    r = load_records(a.dosya)
    for x in r[:500]:
        materialize(x)
    print(json.dumps({"kayit": len(r), "soru": sum(len(x["questions"]) for x in r),
                      "tip": dict(Counter(q["type"] for x in r for q in x["questions"].values()))}, ensure_ascii=False))


def alt_tahmin(a):
    """[Kev ortamında] Her satır için ham logitleri yazar; kesilirse kaldığı yerden sürer."""
    import torch
    from kev.checkpoint import LoadOptions
    from kev.data import load_records
    from kev.model import ContextOverflow
    from kev.predictors import LocalPredictor
    from kev.suite import SERVING_CONTEXT

    dtype = {"bf16": torch.bfloat16, "fp32": torch.float32}[a.dtype]
    tahminci = LocalPredictor(a.run, a.device, opts=LoadOptions(dtype=dtype, temperature=1.0), context=SERVING_CONTEXT)
    Path(a.cikis).mkdir(parents=True, exist_ok=True)
    for veri in a.veri:
        ad = Path(veri).stem
        hedef = Path(a.cikis) / f"tahmin_{ad}.jsonl"
        yapilan = set()
        if hedef.exists():
            with open(hedef, encoding="utf-8") as f:
                for s in f:
                    try:
                        yapilan.add(json.loads(s)["id"])
                    except (json.JSONDecodeError, KeyError):
                        pass   # kesinti anında yarım kalmış son satır
        kayitlar = load_records(veri)
        if a.limit:
            kayitlar = kayitlar[: a.limit]
        bekleyen = [k for k in kayitlar if k["_meta"]["id"] not in yapilan]
        print(f"[{ad}] {len(kayitlar)} satır, {len(yapilan)} hazır, {len(bekleyen)} ölçülecek", flush=True)
        t0, red = time.time(), 0
        yarim = False
        if hedef.exists() and hedef.stat().st_size:
            with open(hedef, "rb") as f:
                f.seek(-1, os.SEEK_END)
                yarim = f.read(1) != b"\n"
        with open(hedef, "a", encoding="utf-8") as out:
            if yarim:
                out.write("\n")   # kesintide yarım kalan satırı kapat; özet bozuk satırı atlar
            for i, k in enumerate(bekleyen, 1):
                meta, soru = k["_meta"], k["questions"]["q"]
                satir = {"id": meta["id"], "grup": meta.get("group_id", meta["id"]), "tip": soru["type"], "altin": altin_anahtar(soru),
                         **{x: meta.get(x) for x in ("kume", "arketip", "tuzak", "dil", "bant")}, "panel": meta.get("panel", {})}
                try:
                    c = tahminci(k)
                    satir["logit"], satir["token"] = c["logits"]["q"], c["input_tokens"]
                except ContextOverflow as hata:
                    satir["red"] = str(hata)[:200]
                    red += 1
                out.write(json.dumps(satir, ensure_ascii=False) + "\n")
                if i % 200 == 0 or i == len(bekleyen):
                    out.flush()
                    hiz = i / (time.time() - t0)
                    print(f"[{ad}] {i}/{len(bekleyen)}  {hiz:.1f} satır/sn  kalan ~{(len(bekleyen) - i) / max(hiz, 1e-9) / 60:.0f} dk  red {red}", flush=True)


def softmax(logit, T=1.0):
    anahtar = list(logit)
    z = [logit[k] / T for k in anahtar]
    m = max(z)
    e = [math.exp(v - m) for v in z]
    s = sum(e)
    return {k: v / s for k, v in zip(anahtar, e)}


def nll(satirlar, T):
    return -sum(math.log(max(softmax(r["logit"], T)[r["altin"]], 1e-12)) for r in satirlar) / max(len(satirlar), 1)


def sicaklik_uydur(satirlar):
    """Tek parametre (T) için log-ölçekte altın oran araması; NLL'yi en aza indirir."""
    if len(satirlar) < 50:
        return 1.0
    lo, hi, phi = math.log(0.2), math.log(8.0), (math.sqrt(5) - 1) / 2
    c, d = hi - phi * (hi - lo), lo + phi * (hi - lo)
    fc, fd = nll(satirlar, math.exp(c)), nll(satirlar, math.exp(d))
    for _ in range(40):
        if fc < fd:
            hi, d, fd = d, c, fc
            c = hi - phi * (hi - lo)
            fc = nll(satirlar, math.exp(c))
        else:
            lo, c, fc = c, d, fd
            d = lo + phi * (hi - lo)
            fd = nll(satirlar, math.exp(d))
    return round(math.exp((lo + hi) / 2), 4)


def olcutler(satirlar, T):
    """Doğruluk, Brier (çok sınıflı) ve 10 kutulu ECE. Reddedilen satır yanlış sayılır."""
    n = len(satirlar)
    dogru = brier = 0.0
    kutu = [[0, 0.0, 0.0] for _ in range(10)]
    for r in satirlar:
        if "logit" not in r:
            brier += 1.0
            continue
        p = softmax(r["logit"], T[r["tip"]])
        tk = max(p, key=p.get)
        d = tk == r["altin"]
        dogru += d
        brier += sum((v - (k == r["altin"])) ** 2 for k, v in p.items())
        b = min(int(p[tk] * 10), 9)
        kutu[b][0] += 1
        kutu[b][1] += p[tk]
        kutu[b][2] += d
    ece = sum(abs(s / c - d / c) * c for c, s, d in kutu if c) / n
    return {"n": n, "dogruluk": round(100 * dogru / n, 2), "brier": round(brier / n, 4), "ece": round(100 * ece, 2)}


def isabet(r):
    return int("logit" in r and max(r["logit"], key=r["logit"].get) == r["altin"])


def mcnemar_p(b, c):
    """Tam (binom) iki yönlü McNemar p değeri; b, c = uyumsuz çift sayıları."""
    n = b + c
    if n == 0:
        return 1.0
    log_p = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) - n * math.log(2) for i in range(min(b, c) + 1)]
    return min(1.0, 2 * sum(math.exp(v) for v in log_p))


def esli(satirlar, sistem, tohum=0, tekrar=2000):
    """Aynı satırlarda Bilge − sistem doğruluk farkı, durum-kümeli bootstrap GA95 ve McNemar p."""
    ortak = [(isabet(r), r["panel"][sistem], r["grup"]) for r in satirlar if r.get("panel", {}).get(sistem) in (0, 1)]
    if not ortak:
        return None
    b = sum(1 for x, y, _ in ortak if x and not y)
    c = sum(1 for x, y, _ in ortak if y and not x)
    gruplar = defaultdict(lambda: [0, 0])
    for x, y, g in ortak:
        gruplar[g][0] += x - y
        gruplar[g][1] += 1
    g, rng, farklar = list(gruplar.values()), random.Random(tohum), []
    for _ in range(tekrar):
        ornek = rng.choices(g, k=len(g))
        farklar.append(100 * sum(d for d, _ in ornek) / max(sum(n for _, n in ornek), 1))
    farklar.sort()
    return {"sistem": SISTEM_AD.get(sistem, sistem), "n": len(ortak), "bilge": round(100 * sum(x for x, _, _ in ortak) / len(ortak), 2),
            "diger": round(100 * sum(y for _, y, _ in ortak) / len(ortak), 2), "fark": round(100 * (b - c) / len(ortak), 2),
            "ga95": [round(farklar[int(0.025 * tekrar)], 2), round(farklar[int(0.975 * tekrar) - 1], 2)],
            "bilge_kazandi": b, "diger_kazandi": c, "mcnemar_p": float(f"{mcnemar_p(b, c):.3g}")}


def alt_ozet(a):
    """Tahmin dosyalarından SONUC.json ve SONUC.md üretir (saf Python; her ortamda çalışır)."""
    dizin, kumeler = Path(a.cikis), {}
    for yol in sorted(dizin.glob("tahmin_*.jsonl")):
        with open(yol, encoding="utf-8") as f:
            satirlar = []
            for s in f:
                try:
                    satirlar.append(json.loads(s)) if s.strip() else None
                except json.JSONDecodeError:
                    pass   # kesintide yarım kalmış satır; _tahmin o satırı yeniden ölçmüştür
        if satirlar:
            kumeler[yol.stem.removeprefix("tahmin_")] = satirlar
    if not kumeler:
        raise SystemExit(f"{dizin}: tahmin_*.jsonl yok")
    kaynak = [r for r in kumeler.get(a.sicaklik_kumesi, []) if "logit" in r]
    T = {tip: sicaklik_uydur([r for r in kaynak if r["tip"] == tip]) for tip in ("choice", "noul", "score")}
    sonuc = {"baslik": a.baslik, "sicaklik": T, "sicaklik_kumesi": a.sicaklik_kumesi if kaynak else None, "kume": {}, "esli": {}, "kirilim": {}}
    md = [f"# {a.baslik} — panel ölçümü", "", f"Üretim: {simdi()} · kod {KOD_SHA[:12]}", "",
          f"Tip başına sıcaklık ({a.sicaklik_kumesi} kümesinde uyduruldu): `{T}`", "",
          "| Küme | n | Doğruluk % | Brier | ECE % | Red |", "|---|---|---|---|---|---|"]
    for ad, satirlar in kumeler.items():
        o = olcutler(satirlar, T)
        o["red"] = sum(1 for r in satirlar if "logit" not in r)
        sonuc["kume"][ad] = o
        md.append(f"| {ad} | {o['n']} | {o['dogruluk']} | {o['brier']} | {o['ece']} | {o['red']} |")
    md += ["", "## Eşli kıyas (aynı satırlar)", "",
           "| Küme | Karşı sistem | n | Bilge % | Diğer % | Fark | GA95 | Bilge+ / Diğer+ | McNemar p |", "|---|---|---|---|---|---|---|---|---|"]
    for ad, satirlar in kumeler.items():
        sonuc["esli"][ad] = [e for s in ("v11", "jev", "clef", "v10") if (e := esli(satirlar, s))]
        for e in sonuc["esli"][ad]:
            md.append(f"| {ad} | {e['sistem']} | {e['n']} | {e['bilge']} | {e['diger']} | {e['fark']:+} | [{e['ga95'][0]:+}, {e['ga95'][1]:+}] "
                      f"| {e['bilge_kazandi']} / {e['diger_kazandi']} | {e['mcnemar_p']} |")
    for ad, satirlar in kumeler.items():
        sonuc["kirilim"][ad] = {}
        for alan in ("tip", "dil", "bant", "tuzak", "arketip"):
            grup = defaultdict(list)
            for r in satirlar:
                grup[r.get(alan)].append(r)
            tablo = {}
            for deger, rs in grup.items():
                v11 = [r["panel"]["v11"] for r in rs if r.get("panel", {}).get("v11") in (0, 1)]
                tablo[str(deger)] = {"n": len(rs), "bilge": round(100 * sum(map(isabet, rs)) / len(rs), 2),
                                     "algebra_v11": round(100 * sum(v11) / len(v11), 2) if v11 else None}
            sonuc["kirilim"][ad][alan] = tablo
        zayif = sorted((v["bilge"], k, v["n"], v["algebra_v11"]) for k, v in sonuc["kirilim"][ad]["arketip"].items() if v["n"] >= 30)[:8]
        md += ["", f"## {ad}: tip / dil ve en zayıf arketipler", "", "| Alan | Değer | n | Bilge % | Algebra V1.1 % |", "|---|---|---|---|---|"]
        for alan in ("tip", "dil"):
            for k, v in sorted(sonuc["kirilim"][ad][alan].items()):
                md.append(f"| {alan} | {k} | {v['n']} | {v['bilge']} | {v['algebra_v11']} |")
        for bilge, k, n, alg in zayif:
            md.append(f"| arketip | {k} | {n} | {bilge} | {alg} |")
    json_yaz(dizin / "SONUC.json", sonuc)
    (dizin / "SONUC.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), flush=True)


# =============================================================================================
# 7. ORTAM HAZIRLIĞI  (her çalıştırmada; hazır olan atlanır)
# =============================================================================================
MODEL_DOSYALARI = ("config.json", "tokenizer.json", "tokenizer_config.json")


def model_tam(dizin):
    d = Path(dizin)
    return all((d / f).exists() for f in MODEL_DOSYALARI) and any(d.glob("*.safetensors"))


def klasor_kopyala(kaynak, hedef, parca=1 << 26):
    """Klasörün dosyalarını ilerleme göstererek kopyalar (Drive'dan 18 GB'lik ağırlık dosyası için)."""
    os.makedirs(hedef, exist_ok=True)
    for yol in sorted(Path(kaynak).iterdir()):
        if not yol.is_file():
            continue
        boyut, yazilan, t0, son = yol.stat().st_size, 0, time.time(), 0.0
        with open(yol, "rb") as g, open(Path(hedef, yol.name + ".kopyalaniyor"), "wb") as c:
            while blok := g.read(parca):
                c.write(blok)
                yazilan += len(blok)
                if boyut > parca and time.time() - son > 20:
                    son = time.time()
                    print(f"  {yol.name}: {yazilan / 2**30:.1f} / {boyut / 2**30:.1f} GB  ({yazilan / 2**20 / max(son - t0, 1e-9):.0f} MB/sn)", flush=True)
        os.replace(Path(hedef, yol.name + ".kopyalaniyor"), Path(hedef, yol.name))


def ortam_hazirla():
    t0 = time.time()
    for d in (KOK, f"{KOK}/KAYIT/ortam", f"{KOK}/deneyler", YEREL):
        os.makedirs(d, exist_ok=True)
    kod_anlik()
    ortam = {"zaman": simdi(), "kumanda_surum": KUMANDA_SURUM, "kod_sha256": KOD_SHA, "cihaz": CIHAZ, "python": sys.version.split()[0]}

    # --- GPU
    if CIHAZ == "cuda":
        gpu = cikti_al("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
        if not gpu:
            raise SystemExit("GPU yok: Colab'da Çalışma zamanı > Çalışma zamanı türünü değiştir > A100 ya da H100 seçin")
        gb = int(gpu.split(",")[1].strip().split()[0]) / 1024
        if gb < 38:
            raise SystemExit(f"GPU belleği {gb:.0f} GB: Bilge-9B bf16 eğitimi için A100 40 GB ya da üstü gerekir")
        ortam["gpu"] = gpu

    # --- Taban model: Drive -> yerel disk, bütünlük
    if not model_tam(TABAN_DRIVE):
        raise SystemExit(
            f"Taban model Drive'da yok ya da eksik: {TABAN_DRIVE}\n"
            f"Beklenen dosyalar: {', '.join(MODEL_DOSYALARI)}, model.safetensors (18,1 GB).\n"
            "PC'de indirdiğin dosyaları Drive'da 'bilge_kev/taban/Bilge-9B-base' klasörüne yükle (pc_yukle.ps1) ve yüklemenin bitmesini bekle.")
    if not model_tam(TABAN_YEREL):
        print("taban model yerel diske kopyalanıyor (18 GB; birkaç dakika)...", flush=True)
        klasor_kopyala(TABAN_DRIVE, TABAN_YEREL)
    cfg = json_oku(f"{TABAN_YEREL}/config.json", {})
    if cfg.get("model_type") != "qwen3" or set(cfg.get("layer_types") or ["full_attention"]) != {"full_attention"}:
        raise SystemExit(f"beklenmeyen mimari {cfg.get('model_type')}: Kev'in paketli yolu yalnızca tam dikkatli Qwen3 için denendi")
    taban_kayit = json_oku(f"{KOK}/KAYIT/ortam/taban_model.json", {})
    dosyalar = {}
    for yol in sorted(Path(TABAN_YEREL).iterdir()):
        if yol.is_file():
            eski = taban_kayit.get("dosyalar", {}).get(yol.name, {})
            boyut = yol.stat().st_size
            dosyalar[yol.name] = eski if eski.get("boyut") == boyut and eski.get("sha256") else {"boyut": boyut, "sha256": sha256_dosya(yol)}
    # PC'de indirme anında alınan sha256'larla karşılaştır (pc_yukle.ps1 yazdıysa): Drive'a yükleme bozulmamış mı?
    pc = json_oku(f"{KOK}/KAYIT/pc/yukleme_son.json")
    if pc:
        for ad, beklenen in pc.get("dosyalar", {}).items():
            if ad in dosyalar and dosyalar[ad]["sha256"].lower() != str(beklenen.get("sha256", "")).lower():
                raise SystemExit(f"{ad}: Colab'daki sha256, PC'de indirilen dosyanınkiyle uyuşmuyor; Drive yüklemesi bozuk ya da yarım")
        print("taban model sha256'ları PC kaydıyla uyumlu", flush=True)
    taban = {"hub": TABAN_HUB, "hub_surum": TABAN_HUB_SURUM, "drive_yolu": TABAN_DRIVE, "pc_kaydiyla_dogrulandi": bool(pc), "dosyalar": dosyalar,
             "mimari": {k: cfg.get(k) for k in ("model_type", "num_hidden_layers", "hidden_size", "vocab_size", "max_position_embeddings")}}
    json_yaz(f"{KOK}/KAYIT/ortam/taban_model.json", taban)
    agirlik = next((v for k, v in dosyalar.items() if k.endswith(".safetensors")), {})
    ortam["taban_agirlik_sha256"] = agirlik.get("sha256")

    # --- Kev: sabit sürüm + ayrı Python ortamı + yama
    if not Path(KEV, ".git").exists():
        calistir(["git", "clone", "-q", KEV_DEPO, KEV])
    if cikti_al(["git", "-C", KEV, "rev-parse", "HEAD"]) != KEV_SURUM:
        calistir(f"git -C {KEV} fetch -q origin && git -C {KEV} checkout -q {KEV_SURUM}")
    if not Path(KEV_PY).exists():
        calistir("pip install -q uv && uv venv -q --python 3.12 .venv", cwd=KEV)
    if not Path(KEV, ".venv", ".kuruldu").exists():
        calistir(f"uv pip install -q --python {KEV_PY} -e .", cwd=KEV)
        Path(KEV, ".venv", ".kuruldu").write_text(simdi())
    yama_uygula()
    ayrac = alt_json("_yama_dogrula", "--taban", TABAN_YEREL)
    Path(KOK, "KAYIT", "ortam", "kev_yama.diff").write_text(cikti_al(["git", "-C", KEV, "diff"]) + "\n", encoding="utf-8")
    Path(KOK, "KAYIT", "ortam", "kev_paketler.txt").write_text(cikti_al(f"uv pip freeze --python {KEV_PY}") + "\n", encoding="utf-8")
    ortam.update(kev_depo=KEV_DEPO, kev_surum=KEV_SURUM, ayrac=ayrac,
                 surumler=cikti_al([KEV_PY, "-c", "import torch, transformers, peft; print('torch', torch.__version__, 'transformers', transformers.__version__, 'peft', peft.__version__)"]))

    # --- Panel test kümeleri
    if not Path(VERI, "gel2.jsonl").exists():
        if not Path(PANEL, "docs", "tkm_full").exists():
            calistir(["git", "clone", "-q", "--depth", "1", "-b", PANEL_DAL, PANEL_DEPO, PANEL])
        sayim = panel_cevir(Path(PANEL, "docs", "tkm_full"), VERI)
        json_yaz(f"{KOK}/KAYIT/ortam/panel_veri.json", {"depo": PANEL_DEPO, "dal": PANEL_DAL, "commit": cikti_al(["git", "-C", PANEL, "rev-parse", "HEAD"]),
                                                       "satir": sayim, "sha256": {k: sha256_dosya(f"{VERI}/{k}.jsonl") for k in sorted(sayim)}})
    json_yaz(f"{KOK}/KAYIT/ortam/ortam_{simdi().replace(':', '')}.json", ortam)
    kayit("ortam", "bitti", sure_sn=round(time.time() - t0), gpu=ortam.get("gpu", CIHAZ), kev=KEV_SURUM[:8],
          taban_sha256=(ortam["taban_agirlik_sha256"] or "")[:16], surumler=ortam["surumler"])


# =============================================================================================
# 8. DENEY AŞAMALARI
# =============================================================================================
def durum_ozeti(metin):
    if not isinstance(metin, str):
        metin = json.dumps(metin, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(" ".join(metin.casefold().split()).encode()).hexdigest()


class Deney:
    def __init__(self, tanim):
        self.tanim, self.ad = tanim, tanim["ad"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", self.ad):
            raise SystemExit(f"deney adı yalnızca harf, rakam, _ . - içerebilir: {self.ad!r}")
        self.tarif = {**TARIF, **tanim.get("tarif", {})}
        self.dizin = Path(KOK, "deneyler", self.ad)
        self.dizin.mkdir(parents=True, exist_ok=True)
        self.yerel = Path(YEREL, "deneyler", self.ad)
        self.egitim_verisi = str(Path(YEREL, "egitim_verisi", f"{self.ad}.jsonl"))
        self.durum = json_oku(self.dizin / "DURUM.json", {})
        # Kanıt: deney tanımı ilk çalıştırmada dondurulur; sonradan değişirse durur
        dondurulmus = json_oku(self.dizin / "TANIM.json")
        guncel = {"ad": self.ad, "veri": tanim["veri"], "tarif": self.tarif, "not": tanim.get("not", "")}
        if dondurulmus is None:
            json_yaz(self.dizin / "TANIM.json", {**guncel, "ilk_calisma": simdi(), "kod_sha256": KOD_SHA})
        elif {k: dondurulmus.get(k) for k in ("veri", "tarif")} != {k: guncel[k] for k in ("veri", "tarif")} and not AZAMI_ADIM:
            raise SystemExit(f"{self.ad}: veri/tarif ilk çalıştırmadakinden farklı. Bitmiş bir deneyi değiştirme; "
                             "DENEYLER listesine YENİ adla bir kayıt ekle.")

    def bitti(self, asama):
        return self.durum.get(asama, {}).get("durum") == "bitti"

    def isaretle(self, asama, **bilgi):
        self.durum[asama] = {"durum": "bitti", "zaman": simdi(), "kod_sha256": KOD_SHA, **bilgi}
        json_yaz(self.dizin / "DURUM.json", self.durum)
        kayit(asama, "bitti", self.ad, **bilgi)

    # ---- veri
    def veri(self):
        kaynak_ad = self.tanim["veri"]
        if kaynak_ad == "panel":
            kaynak_dosya = Path(VERI, "train_egitim.jsonl")
        else:
            kaynak = Path(SURUCU, kaynak_ad)
            if kaynak.is_file():
                kaynak = kaynak.parent
            if not (kaynak / "train.jsonl").exists():
                print(f"{kaynak}/train.jsonl yok; Drive'da '{kaynak.name}' aranıyor...", flush=True)
                adaylar = sorted(p.parent for p in Path(SURUCU).glob(f"**/{kaynak.name}/train.jsonl"))
                if not adaylar:
                    mevcut = sorted(str(p.parent) for p in Path(SURUCU).glob("tkm/kev_v*/train.jsonl"))
                    raise SystemExit(f"'{kaynak.name}/train.jsonl' Drive'da bulunamadı. tkm altındaki Kev kümeleri: {mevcut or 'yok'}. "
                                     "DENEYLER'de 'veri' alanını düzelt ya da \"panel\" yap.")
                kaynak = adaylar[0]
            kaynak_dosya = kaynak / "train.jsonl"
        os.makedirs(os.path.dirname(self.egitim_verisi), exist_ok=True)
        shutil.copyfile(kaynak_dosya, self.egitim_verisi)
        sha = sha256_dosya(self.egitim_verisi)
        bilgi = {"kaynak": str(kaynak_dosya), "sha256": sha}
        sha_dosya = Path(kaynak_dosya).parent / "SHA256"
        if kaynak_ad != "panel" and sha_dosya.exists():
            kayitli = [s.split()[0] for s in open(sha_dosya, encoding="utf-8") if s.strip() and s.split()[-1].lstrip("*").removeprefix("./") == "train.jsonl"]
            if kayitli and sha not in kayitli:
                raise SystemExit(f"train.jsonl bozuk: SHA256 dosyasındaki değer {kayitli} ile uyuşmuyor")
            bilgi["sha256_dosyasi"] = "uyumlu" if kayitli else "train.jsonl satırı yok"
        meta = json_oku(Path(kaynak_dosya).parent / "META.json")
        if meta is not None:
            json_yaz(self.dizin / "veri_META.json", meta)
        bilgi.update(alt_json("_veri_sina", "--dosya", self.egitim_verisi))
        # Eğitim durum metinleri test kümelerinde birebir geçiyor mu? (durdurmaz; sonuç yorumunda bilinmeli)
        egitim_durum = set()
        with open(self.egitim_verisi, encoding="utf-8") as f:
            for s in f:
                if s.strip():
                    egitim_durum.add(durum_ozeti(json.loads(s)["state"]))
        cakisma = {}
        for k in OLCUM_KUMELERI:
            with open(f"{VERI}/{k}.jsonl", encoding="utf-8") as f:
                satirlar = [json.loads(s) for s in f]
            cakisma[k] = {"ortak": sum(durum_ozeti(r["state"]) in egitim_durum for r in satirlar), "satir": len(satirlar)}
            if cakisma[k]["ortak"]:
                print(f"UYARI: {k} kümesinin {cakisma[k]['ortak']}/{len(satirlar)} satırının durum metni eğitim verisinde birebir geçiyor", flush=True)
        json_yaz(self.dizin / "veri_KANIT.json", {**bilgi, "farkli_durum": len(egitim_durum), "test_cakismasi": cakisma})
        self.isaretle("veri", kayit_sayisi=bilgi["kayit"], sha256=sha[:16], cakisan_kume=sum(1 for v in cakisma.values() if v["ortak"]))

    def veri_yerelde(self):
        if not Path(self.egitim_verisi).exists():   # yeni Colab oturumu: yerel kopya yok, Drive'dan yeniden al ve sha'yı doğrula
            beklenen = json_oku(self.dizin / "veri_KANIT.json", {})
            if not Path(beklenen.get("kaynak", "/yok")).exists():
                raise SystemExit(f"{self.ad}: eğitim verisi kaynağı artık yok: {beklenen.get('kaynak')}")
            os.makedirs(os.path.dirname(self.egitim_verisi), exist_ok=True)
            shutil.copyfile(beklenen["kaynak"], self.egitim_verisi)
            if sha256_dosya(self.egitim_verisi) != beklenen.get("sha256"):
                raise SystemExit(f"{self.ad}: eğitim verisi ilk çalıştırmadan beri değişmiş (sha256 farklı)")
        with open(self.egitim_verisi, encoding="utf-8") as f:
            return sum(1 for s in f if s.strip())

    def egitim_komutu(self, cikis, ek=()):
        k = [KEV_PY, "-u", "-m", "kev.train", "--base", TABAN_YEREL, "--data", self.egitim_verisi, "--out", str(cikis), "--device", CIHAZ]
        for ad, deger in self.tarif.items():
            k += [f"--{ad}", str(deger)]
        return k + list(ek)

    # ---- ön uçuş: birkaç adım eğitim + 40 satır ölçüm, süre tahmini
    def on_ucus(self):
        n = self.veri_yerelde()
        on = Path(YEREL, "on_ucus", self.ad)
        shutil.rmtree(on, ignore_errors=True)
        shutil.rmtree(f"{on}_olcum", ignore_errors=True)
        calistir(self.egitim_komutu(on, ["--max_steps", str(ON_UCUS_ADIM)]), cwd=KEV, gunluk=self.dizin / "gunluk_on_ucus.log")
        m = json_oku(on / "training_metrics.json", {})
        sn = m["wall_seconds"] / max(m["records_seen"], 1)
        saat = sn * n * self.tarif["epochs"] / 3600
        calistir([KEV_PY, str(BU_DOSYA), "_tahmin", "--run", str(on), "--veri", f"{VERI}/dev.jsonl", "--cikis", f"{on}_olcum",
                  "--limit", "40", "--dtype", DTYPE, "--device", CIHAZ], cwd=KEV, gunluk=self.dizin / "gunluk_on_ucus.log")
        print(f"\nTAM EĞİTİM TAHMİNİ: {saat:.1f} saat ({n} kayıt x {self.tarif['epochs']} tur; üst sınır)\n", flush=True)
        self.isaretle("on_ucus", sn_kayit=round(sn, 3), tahmini_saat=round(saat, 1), gpu_bellek_gb=round(m.get("peak_device_bytes", 0) / 2**30, 1))

    # ---- eğitim
    def egitim(self):
        self.veri_yerelde()
        hedef = self.dizin / "kontrol_noktasi"
        kosu = self.yerel / "kontrol_noktasi"
        shutil.rmtree(kosu, ignore_errors=True)
        kosu.parent.mkdir(parents=True, exist_ok=True)
        kayit("egitim", "basladi", self.ad, tarif=self.tarif)
        t0 = time.time()
        calistir(self.egitim_komutu(kosu, ["--max_steps", str(AZAMI_ADIM)] if AZAMI_ADIM else []), cwd=KEV, gunluk=self.dizin / "gunluk_egitim.log")
        shutil.rmtree(hedef, ignore_errors=True)
        shutil.copytree(kosu, hedef)
        m = json_oku(hedef / "training_metrics.json", {})
        kanit = {"deney": self.ad, "not": self.tanim.get("not", ""), "bitis": simdi(), "sure_saat": round((time.time() - t0) / 3600, 2),
                 "kod_sha256": KOD_SHA, "kev_surum": KEV_SURUM, "taban": json_oku(f"{KOK}/KAYIT/ortam/taban_model.json"),
                 "egitim_verisi": json_oku(self.dizin / "veri_KANIT.json"), "tarif": self.tarif,
                 "egitim_olcutleri": {k: m.get(k) for k in ("records_seen", "optimizer_steps", "wall_seconds", "peak_device_bytes", "grad_norm")},
                 "cikti_sha256": {p.name: sha256_dosya(p) for p in sorted(hedef.iterdir()) if p.is_file()}}
        json_yaz(self.dizin / "KANIT.json", kanit)
        self.isaretle("egitim", sure_saat=kanit["sure_saat"], adim=m.get("optimizer_steps"), kayit_goruldu=m.get("records_seen"),
                      adaptor_sha256=kanit["cikti_sha256"].get("adapter_model.safetensors", "")[:16])

    # ---- ölçüm
    def olcum(self):
        kosu = self.yerel / "kontrol_noktasi"
        if not (kosu / "head.pt").exists():   # yeni oturum: kontrol noktasını Drive'dan al ve sha'ları doğrula
            shutil.rmtree(kosu, ignore_errors=True)
            shutil.copytree(self.dizin / "kontrol_noktasi", kosu)
            beklenen = json_oku(self.dizin / "KANIT.json", {}).get("cikti_sha256", {})
            for ad in ("adapter_model.safetensors", "head.pt"):
                if beklenen.get(ad) and sha256_dosya(kosu / ad) != beklenen[ad]:
                    raise SystemExit(f"{self.ad}: {ad} eğitim sonundaki sha256 ile uyuşmuyor")
        cikis = self.dizin / "olcum"
        calistir([KEV_PY, str(BU_DOSYA), "_tahmin", "--run", str(kosu), "--cikis", str(cikis), "--dtype", DTYPE, "--device", CIHAZ,
                  "--limit", str(OLCUM_LIMIT), "--veri", *[f"{VERI}/{k}.jsonl" for k in OLCUM_KUMELERI]], cwd=KEV, gunluk=self.dizin / "gunluk_olcum.log")
        calistir([sys.executable, str(BU_DOSYA), "_ozet", "--cikis", str(cikis), "--baslik", f"Bilge-9B (Kev) · {self.ad}"])
        s = json_oku(cikis / "SONUC.json", {})
        # Dataiku webapp'i (Halk'ın Kararı arka ucu) sıcaklığı koşu klasöründeki bu dosyadan, "T_yeni" anahtarıyla okur
        if s.get("sicaklik_kumesi") and not OLCUM_LIMIT:
            json_yaz(self.dizin / "kontrol_noktasi" / "SICAKLIK_devT.json",
                     {"T_yeni": s["sicaklik"], "kume": s["sicaklik_kumesi"], "deney": self.ad, "zaman": simdi(), "kod_sha256": KOD_SHA})
        ozet = {k: v["dogruluk"] for k, v in s.get("kume", {}).items()}
        v11 = {k: next((e["fark"] for e in es if e["sistem"] == "Algebra V1.1"), None) for k, es in s.get("esli", {}).items()}
        self.isaretle("olcum", dogruluk=json.dumps(ozet, ensure_ascii=False), algebra_v11_farki=json.dumps(v11, ensure_ascii=False),
                      sonuc_sha256=sha256_dosya(cikis / "SONUC.json")[:16])


def kumanda():
    print(f"BİLGE KUMANDA {KUMANDA_SURUM} · kod {KOD_SHA[:12]} · {simdi()}\nkök: {KOK}\n", flush=True)
    adlar = [d["ad"] for d in DENEYLER]
    if len(set(adlar)) != len(adlar):
        raise SystemExit(f"deney adları benzersiz olmalı: {adlar}")
    ortam_hazirla()
    for tanim in DENEYLER:
        deney = Deney(tanim)
        for asama in tanim.get("asama", ASAMALAR):
            if deney.bitti(asama):
                print(f"[{deney.ad}] {asama}: zaten bitti, atlanıyor", flush=True)
                continue
            print(f"\n{'=' * 100}\n[{deney.ad}] {asama}\n{'=' * 100}", flush=True)
            try:
                getattr(deney, asama)()
            except BaseException as hata:
                kayit(asama, "HATA", deney.ad, hata=f"{type(hata).__name__}: {str(hata)[:300]}")
                raise
    print("\nTüm deneyler tamam. Özetler: " + ", ".join(f"{KOK}/deneyler/{a}/olcum/SONUC.md" for a in adlar), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1].startswith("_"):
        ap = argparse.ArgumentParser()
        alt = ap.add_subparsers(dest="komut", required=True)
        y = alt.add_parser("_yama_dogrula"); y.add_argument("--taban", required=True)
        v = alt.add_parser("_veri_sina"); v.add_argument("--dosya", required=True)
        t = alt.add_parser("_tahmin")
        t.add_argument("--run", required=True); t.add_argument("--veri", nargs="+", required=True); t.add_argument("--cikis", required=True)
        t.add_argument("--dtype", choices=["bf16", "fp32"], default="bf16"); t.add_argument("--device", default="cuda"); t.add_argument("--limit", type=int, default=0)
        o = alt.add_parser("_ozet")
        o.add_argument("--cikis", required=True); o.add_argument("--sicaklik_kumesi", default="dev"); o.add_argument("--baslik", default="Bilge-9B (Kev)")
        a = ap.parse_args()
        return {"_yama_dogrula": alt_yama_dogrula, "_veri_sina": alt_veri_sina, "_tahmin": alt_tahmin, "_ozet": alt_ozet}[a.komut](a)
    return kumanda()


if __name__ == "__main__":
    sys.exit(main())
