"""Kev'i TÜBİTAK BİLGEM Bilge-9B-base ile çalışır hale getiren tek satırlık yama.

Neden gerekli: Kev, durum / soru / seçenek / karar ayraçları için beş Qwen özel token'ını
yeniden kullanır (<|fim_prefix|> ...). Bilge'nin 144.000'lik kendi tokenizer'ında bu token'lar
YOK; yama olmadan beş ayraç da aynı (bilinmeyen) kimliğe düşer ve model sessizce bozuk eğitilir.
Yama, ayraçları Bilge'nin ayrılmış özel token'larına taşır.

Kullanım:
    python kev_bilge_yama.py uygula  <kev_deposu>
    python kev_bilge_yama.py dogrula <taban_model_yolu_ya_da_hub_adi>
"""
import re
import sys
from pathlib import Path

# Sıra Kev'deki sırayla aynı: <state>, <q>, <opt>, </opt>, <decide>
BILGE_AYRAC = [f"<|bilge_reserved_special_token_{i}|>" for i in (2, 3, 4, 5, 6)]
_SATIR = re.compile(r"^SPECIAL = \[.*\]$", re.M)


def uygula(kev_dizin):
    yol = Path(kev_dizin) / "kev" / "model.py"
    kaynak = yol.read_text(encoding="utf-8")
    yeni_satir = "SPECIAL = " + repr(BILGE_AYRAC)
    if yeni_satir in kaynak:
        print("yama zaten uygulanmış:", yol)
        return
    bulunan = _SATIR.findall(kaynak)
    if len(bulunan) != 1:
        raise SystemExit(f"{yol}: 'SPECIAL = [...]' satırı {len(bulunan)} kez bulundu (1 bekleniyordu); Kev sürümü değişmiş olabilir")
    yol.write_text(_SATIR.sub(lambda _: yeni_satir, kaynak), encoding="utf-8")
    print("yama uygulandı:", yol)
    print("  eski:", bulunan[0])
    print("  yeni:", yeni_satir)


def dogrula(taban):
    """Beş ayracın tokenizer'da ayrı, tek parça ve bilinen kimlikler olduğunu denetler."""
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(taban)
    kimlik = [tok.convert_tokens_to_ids(t) for t in BILGE_AYRAC]
    print("ayraç kimlikleri:", dict(zip(BILGE_AYRAC, kimlik)))
    if any(k is None or k == tok.unk_token_id for k in kimlik) or len(set(kimlik)) != 5:
        raise SystemExit("HATA: ayraç token'ları tokenizer'da yok ya da çakışıyor")
    for t, k in zip(BILGE_AYRAC, kimlik):
        if tok(t, add_special_tokens=False).input_ids != [k]:
            raise SystemExit(f"HATA: {t} tek token olarak ayrışmıyor")
    # Kullanıcı metni ayraç üretememeli (Kev <|ad|> kalıbını <¦ad¦> yapar); düz metin denetimi:
    ornek = tok("Kayıt no: FAT-96241; tutar 1.577.352,27 TL", add_special_tokens=False).input_ids
    if set(ornek) & set(kimlik):
        raise SystemExit("HATA: düz metin ayraç kimliği üretiyor")
    print("tamam: beş ayraç ayrı ve tek parça; sözlük boyutu", len(tok))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("uygula", "dogrula"):
        raise SystemExit(__doc__)
    (uygula if sys.argv[1] == "uygula" else dogrula)(sys.argv[2])
