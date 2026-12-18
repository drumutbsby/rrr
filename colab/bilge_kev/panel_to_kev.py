"""TKM panel verisini (sunum deposu, docs/tkm_full/*.json) Kev'in JSONL biçimine çevirir.

Girdi : 256 parça dosya; her biri {"states": {kimlik: metin}, "rows": {id: {q, a, s, m, st}}}
Çıktı : <cikis>/gel2.jsonl, gel.jsonl, dev.jsonl, arkadas.jsonl,
        train_gorulmemis.jsonl  (Algebra V1.1'in görmediği 20.000 havuz satırı — ortak test)
        train_egitim.jsonl      (havuzun geri kalanı — yalnızca Drive'da kev_v5 yoksa eğitim için;
                                 durum metni test kümelerinden biriyle ortak olan satırlar ÇIKARILIR)

Her satır Kev'in beklediği biçimdedir (kev.data.load_records):
    {"state": ..., "questions": {"q": {"type", "instructions", "criteria", "label"}}, "_meta": {...}}
Etiketler: choice -> seçenek adı, noul -> true/false, score -> düzey sırası (0'dan).
"_meta.panel" diğer sistemlerin o satırdaki doğruluğunu (1/0) taşır; eşli kıyas bunu kullanır.
Eğitime girmez: Kev modele yalnızca state + type/instructions/criteria gönderir.

Kullanım: python panel_to_kev.py <sunum/docs/tkm_full> <cikis_dizini>
"""
import glob
import json
import sys
from collections import Counter
from pathlib import Path

SISTEMLER = ("jev", "clef", "v10", "v11", "tkme")


def cevir(satir_id, r, durumlar):
    q = r["q"]
    tip = q["type"]
    soru = {"type": tip, "instructions": q.get("instructions")}
    if tip == "noul":
        if r["a"] not in ("evet", "hayır"):
            raise ValueError(f"{satir_id}: noul altın etiketi beklenmedik: {r['a']!r}")
        if q.get("criteria"):
            soru["criteria"] = q["criteria"]
        soru["label"] = r["a"] == "evet"
    elif tip == "score":
        soru["criteria"] = q["criteria"]
        soru["label"] = int(r["a"])
        if not 0 <= soru["label"] < len(q["criteria"]):
            raise ValueError(f"{satir_id}: puan etiketi düzey sayısının dışında")
    elif tip == "choice":
        soru["criteria"] = q["criteria"]
        soru["label"] = r["a"]
        if r["a"] not in q["criteria"]:
            raise ValueError(f"{satir_id}: altın seçenek ölçütlerde yok")
    else:
        raise ValueError(f"{satir_id}: bilinmeyen soru tipi {tip!r}")
    kume, arketip, tuzak, dil, bant, _ = r["m"]
    panel = {s: r["s"][s]["d"] for s in SISTEMLER if s in r.get("s", {})}
    meta = {"id": satir_id, "group_id": r["st"], "kume": kume, "arketip": arketip, "tuzak": tuzak,
            "dil": dil, "bant": bant, "tip": tip, "panel": panel}
    return kume, {"state": durumlar[r["st"]], "questions": {"q": soru}, "_meta": meta}


def main(girdi, cikis):
    dosyalar = sorted(glob.glob(str(Path(girdi) / "*.json")))
    if not dosyalar:
        raise SystemExit(f"{girdi}: parça dosyası bulunamadı")
    Path(cikis).mkdir(parents=True, exist_ok=True)
    yazici, sayac = {}, Counter()

    def yaz(ad, kayit):
        if ad not in yazici:
            yazici[ad] = open(Path(cikis) / f"{ad}.jsonl", "w", encoding="utf-8")
        yazici[ad].write(json.dumps(kayit, ensure_ascii=False) + "\n")
        sayac[ad] += 1

    egitim, test_durumlari = [], set()
    for yol in dosyalar:
        with open(yol, encoding="utf-8") as f:
            parca = json.load(f)
        for satir_id in sorted(parca["rows"]):
            kume, kayit = cevir(satir_id, parca["rows"][satir_id], parca["states"])
            if kume == "train":
                # v11 ölçülmüşse Algebra V1.1 bu satırı eğitimde görmemiştir (panel notu: "20.000 görülmemiş örnek")
                kume = "train_gorulmemis" if "v11" in kayit["_meta"]["panel"] else "train_egitim"
            if kume == "train_egitim":
                egitim.append(kayit)
                continue
            test_durumlari.add(kayit["_meta"]["group_id"])
            yaz(kume, kayit)
    # Sızıntı önlemi: aynı durum metni bir test kümesinde de geçiyorsa (farklı soruyla bile) eğitime alınmaz.
    atilan = 0
    for kayit in egitim:
        if kayit["_meta"]["group_id"] in test_durumlari:
            atilan += 1
        else:
            yaz("train_egitim", kayit)
    print(f"train_egitim: durum metni test kümeleriyle ortak olan {atilan} satır çıkarıldı")
    for f in yazici.values():
        f.close()
    for ad in sorted(sayac):
        print(f"{ad:18s} {sayac[ad]:7d}")
    print(f"{'TOPLAM':18s} {sum(sayac.values()):7d}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
