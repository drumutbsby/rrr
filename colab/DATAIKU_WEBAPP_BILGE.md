# Halk'ın Kararı arka ucunda gövdeyi Bilge-9B'ye çevirmek

Arka uç (`backend.py`, v4-AlgebraV12) neredeyse aynen kalır. Değişen yerler: üç ayar satırı ve `_yukle_27b`
içindeki yükleme bloğu. Uç noktalar, doğrulama, hesap katmanı (`tkm_hesap`), ön işleme ve arayüz değişmez.

## Neden yalnızca bunlar

- Kev, taban modeli kontrol noktasındaki `head.pt` içinde kayıtlı `base` alanından yükler. Bilge koşusu Colab'da
  yerel yolla eğitildiği için bu alan `/content/bilge/Bilge-9B-base` olur; Dataiku'da bu yol yoktur. Yükleme
  anında managed folder yoluna çevrilir (dosya değiştirilmez).
- Kev'in beş ayraç token'ı Bilge sözlüğünde yoktur. `kev_ref` zip'i Algebra webapp'iyle ortak olabileceği için
  dosya yamalanmaz; ayraç listesi çalışma anında değiştirilir.
- Taban model yerel klasörden yüklendiği için Hugging Face önbelleği (`hf_cache`) gerekmez.

Bu iki çalışma-anı yaması, Bilge tokenizer'lı küçük bir sahte modelde sınandı: yamalı Kev ile eğitim ortamında
alınan logitlerle birebir aynı sonuç (en büyük fark 0,0). Gerçek Bilge-9B ve Dataiku üzerinde sınanmadı.

## Managed folder düzeni

| Klasör (ortam değişkeni) | İçerik |
|---|---|
| `BILGE_TABAN` (`TKM27B_FOLDER`) | `Bilge-9B-base/` → `config.json`, `model.safetensors` (18,1 GB), `tokenizer.json`, `tokenizer_config.json` |
| `BilgeV1` (`TKM27B_RUN_FOLDER`, `TKM_FOLDER`) | `Bilge_D01/` (Colab'daki `deneyler/<ad>/kontrol_noktasi/` klasörünün kopyası: `adapter_config.json`, `adapter_model.safetensors`, `head.pt`, `SICAKLIK_devT.json`), `kev_ref_3e1cd3bb.zip`, peft wheel, `tkm_hesap.py`, `tkm_onisleme.py`, `cookbook.json` |

## 1. Ayarlar

```python
FOLDER_E = os.environ.get("TKM_FOLDER", "BilgeV1")
FOLDER_27B = os.environ.get("TKM27B_FOLDER", "BILGE_TABAN")          # içinde Bilge-9B-base/ (hf_cache yok)
FOLDER_27B_RUN = os.environ.get("TKM27B_RUN_FOLDER", "BilgeV1")
MODEL_27B_ALT = os.environ.get("TKM27B_RUN", "Bilge_D01")
TABAN_ALT = os.environ.get("BILGE_TABAN_ALT", "Bilge-9B-base")       # YENİ
# YENİ: ayraçlar dağıtılan KOŞUYA aittir (deneyler/<ad>/TANIM.json). D02 için ilk ayraç <|im_start|>;
# D01 için beşi de ayrılmış token 2..6 idi. Yanlış liste hata vermez, sessizce bozuk sonuç üretir.
BILGE_AYRAC = ["<|im_start|>"] + [f"<|bilge_reserved_special_token_{i}|>" for i in (3, 4, 5, 6)]   # D02
```

`_durum["tkm_27b"]["ad"]` metnini de Bilge koşusunun adına çevir.

## 2. `_yukle_27b` içinde değişen blok

Eski blokta `hf_cache` denetimi ve doğrudan `LocalPredictor(...)` çağrısı var. Yerine:

```python
            from kev.predictors import LocalPredictor
            from kev.checkpoint import LoadOptions
            from kev.suite import SERVING_CONTEXT
            import kev.checkpoint as _kc
            import kev.model as _km
            run = os.path.join(_klasor(FOLDER_27B_RUN), MODEL_27B_ALT)
            eksik = [g for g in ("adapter_config.json", "adapter_model.safetensors", "head.pt") if not os.path.exists(os.path.join(run, g))]
            if eksik:
                raise FileNotFoundError(f"Bilge koşu klasöründe eksik: {eksik} (klasör: {run})")
            taban = os.path.join(_klasor(FOLDER_27B), TABAN_ALT)
            eksik = [g for g in ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json") if not os.path.exists(os.path.join(taban, g))]
            if eksik:
                raise FileNotFoundError(f"Bilge-9B-base klasöründe eksik: {eksik} (klasör: {taban})")
            # (a) Kev'in ayraçlarını Bilge'nin ayrılmış token'larına çevir (liste yerinde değişir; dosyaya dokunulmaz)
            _km.SPECIAL[:] = BILGE_AYRAC
            # (b) head.pt'deki taban yolu Colab'a aittir; bu sunucudaki klasöre çevir
            if not getattr(_kc.read_meta, "_bilge", False):
                _oku = _kc.read_meta
                def _oku_tabanli(r):
                    m = _oku(r); m.base, m.base_revision = taban, None
                    return m
                _oku_tabanli._bilge = True
                _kc.read_meta = _oku_tabanli
            _model["tkm_27b"] = LocalPredictor(run, CIHAZ, opts=LoadOptions(dtype=torch.bfloat16), context=SERVING_CONTEXT)
```

Sonrası (`SICAKLIK_devT.json` okuma, `d.update(...)`) aynen kalır; Colab betiği sıcaklık dosyasını aynı biçimde
(`{"T_yeni": {"choice": ..., "noul": ..., "score": ...}}`) koşu klasörüne yazar.

## 3. Küçük düzeltmeler

- `_karar_27b` içindeki "27B sınırı: state 1024 token" hata metni: arka uç `SERVING_CONTEXT` kullanıyor, sınır 1024
  değil. Bilge için güvenli üst sınır 40.960 token (modelin konum sayısı); `MAKS_STATE_KARAKTER = 20000` bunun çok altında.
- `ONYUKLE_27B`: Bilge yaklaşık 17 GB RAM tutar (27B: 55 GB); ön yükleme açık kalabilir.

## Dağıtımdan önce denetlenecekler

- **peft sürümü:** Bilge adaptörü eğitilmiş token gömmeleri taşır (`trainable_token_indices`). Managed folder'daki
  peft wheel'i bunu desteklemeli (Kev `peft>=0.21` ister; Colab koşusu `KAYIT/ortam/kev_paketler.txt` içinde sürümü kaydeder).
- **Aynı webapp sürecinde iki gövde olmaz:** (a) ve (b) yamaları süreç genelidir. Bilge ve Algebra ayrı webapp'lerde
  (ayrı süreçlerde) çalışmalı; bugünkü "ayrı webapp + ayrı klasör" düzeni bunu zaten sağlıyor.
- **Eşdeğerlik sınaması:** Dataiku'da `model_notebook_testi.py` benzeri bir defterle birkaç panel satırının logitlerini
  Colab'daki `olcum/tahmin_*.jsonl` değerleriyle karşılaştır; bf16 yuvarlaması dışında fark olmamalı.

## 4. Ön yüz (JS / HTML / CSS)

İşlev açısından değişiklik gerekmez: ön yüz yalnızca `/api/durum`, `/api/karar`, `/api/toplu` uçlarıyla konuşur ve
model anahtarı olarak `tkm_27b` gönderir. Arka uçta `_model` sözlüğünün anahtarı aynı kaldığı sürece `<option value="tkm_27b">`
değeri de aynı kalmalıdır; yalnızca görünen etiket değişir. CSS'e dokunulmaz.

Değişecek görünen metinler:

| Dosya | Yer | Şimdi | Bilge için |
|---|---|---|---|
| HTML | `.baslik` | `Algebra V1.2.0 - Karar Motoru` | ürün adın + sürüm |
| HTML | `<option value="tkm_27b">` etiketi | `Algebra V1.2.0 (27B, CPU)` | yeni model adı (9B) |
| HTML | kılavuz, son ipucu | "CPU'da bir istek (3 soru) için 30-40 sn" | Bilge'de ölçülen süre (ölçülmeden yazma) |
| HTML | alt bilgi | "3 tohum çorbası + hesap katmanı 2.0.0", `MODEL_KARTI_27B_v1.2.md` | Bilge koşusunun tanımı ve model kartı |
| JS | `durumYukle` | `"yükleniyor… (27B: birkaç dakika)"`, `"Algebra V1.2.0 yüklenemedi: "` | model adından bağımsız metin |
| JS | `kararVer` | `"27B CPU'da hesaplıyor… (dakikalar sürebilir)"` | model adından bağımsız metin |
| JS | `sonucCiz` | `"Algebra V1.2.0 · " + r.ms`, `" · state ≤ 1024 token"` | model adı; 1024 ifadesi kaldırılır |

Öneri: model adını JS'e gömmek yerine `/api/durum` yanıtındaki `d.tkm_27b.ad` alanından oku (`durumYukle` içinde bir
değişkene al, `sonucCiz` ve hata metninde onu kullan). Böylece aynı JS dosyası Algebra ve Bilge webapp'lerinde
değişmeden çalışır; yalnızca arka uçtaki `ad` metni farklı olur.

Gövdeden bağımsız, mevcut iki tutarsızlık:

- Toplu mod kutusu "en fazla 50" diyor; arka uç 27B için ilk 10 senaryoyu alıp gerisini sessizce atıyor.
- `" · state ≤ 1024 token"` ifadesi yanlış: arka uç `SERVING_CONTEXT` kullanıyor, 1024 eğitim sınırıydı.

Lisans: Bilge Community License, modeli kullanan **kamuya açık** ürün ve hizmetlerde "Built with Bilge" (ya da
"Bilge ile geliştirilmiştir") notunu ve lisans bağlantısını ister; türev model adı kendi adınla başlamalı, "Bilge"
ikinci sırada kalmalıdır. Kapalı devre iç webapp kamuya açık değildir; model Hugging Face'e konursa bu şartlar geçerli olur.

## 5. Dönüştürücü

`bilge_webapp_donustur.py`, bu nottaki değişiklikleri mevcut dört dosyaya uygular ve sonucu ayrı bir klasöre yazar
(kaynaklara dokunmaz; bir değişiklik beklenen sayıda eşleşmezse hiçbir şey yazmaz). Varsayılanları D02 koşusuna göredir.
Yalnızca yapıştırılan koddan alınmış örnek satırlarla denendi; gerçek dosyaların tamamı üzerinde çalıştırılmadı.

```bash
python bilge_webapp_donustur.py <webapp_klasoru> <cikis_klasoru> --ad "Algebra-Bilge-9B-Decision" --kosu Bilge_D02
```
