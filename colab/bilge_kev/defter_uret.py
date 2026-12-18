"""Algebra_Bilge9B_Kev.ipynb defterini üretir; yardımcı betikleri (yama, veri çevirici, ölçüm)
deftere gömer, böylece defter tek başına çalışır. Betikleri değiştirince yeniden çalıştırın:

    python colab/bilge_kev/defter_uret.py
"""
import json
from pathlib import Path

BURASI = Path(__file__).resolve().parent
HUCRELER = []


def md(metin):
    HUCRELER.append({"cell_type": "markdown", "metadata": {}, "source": metin.strip("\n").splitlines(keepends=True)})


def kod(metin):
    HUCRELER.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                     "source": metin.strip("\n").splitlines(keepends=True)})


md("""
# Algebra tarifiyle Bilge-9B karar modeli (Kev)

Bu defter, **Algebra V1.1'in eğitildiği yöntemin aynısını** (Kev: LoRA + işaretçi başlık, `kev.train`)
TÜBİTAK BİLGEM **Bilge-9B-base** üzerinde çalıştırır ve sonucu TKM panelinin kümelerinde
Algebra V1.1 / Jev / Clef ile **aynı satırlarda eşli** kıyaslar.

**Akış:** Drive'ı bağla → Bilge'yi Drive'a indir (bir kez) → Kev'i sabit sürümde kur ve Bilge yamasını uygula →
veriyi hazırla → kısa ön uçuş → eğitim → ölçüm → sonuçları Drive'a yaz.

**Algebra V1.1 tarifinden bilinçli sapmalar** (her biri Ayarlar hücresinde değiştirilebilir):

| Ayar | Algebra V1.1 | Bu defter | Neden |
|---|---|---|---|
| Ayraç token'ları | Qwen `<\\|fim_*\\|>`, `<\\|box_*\\|>` | Bilge ayrılmış token 2–6 | Qwen token'ları Bilge sözlüğünde yok |
| `special_embeddings` | 0 | 1 | Bilge'nin ayrılmış token'ları eğitilmemiş; gömmeleri de öğrenilmeli |
| `epochs` | 1 | 2 | Kev'in kendi 9B tarifi 2 tur kullanıyor (27B'de 2 tur zarar vermişti) |
| `max_state` | 1024 | 4096 | Panel durumlarının %24'ü 1024 token'ı aşıyor; 9B'de bellek buna yetiyor |

**Sınır:** Bu hat küçük bir sahte modelle (Bilge tokenizer'ı + rastgele ağırlıklı Qwen3 mimarisi) CPU'da uçtan uca
denendi. Gerçek Bilge-9B ağırlıklarıyla GPU'da henüz çalıştırılmadı; ilk gerçek koşu Ön Uçuş hücresidir.
""")

md("## 1. Ayarlar")
kod('''
import os, json, time, shutil, subprocess, sys
from pathlib import Path

DRIVE        = "/content/drive/MyDrive"
TABAN_HUB    = "BILGEM-AI/Bilge-9B-base"
TABAN_DRIVE  = f"{DRIVE}/modeller/Bilge-9B-base"      # modelin kalıcı kopyası (yaklaşık 17 GB)
TABAN_YEREL  = "/content/Bilge-9B-base"               # hızlı yerel disk kopyası; kontrol noktası bu yolu kaydeder
CALISMA      = f"{DRIVE}/bilge_kev"                   # koşular, günlükler, ölçümler
KOSU_ADI     = "bilge9b_kev_e2_ms4096_s42"

# Eğitim verisi:
#   "panel"  -> sunum deposundaki panelin eğitim dilimi (test kümeleriyle durum metni paylaşan satırlar çıkarılır)
#   dosya yolu -> Kev biçimli kendi train.jsonl dosyan, örn. f"{DRIVE}/tkm/kev_v5/train.jsonl" (Algebra V1.1 verisi)
VERI_KAYNAGI = "panel"

KEV_DEPO   = "https://github.com/jaredpalmer/kev.git"
KEV_SURUM  = "3e1cd3bb588a388a06827443380befece23e68c7"   # Algebra'nın sabitlediği Kev sürümü (kev_ref_3e1cd3bb)
KEV        = "/content/kev"
KEV_PY     = f"{KEV}/.venv/bin/python"
PANEL_DEPO = "https://github.com/drumutbsby/sunum.git"
PANEL_DAL  = "claude/vibrant-einstein-klf5sy"
VERI       = "/content/veri_panel"
ARAC       = "/content/bilge_kev_arac"

# Algebra V1.1 training_config.json ile aynı; farklar yorumda
EGITIM = {
    "epochs": 2,                 # V1.1: 1
    "lr": 5e-5, "lora": 16, "accum": 8, "batch": 1,
    "dtype": "bf16", "weights_dtype": "bf16", "checkpointing": 1,
    "head_dim": 256, "lora_targets": "all",
    "p_none": 0.1, "p_none_distract": 0.12, "p_distract": 0.15, "p_none_pair": 0.25,
    "max_state": 4096,           # V1.1: 1024
    "special_embeddings": 1,     # V1.1: 0 (Bilge için gerekli)
    "seed": 42,
}
OLCUM_KUMELERI = ["dev", "gel", "gel2", "arkadas", "train_gorulmemis"]


def calistir(komut, cwd=None, gunluk=None, env=None):
    """Komutu çalıştırır, çıktıyı satır satır gösterir (ve istenirse dosyaya ekler); hata kodunda durur."""
    print("$", komut if isinstance(komut, str) else " ".join(map(str, komut)), flush=True)
    surec = subprocess.Popen(komut, shell=isinstance(komut, str), cwd=cwd, env={**os.environ, **(env or {})},
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    dosya = open(gunluk, "a", encoding="utf-8") if gunluk else None
    for satir in surec.stdout:
        print(satir, end="", flush=True)
        if dosya: dosya.write(satir); dosya.flush()
    if dosya: dosya.close()
    if surec.wait() != 0:
        raise RuntimeError(f"komut {surec.returncode} koduyla bitti")
''')

md("## 2. Drive ve GPU")
kod('''
from google.colab import drive
drive.mount("/content/drive")
for d in (CALISMA, f"{CALISMA}/kosular", f"{CALISMA}/gunluk", f"{CALISMA}/olcum", os.path.dirname(TABAN_DRIVE)):
    os.makedirs(d, exist_ok=True)

gpu = subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", shell=True, capture_output=True, text=True).stdout.strip()
print("GPU:", gpu or "YOK")
assert gpu, "GPU yok: Çalışma zamanı > Çalışma zamanı türünü değiştir > A100 ya da H100 seçin"
gpu_gb = int(gpu.split(",")[1].strip().split()[0]) / 1024
assert gpu_gb >= 38, f"{gpu_gb:.0f} GB bellek az: Bilge-9B bf16 + max_state 4096 için A100 40 GB ya da üstü gerekir"
bos = shutil.disk_usage("/content").free / 2**30
print(f"/content boş alan: {bos:.0f} GB")
''')

md("""
## 3. Bilge-9B-base'i Drive'a indir (bir kez)

Önce yapılacaklar:
1. Hugging Face'te [model sayfasında](https://huggingface.co/BILGEM-AI/Bilge-9B-base) lisansı kabul et.
2. Colab'da soldaki 🔑 **Secrets** bölümüne `HF_TOKEN` adıyla bir *Read* token ekle ve bu deftere erişim ver.
3. Drive'da en az **18 GB** boş yer olsun (ücretsiz 15 GB kota yetmez).

Model Drive'da zaten varsa bu hücre indirmeyi atlar ve yalnızca yerel diske kopyalar.
""")
kod('''
def model_tam(dizin):
    d = Path(dizin)
    return (d / "config.json").exists() and any(d.glob("*.safetensors")) and (d / "tokenizer.json").exists()

if not model_tam(TABAN_DRIVE):
    from google.colab import userdata
    from huggingface_hub import snapshot_download
    gecici = "/content/_bilge_indir"
    snapshot_download(TABAN_HUB, local_dir=gecici, token=userdata.get("HF_TOKEN"))
    calistir(["rsync", "-ah", "--info=progress2", "--exclude", ".cache", gecici + "/", TABAN_DRIVE + "/"])
    assert model_tam(TABAN_DRIVE), "Drive kopyası eksik; kota dolmuş olabilir"
    print("Drive'a yazıldı:", TABAN_DRIVE)
else:
    print("Drive'da hazır:", TABAN_DRIVE)

if not model_tam(TABAN_YEREL):
    calistir(["rsync", "-ah", "--info=progress2", "--exclude", ".cache", TABAN_DRIVE + "/", TABAN_YEREL + "/"])
cfg = json.load(open(f"{TABAN_YEREL}/config.json"))
print({k: cfg.get(k) for k in ("model_type", "num_hidden_layers", "hidden_size", "vocab_size", "max_position_embeddings")})
assert cfg["model_type"] == "qwen3" and set(cfg.get("layer_types") or ["full_attention"]) == {"full_attention"}, \\
    "beklenmeyen mimari: Kev'in paketli (blok-nedensel) yolu yalnızca tam dikkatli Qwen3 için denendi"
''')

md("""
## 4. Kev'i kur ve Bilge yamasını uygula

Kev, Algebra'nın kullandığı sürüme sabitlenir ve kendi Python 3.12 ortamına kurulur (Colab'ın paketlerine dokunmaz).
Sonraki hücreler yardımcı betikleri yazar; yama, Kev'in beş ayraç token'ını Bilge'nin ayrılmış token'larına taşır.
""")
kod('''
os.makedirs(ARAC, exist_ok=True)
if not Path(KEV, ".git").exists():
    calistir(f"git clone -q {KEV_DEPO} {KEV}")
calistir(f"git -C {KEV} fetch -q origin && git -C {KEV} checkout -q {KEV_SURUM} && git -C {KEV} checkout -q -- kev/model.py && git -C {KEV} log -1 --format='Kev %h %ad'")
calistir("pip install -q uv")
if not Path(KEV_PY).exists():
    calistir("uv venv -q --python 3.12 .venv", cwd=KEV)
calistir(f"uv pip install -q --python {KEV_PY} -e .", cwd=KEV)
calistir([KEV_PY, "-c", "import torch, transformers, peft; print('torch', torch.__version__, '| transformers', transformers.__version__, '| peft', peft.__version__, '| cuda', torch.cuda.is_available())"])
''')
for ad in ("kev_bilge_yama.py", "panel_to_kev.py", "olc.py"):
    govde = (BURASI / ad).read_text(encoding="utf-8")
    assert "'''" not in govde, f"{ad}: üçlü tek tırnak gömmeyi bozar"
    kod(f"Path(ARAC, {ad!r}).write_text(r'''{govde}''', encoding='utf-8'); print('yazıldı:', {ad!r})")
kod('''
calistir([KEV_PY, f"{ARAC}/kev_bilge_yama.py", "uygula", KEV])
calistir([KEV_PY, f"{ARAC}/kev_bilge_yama.py", "dogrula", TABAN_YEREL])
''')

md("""
## 5. Veri

Panelin 112.328 satırı Kev biçimine çevrilir. Test kümeleri: `dev`, `gel`, `gel2`, `arkadas` ve Algebra V1.1'in
görmediği 20.000 havuz satırı (`train_gorulmemis`). `VERI_KAYNAGI = "panel"` ise eğitim, havuzun geri kalanından
yapılır; durum metni herhangi bir test kümesiyle ortak olan satırlar eğitimden çıkarılır.
""")
kod('''
if not Path("/content/sunum").exists():
    calistir(f"git clone -q --depth 1 -b {PANEL_DAL} {PANEL_DEPO} /content/sunum")
if not Path(VERI, "gel2.jsonl").exists():
    calistir([sys.executable, f"{ARAC}/panel_to_kev.py", "/content/sunum/docs/tkm_full", VERI])
EGITIM_VERISI = f"{VERI}/train_egitim.jsonl" if VERI_KAYNAGI == "panel" else VERI_KAYNAGI
assert Path(EGITIM_VERISI).exists(), f"eğitim verisi yok: {EGITIM_VERISI}"
n_egitim = sum(1 for _ in open(EGITIM_VERISI, encoding="utf-8"))
print("eğitim verisi:", EGITIM_VERISI, "|", n_egitim, "satır")
''')

md("""
## 6. Ön uçuş (yaklaşık 5–10 dk)

Gerçek ağırlıklarla 24 eğitim adımı ve 40 satırlık ölçüm yapar. Amaç: hattın GPU'da çalıştığını görmek ve
tam eğitimin süresini tahmin etmek. **Kev'de LoRA eğitimi yarıda kalırsa kaldığı yerden sürdürülemez**;
tahmini süre oturum sınırına sığmıyorsa `epochs` ya da `max_state` değerini düşür.
""")
kod('''
def egitim_komutu(cikis, ek=()):
    k = [KEV_PY, "-u", "-m", "kev.train", "--base", TABAN_YEREL, "--data", EGITIM_VERISI, "--out", cikis, "--device", "cuda"]
    for ad, deger in EGITIM.items():
        k += [f"--{ad}", str(deger)]
    return k + list(ek)

on = "/content/on_ucus"
shutil.rmtree(on, ignore_errors=True); shutil.rmtree(on + "_olcum", ignore_errors=True)
t0 = time.time()
calistir(egitim_komutu(on, ["--max_steps", "24"]), cwd=KEV)
m = json.load(open(f"{on}/training_metrics.json"))
sn_kayit = m["wall_seconds"] / max(m["records_seen"], 1)
saat = sn_kayit * n_egitim * EGITIM["epochs"] / 3600
print(f"\\nhız: {sn_kayit:.3f} sn/kayıt | en yüksek GPU belleği: {m['peak_device_bytes'] / 2**30:.1f} GB")
print(f"TAM EĞİTİM TAHMİNİ: {saat:.1f} saat ({n_egitim} satır x {EGITIM['epochs']} tur; ilk adımlar yavaş olduğu için üst sınır)")
calistir([KEV_PY, f"{ARAC}/olc.py", "tahmin", "--run", on, "--veri", f"{VERI}/dev.jsonl", "--cikis", on + "_olcum", "--limit", "40"], cwd=KEV)
print("\\nÖn uçuş tamam: hat GPU'da çalışıyor.")
''')

md("""
## 7. Eğitim

Günlük Drive'a yazılır. Kontrol noktası (LoRA adaptörü + `head.pt`) eğitim bitince Drive'a kopyalanır.
Aynı adla bir koşu varsa hücre üzerine yazmaz; yeni koşu için `KOSU_ADI` değiştir.
""")
kod('''
KOSU_YEREL = f"/content/kosular/{KOSU_ADI}"
KOSU_DRIVE = f"{CALISMA}/kosular/{KOSU_ADI}"
if Path(KOSU_DRIVE, "head.pt").exists():
    print("Bu koşu Drive'da hazır, eğitim atlanıyor:", KOSU_DRIVE)
    if not Path(KOSU_YEREL, "head.pt").exists():
        os.makedirs(os.path.dirname(KOSU_YEREL), exist_ok=True); shutil.copytree(KOSU_DRIVE, KOSU_YEREL)
else:
    shutil.rmtree(KOSU_YEREL, ignore_errors=True); os.makedirs(os.path.dirname(KOSU_YEREL), exist_ok=True)
    calistir(egitim_komutu(KOSU_YEREL), cwd=KEV, gunluk=f"{CALISMA}/gunluk/{KOSU_ADI}_egitim.log")
    shutil.copytree(KOSU_YEREL, KOSU_DRIVE)
    print("Drive'a kopyalandı:", KOSU_DRIVE)
''')

md("""
## 8. Ölçüm ve Algebra ile kıyas

Her küme için ham logitler Drive'a yazılır (kesilirse kaldığı yerden sürer). Özet; doğruluk, Brier, ECE,
tip/dil/arketip kırılımı ve panelde ölçülmüş sistemlerle eşli McNemar + durum-kümeli bootstrap üretir.
""")
kod('''
OLCUM = f"{CALISMA}/olcum/{KOSU_ADI}"
calistir([KEV_PY, f"{ARAC}/olc.py", "tahmin", "--run", KOSU_YEREL, "--cikis", OLCUM,
          "--veri", *[f"{VERI}/{k}.jsonl" for k in OLCUM_KUMELERI]], cwd=KEV, gunluk=f"{CALISMA}/gunluk/{KOSU_ADI}_olcum.log")
calistir([KEV_PY, f"{ARAC}/olc.py", "ozet", "--cikis", OLCUM], cwd=KEV)
print("\\nSonuç dosyaları:", f"{OLCUM}/SONUC.md", "ve", f"{OLCUM}/SONUC.json")
''')

md("""
## 9. Sonrası

- **Tohum gürültüsü:** tek koşu ±1–2 puan oynar. Karar vermeden önce `seed` 43 ve 44 ile iki koşu daha yap
  (`KOSU_ADI` ve `EGITIM["seed"]` değiştir).
- **Algebra verisiyle birebir kıyas:** `VERI_KAYNAGI`'nı Drive'daki `kev_v5/train.jsonl` yoluna çevir; bu, Algebra V1.1'in
  eğitildiği veridir. Sızıntı taramasını (`kev_sizinti_tara.py`) o veri için ayrıca çalıştır.
- **Hesap katmanı:** Bu defter yalnızca modeli ölçer. Algebra V1.2.0'ın GEL-2'deki büyük kazancı hesap katmanından
  geliyor; aynı katmanı Bilge'nin önüne koyup "melez" ölçümü ayrıca yap.
- **Kapasite denemesi:** `lora` 32/64 ya da `--full_ft 1` (H100 80 GB) ayrı koşular olarak denenebilir; Kev'in kendi
  9B tarifi r16'dır, daha yüksek rank'ın kazandırdığına dair ölçüm yok.
- **Lisans:** Türevi yayımlarsan ad kendi adınla başlamalı ve "Built with Bilge" notu ile lisans bağlantısı görünmeli.
""")

defter = {"cells": HUCRELER, "nbformat": 4, "nbformat_minor": 5,
          "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "machine_shape": "hm", "gpuType": "A100"},
                       "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}}}
for i, h in enumerate(HUCRELER):
    h["id"] = f"hucre-{i:02d}"
cikis = BURASI.parent / "Algebra_Bilge9B_Kev.ipynb"
cikis.write_text(json.dumps(defter, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("yazıldı:", cikis, "|", len(HUCRELER), "hücre")
