"""Bilge-Kev kontrol noktasını panel kümelerinde ölçer ve Algebra / Jev / Clef ile eşli kıyaslar.

İki alt komut (Kev ortamının python'u ile çalıştırılır):

  tahmin  --run <kontrol_noktasi> --veri a.jsonl b.jsonl ... --cikis <dizin> [--dtype bf16] [--limit N]
          Her satır için ham logitleri <dizin>/tahmin_<ad>.jsonl dosyasına yazar. Kesilirse kaldığı
          yerden sürer (yazılmış id'ler atlanır).

  ozet    --cikis <dizin> [--sicaklik_kumesi dev]
          Tip başına sıcaklığı (choice / noul / score) seçilen kümede uydurur, sonra her küme için
          doğruluk, Brier, ECE; tip / dil / tuzak / arketip kırılımı; panelde ölçülmüş sistemlerle
          aynı satırlarda eşli McNemar (tam binom) ve durum-kümeli bootstrap GA95 üretir.
          Çıktı: <dizin>/SONUC.json ve <dizin>/SONUC.md

Doğruluk sıcaklıktan etkilenmez (argmax aynı kalır); sıcaklık yalnızca Brier / ECE'yi değiştirir.
"""
import argparse
import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

SISTEM_AD = {"v11": "Algebra V1.1", "v10": "TKM-27B v1.0", "jev": "Jev 1.13", "clef": "Clef", "tkme": "TKM-E"}


def altin_anahtar(soru):
    if soru["type"] == "choice":
        return soru["label"]
    if soru["type"] == "noul":
        return "true" if soru["label"] else "false"
    return str(int(soru["label"]))


# ----------------------------------------------------------------------------- tahmin
def tahmin(a):
    import torch
    from kev.checkpoint import LoadOptions
    from kev.data import load_records
    from kev.model import ContextOverflow
    from kev.predictors import LocalPredictor
    from kev.suite import SERVING_CONTEXT

    dtype = {"bf16": torch.bfloat16, "fp32": torch.float32}[a.dtype]
    # temperature=1.0 -> ham logit; sıcaklık özet adımında uygulanır
    tahminci = LocalPredictor(a.run, a.device, opts=LoadOptions(dtype=dtype, temperature=1.0), context=SERVING_CONTEXT)
    Path(a.cikis).mkdir(parents=True, exist_ok=True)
    for veri in a.veri:
        ad = Path(veri).stem
        hedef = Path(a.cikis) / f"tahmin_{ad}.jsonl"
        yapilan = set()
        if hedef.exists():
            with open(hedef, encoding="utf-8") as f:
                yapilan = {json.loads(s)["id"] for s in f if s.strip()}
        kayitlar = load_records(veri)   # Kev'in kendi okuyucusu: soru başına "src" alanını da doldurur
        if a.limit:
            kayitlar = kayitlar[: a.limit]
        bekleyen = [k for k in kayitlar if k["_meta"]["id"] not in yapilan]
        print(f"[{ad}] {len(kayitlar)} satır, {len(yapilan)} hazır, {len(bekleyen)} ölçülecek", flush=True)
        t0, reddedilen = time.time(), 0
        with open(hedef, "a", encoding="utf-8") as out:
            for i, k in enumerate(bekleyen, 1):
                meta = k["_meta"]
                soru = k["questions"]["q"]
                satir = {"id": meta["id"], "grup": meta.get("group_id", meta["id"]), "tip": soru["type"], "altin": altin_anahtar(soru),
                         **{x: meta.get(x) for x in ("kume", "arketip", "tuzak", "dil", "bant")}, "panel": meta.get("panel", {})}
                try:
                    c = tahminci(k)
                    satir["logit"] = c["logits"]["q"]
                    satir["token"] = c["input_tokens"]
                except ContextOverflow as hata:
                    satir["red"] = str(hata)[:200]
                    reddedilen += 1
                out.write(json.dumps(satir, ensure_ascii=False) + "\n")
                if i % 200 == 0 or i == len(bekleyen):
                    out.flush()
                    hiz = i / (time.time() - t0)
                    print(f"[{ad}] {i}/{len(bekleyen)}  {hiz:.1f} satır/sn  kalan ~{(len(bekleyen) - i) / max(hiz, 1e-9) / 60:.0f} dk  red {reddedilen}", flush=True)


# ----------------------------------------------------------------------------- özet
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
    """Doğruluk, Brier (çok sınıflı, toplam kare hata) ve 10 kutulu ECE. Reddedilen satır yanlış sayılır."""
    n = len(satirlar)
    if not n:
        return None
    dogru = brier = 0.0
    kutu = [[0, 0.0, 0.0] for _ in range(10)]
    for r in satirlar:
        if "logit" not in r:
            brier += 1.0
            continue
        p = softmax(r["logit"], T[r["tip"]])
        tahmin_k = max(p, key=p.get)
        d = tahmin_k == r["altin"]
        dogru += d
        brier += sum((v - (k == r["altin"])) ** 2 for k, v in p.items())
        b = min(int(p[tahmin_k] * 10), 9)
        kutu[b][0] += 1
        kutu[b][1] += p[tahmin_k]
        kutu[b][2] += d
    ece = sum(abs(s / c - d / c) * c for c, s, d in kutu if c) / n
    return {"n": n, "dogruluk": round(100 * dogru / n, 2), "brier": round(brier / n, 4), "ece": round(100 * ece, 2)}


def isabet(r):
    if "logit" not in r:
        return 0
    return int(max(r["logit"], key=r["logit"].get) == r["altin"])


def mcnemar_p(b, c):
    """Tam (binom) iki yönlü McNemar p değeri; b, c = uyumsuz çift sayıları."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    log_p = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) - n * math.log(2) for i in range(k + 1)]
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
    g = list(gruplar.values())
    rng = random.Random(tohum)
    farklar = []
    for _ in range(tekrar):
        ornek = rng.choices(g, k=len(g))
        farklar.append(100 * sum(d for d, _ in ornek) / max(sum(n for _, n in ornek), 1))
    farklar.sort()
    return {"sistem": SISTEM_AD.get(sistem, sistem), "n": len(ortak), "bilge": round(100 * sum(x for x, _, _ in ortak) / len(ortak), 2),
            "diger": round(100 * sum(y for _, y, _ in ortak) / len(ortak), 2), "fark": round(100 * (b - c) / len(ortak), 2),
            "ga95": [round(farklar[int(0.025 * tekrar)], 2), round(farklar[int(0.975 * tekrar) - 1], 2)],
            "bilge_kazandi": b, "diger_kazandi": c, "mcnemar_p": float(f"{mcnemar_p(b, c):.3g}")}


def ozet(a):
    dizin = Path(a.cikis)
    kumeler = {}
    for yol in sorted(dizin.glob("tahmin_*.jsonl")):
        with open(yol, encoding="utf-8") as f:
            kumeler[yol.stem.removeprefix("tahmin_")] = [json.loads(s) for s in f if s.strip()]
    if not kumeler:
        raise SystemExit(f"{dizin}: tahmin_*.jsonl yok; önce 'tahmin' çalıştırın")
    kaynak = [r for r in kumeler.get(a.sicaklik_kumesi, []) if "logit" in r]
    T = {tip: sicaklik_uydur([r for r in kaynak if r["tip"] == tip]) for tip in ("choice", "noul", "score")}
    sonuc = {"sicaklik": T, "sicaklik_kumesi": a.sicaklik_kumesi if kaynak else None, "kume": {}, "esli": {}, "kirilim": {}}
    md = ["# Bilge-9B (Kev) — panel ölçümü", "", f"Tip başına sıcaklık ({a.sicaklik_kumesi} kümesinde uyduruldu): `{T}`", "",
          "| Küme | n | Doğruluk % | Brier | ECE % | Red |", "|---|---|---|---|---|---|"]
    for ad, satirlar in kumeler.items():
        if not satirlar:
            continue
        o = olcutler(satirlar, T)
        o["red"] = sum(1 for r in satirlar if "logit" not in r)
        sonuc["kume"][ad] = o
        md.append(f"| {ad} | {o['n']} | {o['dogruluk']} | {o['brier']} | {o['ece']} | {o['red']} |")
    md += ["", "## Eşli kıyas (aynı satırlar)", "", "| Küme | Karşı sistem | n | Bilge % | Diğer % | Fark | GA95 | Bilge+ / Diğer+ | McNemar p |", "|---|---|---|---|---|---|---|---|---|"]
    kumeler = {ad: satirlar for ad, satirlar in kumeler.items() if satirlar}
    for ad, satirlar in kumeler.items():
        sonuc["esli"][ad] = [e for s in ("v11", "jev", "clef", "v10") if (e := esli(satirlar, s))]
        for e in sonuc["esli"][ad]:
            md.append(f"| {ad} | {e['sistem']} | {e['n']} | {e['bilge']} | {e['diger']} | {e['fark']:+} | [{e['ga95'][0]:+}, {e['ga95'][1]:+}] | {e['bilge_kazandi']} / {e['diger_kazandi']} | {e['mcnemar_p']} |")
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
        zayif = sorted(((v["bilge"], k, v["n"], v["algebra_v11"]) for k, v in sonuc["kirilim"][ad]["arketip"].items() if v["n"] >= 30))[:8]
        md += ["", f"## {ad}: tip / dil ve en zayıf arketipler", "", "| Alan | Değer | n | Bilge % | Algebra V1.1 % |", "|---|---|---|---|---|"]
        for alan in ("tip", "dil"):
            for k, v in sorted(sonuc["kirilim"][ad][alan].items()):
                md.append(f"| {alan} | {k} | {v['n']} | {v['bilge']} | {v['algebra_v11']} |")
        for bilge, k, n, alg in zayif:
            md.append(f"| arketip | {k} | {n} | {bilge} | {alg} |")
    (dizin / "SONUC.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    (dizin / "SONUC.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    t = alt.add_parser("tahmin")
    t.add_argument("--run", required=True)
    t.add_argument("--veri", nargs="+", required=True)
    t.add_argument("--cikis", required=True)
    t.add_argument("--dtype", choices=["bf16", "fp32"], default="bf16")
    t.add_argument("--device", default="cuda")
    t.add_argument("--limit", type=int, default=0)
    o = alt.add_parser("ozet")
    o.add_argument("--cikis", required=True)
    o.add_argument("--sicaklik_kumesi", default="dev")
    a = ap.parse_args()
    (tahmin if a.komut == "tahmin" else ozet)(a)


if __name__ == "__main__":
    sys.exit(main())
