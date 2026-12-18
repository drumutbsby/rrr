# Bilge-9B karar modeli — tek dosyalı Colab kumandası

Algebra'nın eğitildiği Kev tarifini TÜBİTAK BİLGEM **Bilge-9B-base** üzerinde çalıştırır ve sonucu TKM panelinde
Algebra V1.1 / Jev / Clef ile aynı satırlarda kıyaslar.

| Dosya | Nerede çalışır | Ne yapar |
|---|---|---|
| `bilge_kumanda.py` | Colab (Drive'dan) | Ortam, veri, ön uçuş, eğitim, ölçüm ve kanıt izi — hepsi tek dosyada |
| `pc_yukle.ps1` | PC (PowerShell) | İndirilen modeli denetler, sha256 kaydını alır, Drive'a kopyalar |

## 1. PC: modeli Drive'a yükle (bir kez)

Hugging Face'ten şu dosyaları aynı klasöre indir: `model.safetensors`, `config.json`, `tokenizer.json`,
`tokenizer_config.json` (ve varsa `generation_config.json`, `LICENSE`, `NOTICE`, `README.md`, `TRADEMARK.md`). Sonra:

```powershell
powershell -ExecutionPolicy Bypass -File pc_yukle.ps1
```

Betik dosyaları Drive'da `bilge_kev\taban\Bilge-9B-base` klasörüne kopyalar ve sha256 kaydını hem PC'ye
(`C:\llm\bilge_kev\KAYIT`) hem Drive'a (`bilge_kev\KAYIT\pc`) yazar. Drive masaüstü uygulaması "Her şey güncel"
diyene kadar Colab'ı başlatma.

## 2. Colab: her seferinde aynı hücre

Çalışma zamanı: A100 ya da H100.

```python
from google.colab import drive; drive.mount("/content/drive")
!python -u /content/drive/MyDrive/bilge_kev/bilge_kumanda.py
```

## 3. Yeni deney = listeye kayıt ekle

`bilge_kumanda.py` içindeki `DENEYLER` listesine yeni bir satır ekle (eskileri değiştirme) ve aynı hücreyi yeniden
çalıştır. Biten aşamalar atlanır. Bitmiş bir deneyin `veri` ya da `tarif` alanı değiştirilirse betik durur.

```python
{"ad": "D02_kevv5_e2_s43", "veri": "tkm/kev_v5", "tarif": {"seed": 43}, "not": "Tohum gürültüsü ölçümü (2/3)."},
```

## 4. Kanıt izi (Drive'da `bilge_kev/`, Drive masaüstü uygulamasıyla PC'ye de iner)

| Yol | İçerik |
|---|---|
| `KAYIT/defter.jsonl` | Her aşama olayı: zaman, deney, durum, kod sha256, ölçülen değerler |
| `KAYIT/NOTLAR.md` | Aynı olayların okunur günlüğü |
| `KAYIT/kod/` | `bilge_kumanda.py` dosyasının çalıştırılan her sürümünün birebir kopyası |
| `KAYIT/ortam/` | Kev sürümü, yama farkı, paket listesi, GPU, taban model sha256 |
| `KAYIT/pc/` | PC'deki indirme/yükleme kaydı |
| `deneyler/<ad>/` | `TANIM.json`, `KANIT.json`, günlükler, `kontrol_noktasi/`, `olcum/SONUC.md` |

## Sınırlar

- Hat, Bilge tokenizer'ı + rastgele ağırlıklı küçük bir Qwen3 modeliyle CPU'da uçtan uca denendi. Gerçek Bilge-9B
  ağırlıklarıyla GPU'da ilk sınama, her deneyin "ön uçuş" aşamasıdır.
- `pc_yukle.ps1` yazıldığı ortamda çalıştırılamadı (PowerShell yoktu).
- Kev'de LoRA eğitimi yarıda kalırsa baştan başlar; ön uçuş süre tahmini verir.
