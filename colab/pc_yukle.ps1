<#
pc_yukle.ps1 — PC'de indirilen Bilge-9B-base dosyalarını denetler, sha256 kaydını alır ve Drive'a kopyalar.

Kullanım (PowerShell):
    powershell -ExecutionPolicy Bypass -File pc_yukle.ps1
    powershell -ExecutionPolicy Bypass -File pc_yukle.ps1 -Kaynak "C:\Users\...\Downloads\Bilge-9B-base"

Ne yapar:
  1. İndirilenler klasöründe model.safetensors dosyasını bulur (ya da -Kaynak ile verilen klasörü kullanır).
  2. İndirme bitmiş mi, gerekli dosyalar tam mı, config.json gerçekten Bilge-9B mi denetler.
  3. Her dosyanın sha256 özetini alır; kaydı hem PC'ye hem Drive'a yazar (KAYIT\pc).
  4. Dosyaları Drive'da bilge_kev\taban\Bilge-9B-base klasörüne kopyalar (robocopy, kaldığı yerden sürer).
Colab'daki bilge_kumanda.py bu sha256 kaydını okur ve Drive'a ulaşan dosyalarla karşılaştırır.
#>
param([string]$Kaynak = "", [string]$PcKayit = "")
$ErrorActionPreference = "Stop"
$zaman = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHHmmssZ")
$gerekli  = @("model.safetensors", "config.json", "tokenizer.json", "tokenizer_config.json")
$istege   = @("generation_config.json", "LICENSE", "NOTICE", "README.md", "TRADEMARK.md")
$utf8 = New-Object System.Text.UTF8Encoding $false

# --- 1. Drive klasörü (Drive masaüstü uygulaması: <harf>:\Drive'ım ya da <harf>:\My Drive)
$drive = $null
foreach ($d in (Get-PSDrive -PSProvider FileSystem)) {
    foreach ($alt in (Get-ChildItem -LiteralPath $d.Root -Directory -ErrorAction SilentlyContinue)) {
        if ($alt.Name -like "Drive*m" -or $alt.Name -eq "My Drive") {
            if (Test-Path -LiteralPath (Join-Path $alt.FullName "bilge_kev")) { $drive = $alt.FullName }
        }
    }
}
if (-not $drive) { throw "Drive'da 'bilge_kev' klasoru bulunamadi. Drive masaustu uygulamasi acik mi? (Klasor bulutta olusturuldu; gorunmesi birkac dakika surebilir.)" }
$hedef = Join-Path $drive "bilge_kev\taban\Bilge-9B-base"
New-Item -ItemType Directory -Force -Path $hedef | Out-Null
Write-Host "Drive hedefi: $hedef"

# --- 2. Kaynak klasör
if (-not $Kaynak) {
    $indirilenler = Join-Path $env:USERPROFILE "Downloads"
    if (Get-ChildItem -LiteralPath $indirilenler -Recurse -Depth 3 -Filter "*.crdownload" -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "model*" }) {
        throw "model.safetensors indirmesi henuz bitmemis (.crdownload dosyasi var). Bitince yeniden calistir."
    }
    $aday = Get-ChildItem -LiteralPath $indirilenler -Recurse -Depth 3 -Filter "model*.safetensors" -ErrorAction SilentlyContinue |
            Where-Object { $_.Length -gt 17GB } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $aday) { throw "Indirilenler klasorunde 17 GB'tan buyuk model*.safetensors bulunamadi. -Kaynak ile klasoru ver." }
    $Kaynak = $aday.DirectoryName
    if ($aday.Name -ne "model.safetensors") { throw "Agirlik dosyasinin adi '$($aday.Name)'; 'model.safetensors' olarak yeniden adlandir ve tekrar calistir." }
}
Write-Host "Kaynak: $Kaynak"
foreach ($ad in $gerekli) {
    if (-not (Test-Path -LiteralPath (Join-Path $Kaynak $ad))) { throw "Eksik dosya: $ad  (Hugging Face Files sekmesinden indir; adi tam olarak '$ad' olmali, 'config (1).json' gibi olmamali)" }
}
$cfg = Get-Content -LiteralPath (Join-Path $Kaynak "config.json") -Raw | ConvertFrom-Json
if ($cfg.model_type -ne "qwen3" -or $cfg.vocab_size -ne 144000) { throw "config.json Bilge-9B-base'e ait degil (model_type=$($cfg.model_type), vocab_size=$($cfg.vocab_size))" }
$dosyalar = @($gerekli) + @($istege | Where-Object { Test-Path -LiteralPath (Join-Path $Kaynak $_) })

# --- 3. sha256 kaydı
Write-Host "sha256 hesaplaniyor (18 GB icin birkac dakika)..."
$kayit = [ordered]@{ zaman = $zaman; bilgisayar = $env:COMPUTERNAME; kaynak = $Kaynak; hedef = $hedef; hub = "BILGEM-AI/Bilge-9B-base"; dosyalar = [ordered]@{} }
$toplam = 0
foreach ($ad in $dosyalar) {
    $f = Get-Item -LiteralPath (Join-Path $Kaynak $ad)
    $kayit.dosyalar[$ad] = [ordered]@{ boyut = $f.Length; sha256 = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower() }
    $toplam += $f.Length
    Write-Host ("  {0,-24} {1,15:N0} bayt  {2}" -f $ad, $f.Length, $kayit.dosyalar[$ad].sha256)
}
$json = $kayit | ConvertTo-Json -Depth 5
if (-not $PcKayit) { $PcKayit = if (Test-Path "C:\llm") { "C:\llm\bilge_kev\KAYIT" } else { Join-Path $env:USERPROFILE "Documents\bilge_kev\KAYIT" } }
$driveKayit = Join-Path $drive "bilge_kev\KAYIT\pc"
foreach ($k in @($PcKayit, $driveKayit)) {
    New-Item -ItemType Directory -Force -Path $k | Out-Null
    [System.IO.File]::WriteAllText((Join-Path $k "yukleme_$zaman.json"), $json, $utf8)
    [System.IO.File]::WriteAllText((Join-Path $k "yukleme_son.json"), $json, $utf8)
    Copy-Item -LiteralPath $PSCommandPath -Destination (Join-Path $k "pc_yukle_$zaman.ps1") -Force
    [System.IO.File]::AppendAllText((Join-Path $k "NOTLAR_PC.md"), "- ``$zaman`` Bilge-9B-base indirildi ve Drive'a kopyalandi. Kaynak: $Kaynak. model.safetensors sha256: $($kayit.dosyalar['model.safetensors'].sha256)`n", $utf8)
}
Write-Host "Kayit yazildi: $PcKayit  ve  $driveKayit"

# --- 4. Disk alanı ve kopyalama
# Drive masaüstü uygulaması yüklenecek dosyayı önce yerel önbelleğe alır; önbellek genellikle C: üzerindedir.
$bos = (Get-PSDrive -Name ($env:SystemDrive.TrimEnd(':'))).Free
if ($bos -lt ($toplam + 2GB)) {
    Write-Warning ("C: surucusunde {0:N1} GB bos yer var; kopya icin yaklasik {1:N1} GB gerekir." -f ($bos / 1GB), (($toplam + 2GB) / 1GB))
    Write-Warning "Yer acamiyorsan: drive.google.com'da bilge_kev > taban > Bilge-9B-base klasorunu ac ve dosyalari tarayicidan surukle (ek kopya gerektirmez)."
    throw "Yetersiz disk alani; kopyalama baslatilmadi. (sha256 kaydi yazildi; tarayicidan yuklesen de Colab dogrulamasi calisir.)"
}
robocopy $Kaynak $hedef $dosyalar /Z /J /R:3 /W:10 /NP /NDL
if ($LASTEXITCODE -ge 8) { throw "robocopy hata verdi (kod $LASTEXITCODE)" }
foreach ($ad in $dosyalar) {
    if ((Get-Item -LiteralPath (Join-Path $hedef $ad)).Length -ne $kayit.dosyalar[$ad].boyut) { throw "$ad hedefte farkli boyutta" }
}
Write-Host ""
Write-Host "Tamam. Dosyalar Drive klasorune kopyalandi."
Write-Host "ONEMLI: Drive masaustu uygulamasi buluta yuklemeyi arka planda surdurur. Sistem tepsisindeki Drive simgesinde"
Write-Host "'Her sey guncel' yazana kadar Colab'i baslatma (18 GB; baglanti hizina gore 20 dk - birkac saat)."
