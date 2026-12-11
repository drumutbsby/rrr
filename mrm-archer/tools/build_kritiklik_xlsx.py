# -*- coding: utf-8 -*-
"""Kritiklik Değerlendirmesi hesaplayıcısı (Excel) — MRM Konsolu 'Kritiklik Değerlendirmesi'
ekranındaki skorlama mantığının birebir formül karşılığı.
v2: kategori/madde açıklamaları + puanlama rehberi sütunu + 'Hesaplama Metodolojisi' sayfası.
Çalıştırma: /usr/bin/python3.13 mrm-archer/tools/build_kritiklik_xlsx.py ; ardından recalc (LibreOffice)."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

OUT = "/home/user/rrr/mrm-archer/Kritiklik_Degerlendirmesi_Hesaplayici.xlsx"
NAVY, RED, GREY, BLUE = "004A93", "E2001A", "666666", "0000FF"
INPUT_FILL = PatternFill("solid", fgColor="FFFF00")
BAND_FILL = PatternFill("solid", fgColor=NAVY)
ZEBRA = PatternFill("solid", fgColor="F5F5F5")
RESULT_FILL = PatternFill("solid", fgColor="E8EEF7")
DESC_FILL = PatternFill("solid", fgColor="FBFBF4")
thin = Side(style="thin", color="C8CED6")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")

def F(sz=10, b=False, color="000000", i=False):
    return Font(name="Arial", size=sz, bold=b, color=color, italic=i)

def band(ws, row, text, c1, c2):
    ws.cell(row, c1, text).font = F(10, True, "FFFFFF")
    for c in range(c1, c2 + 1):
        ws.cell(row, c).fill = BAND_FILL
    ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)

def hdr(ws, row, labels, c1=1):
    for i, l in enumerate(labels):
        c = ws.cell(row, c1 + i, l); c.font = F(9.5, True, NAVY); c.fill = ZEBRA; c.border = BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center")

def cell(ws, row, col, val, font=None, fill=None, fmt=None, align=None):
    c = ws.cell(row, col, val); c.font = font or F(); c.border = BORDER
    if fill: c.fill = fill
    if fmt: c.number_format = fmt
    c.alignment = align or Alignment(vertical="center", wrap_text=True)
    return c

def desc_row(ws, row, text, c1, c2, height=42):
    c = ws.cell(row, c1, text); c.font = F(9.5, False, "333333", True); c.fill = DESC_FILL; c.alignment = WRAP_TOP
    for cc in range(c1, c2 + 1): ws.cell(row, cc).fill = DESC_FILL
    ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2); ws.row_dimensions[row].height = height

wb = Workbook()

# ------------------------------------------------------------------ içerik: sorular, ağırlıklar, açıklamalar
Q = [  # kod, soru, ağırlık, blok, açıklama & puanlama rehberi
 ("M1", "Risk tutarı / portföy büyüklüğü / bilanço etkisi", .30, "Materyalite",
  "Model çıktısına dayanan portföyün büyüklüğü, maruz kalınan risk tutarı ve bilançoya etkisi. 1 = ihmal edilebilir tutar (ör. toplam aktifin <%0,5'i) · 3 = orta büyüklükte portföy (%2–5) · 5 = bankanın ana portföyleri / toplam aktifin >%10'u. (Yüzdeler örnek eşiktir; MRM politikasına göre kalibre edilir.)"),
 ("M2", "Etkilenen müşteri / işlem sayısı", .15, "Materyalite",
  "Model kararından etkilenen müşteri ya da işlem adedi. 1 = birkaç yüz müşteri / düşük hacim · 3 = on binlerce müşteri, aylık toplu kullanım · 5 = milyonlarca müşteri ya da gerçek zamanlı yüksek hacimli işlem (kart, ödeme, dijital kanal)."),
 ("M3", "Kararlara etki (fiyatlama/karşılık/sermaye/onay)", .25, "Materyalite",
  "Model çıktısının iş kararını ne ölçüde belirlediği. 1 = yalnız bilgilendirme / raporlama · 3 = karar destek, insan onayıyla uygulanır · 5 = fiyatlama, karşılık, sermaye ya da kredi onay/red kararını doğrudan belirler."),
 ("M4", "Ödeme gücü / yasal sermaye / finansal raporlama etkisi", .20, "Materyalite",
  "Modelin sermaye yeterliliği ve mali tablolara etkisi. 1 = etkisi yok · 3 = iç raporlama / İSEDES-ICAAP girdisi, dolaylı etki · 5 = yasal sermaye (IRB), TFRS 9 karşılık ya da mali tablo kalemlerini doğrudan belirler (BDDK denetim kapsamı)."),
 ("M5", "İtibar / müşteri / davranışsal etki", .10, "Materyalite",
  "Model hatasının müşteri, kamuoyu ve düzenleyici nezdinde yaratacağı etki. 1 = müşteriye yansımaz · 3 = sınırlı müşteri etkisi, şikâyet riski · 5 = müşteri hakları, ayrımcılık, kamuoyu ya da düzenleyici yaptırım riski (ör. kredi reddi, GenAI çıktıları)."),
 ("K1", "Girdi veri niteliği/kalitesi (alternatif/yapılandırılmamış?)", .18, "Karmaşıklık",
  "Girdi verisinin türü, kaynağı ve kalite kontrolü. 1 = yapılandırılmış, kalite kontrollü iç veri · 3 = karma kaynaklar, kısmi kalite sorunları, lineage dokümante · 5 = alternatif / yapılandırılmamış / dış veri (metin, görüntü, üçüncü taraf), lineage ve temsil gücü zayıf."),
 ("K2", "Metodoloji / varsayım karmaşıklığı", .20, "Karmaşıklık",
  "Yöntemin ve kritik varsayımların karmaşıklığı. 1 = basit kural ya da lineer/skorkart · 3 = çok değişkenli istatistik ya da ağaç toplulukları, makul ve test edilebilir varsayımlar · 5 = derin öğrenme, LLM, çok sayıda kritik ve test edilmesi güç varsayım."),
 ("K3", "Uygulama bütünlüğü / entegrasyon karmaşıklığı", .12, "Karmaşıklık",
  "Modelin üretim ortamına taşınma ve sistemler arası akış karmaşıklığı. 1 = tek sistem, manuel kontrol kolay · 3 = birkaç sistem arası veri akışı, toplu çalıştırma · 5 = çok sistemli gerçek zamanlı entegrasyon, otomatik karar hattı, kod/replikasyon riski yüksek."),
 ("K4", "Kullanım sıklığı ve yaygınlığı", .10, "Karmaşıklık",
  "Modelin ne sıklıkla ve kaç süreçte kullanıldığı. 1 = ad-hoc ya da yıllık, tek kullanım · 3 = aylık/çeyreklik, tek birim · 5 = günlük/gerçek zamanlı, çok sayıda birim ve süreç besler."),
 ("K5", "Açıklanabilirlik / şeffaflık / yorumlanabilirlik (opaklık)", .15, "Karmaşıklık",
  "Çıktının nasıl üretildiğinin anlaşılabilirliği. 1 = tam şeffaf (skorkart, lineer regresyon) · 3 = kısmen yorumlanabilir (ağaç toplulukları + SHAP/LIME, reason-code üretilebilir) · 5 = kara kutu (derin ağ, LLM), reason-code üretilemez, kararın gerekçesi verilemez."),
 ("K6", "Tasarımcı / veri yanlılığı potansiyeli", .10, "Karmaşıklık",
  "Verideki ya da tasarımdaki yanlılığın korumalı gruplara etki olasılığı. 1 = yanlılık riski düşük, korumalı değişken yok · 3 = dolaylı (proxy) değişkenler var, fairness testi yapılmış · 5 = korumalı gruplara etki olası, fairness testi yok ya da başarısız (4/5 kuralı ihlali)."),
 ("K7", "Otonomi / dinamik yeniden kalibrasyon", .15, "Karmaşıklık",
  "Modelin insan onayı olmadan değişme derecesi. 1 = statik, her değişiklik onayla · 3 = periyodik planlı retraining, onaylı · 5 = kendi kendine öğrenen / online güncellenen, insan onayı olmadan davranışı değişen model."),
]
CATS = {
 "Materyalite": "NE ÖLÇER: Model hata yaparsa ya da yanlış kullanılırsa bankanın maruz kalacağı etkinin BÜYÜKLÜĞÜ (SS1/23 P1.3 'materiality'). Beş boyut 1–5 puanlanır, ağırlıklı ortalaması Materyalite Skoru'dur (Σ ağırlık = 1,00). Puanlama rehberi sağdaki sütundadır.",
 "Karmaşıklık": "NE ÖLÇER: Modelin hata üretme ve hatanın fark edilmeme OLASILIĞINI artıran unsurlar — veri, metodoloji, uygulama, kullanım yaygınlığı, opaklık, yanlılık, otonomi (SR 26-2 'complexity' + AI/ML ek faktörleri). Yedi boyut 1–5 puanlanır, ağırlıklı ortalaması Karmaşıklık Skoru'dur.",
 "Modifiye": "NE YAPAR: Skordan bağımsız, yönetişim gerekçeli asgari kurallar. Düzenleyici kullanım, tam otonomi ve GenAI için nihai tier en az Tier 2'ye çekilir; yoğun downstream bağımlılığı (B1=3) tier'ı bir kademe yükseltir. Skoru DEĞİŞTİRMEZ, nihai tier'ı belirler.",
}
MOD = [  # satır, kod, soru, örnek, dv, kural, açıklama
 ("B1", "Downstream (beslenen) model / karar bağımlılığı (0–3)", "3 - Çok", "b1", "B1 = 3 → tier bir kademe yükselir",
  "Bu modelin çıktısını kaç model/karar süreci kullanıyor? 0 = hiçbiri · 1 = tek model · 2 = 2–3 model · 3 = 4+ model ya da bir Tier 1 modeli besliyor (ör. PD → BKZ, EAD, erken uyarı). Yüksek bağımlılık hatayı zincirleme yayar (SS1/23 1.2 'inter-dependencies')."),
 ("O1", "İnsan gözetimi olmadan otomatik karara girme (0–3)", "0 - İnsan onaylı", "o1", "O1 = 3 (tam otonom) → min. Tier 2",
  "Karar hattında insanın rolü. 0 = her karar insan onaylı · 1 = karar destek, insan son sözü söyler · 2 = yarı otonom, yalnız istisnalar insana düşer · 3 = tam otonom, karar insan gözetimi olmadan uygulanır (EU AI Act md.14 insan gözetimi)."),
 ("DUZ", "Düzenleyici / sermaye kullanımı (IRB, İSEDES, TFRS9, piyasa/AMA)", "Evet", "eh", "Evet → min. Tier 2 ('İhmal Edilebilir' seçilemez)",
  "Model yasal sermaye, İSEDES/ICAAP, TFRS 9 karşılık ya da piyasa riski (VaR/AMA) gibi düzenleyici hesap ve raporlamada kullanılıyorsa Evet. BDDK denetim kapsamındaki modeller ihmal edilebilir sayılamaz."),
 ("GENAI", "GenAI / temel model", "Hayır", "eh", "Evet → min. Tier 2 + AI/ML ek değerlendirme zorunlu",
  "Model bir temel modele (LLM, difüzyon, ajan/tool-use) dayanıyorsa Evet. Halüsinasyon, prompt injection ve üçüncü taraf bağımlılığı nedeniyle asgari Tier 2 ve AI/ML ek değerlendirmesi (EU AI Act md.15, NIST AI 600-1) gerekir."),
]
EX = {"M1": 5, "M2": 4, "M3": 5, "M4": 5, "M5": 3, "K1": 3, "K2": 4, "K3": 3, "K4": 4, "K5": 2, "K6": 2, "K7": 1}
SCALE = ["1 - Çok Düşük", "2 - Düşük", "3 - Orta", "4 - Yüksek", "5 - Çok Yüksek"]
O1L = ["0 - İnsan onaylı", "1 - Karar destek", "2 - Yarı otonom", "3 - Tam otonom"]
B1L = ["0 - Yok", "1 - Az", "2 - Orta", "3 - Çok"]
EHL = ["Evet", "Hayır"]

# ============================================================ PARAMETRELER
P = wb.active; P.title = "Parametreler"
P.cell(1, 1, "PARAMETRELER — ağırlıklar, eşikler, listeler").font = F(14, True, NAVY)
P.cell(2, 1, "Bu sayfadaki değerler MRM Konsolu simülasyonundaki WEIGHTS / TIER_THRESH / FREQ tanımlarıyla birebir aynıdır. "
             "Mavi yazılı hücreler politika değişikliğinde düzenlenebilir; 'Kritiklik Değerlendirmesi' sayfası buradan okur.").font = F(9, False, GREY)
band(P, 3, "AĞIRLIKLAR (Σ her blokta 1,00 olmalı)", 1, 4)
hdr(P, 4, ["Kod", "Soru", "Ağırlık", "Blok"])
for i, (k, q, w, blk, _) in enumerate(Q):
    r = 5 + i
    cell(P, r, 1, k, F(10, True)); cell(P, r, 2, q); cell(P, r, 3, w, F(10, False, BLUE), fmt="0.00"); cell(P, r, 4, blk)
cell(P, 17, 2, "Σ Materyalite ağırlıkları", F(10, True)); cell(P, 17, 3, "=SUM(C5:C9)", fmt="0.00"); cell(P, 17, 4, '=IF(ROUND(C17,4)=1,"OK","HATA: Σ=1,00 olmalı")')
cell(P, 18, 2, "Σ Karmaşıklık ağırlıkları", F(10, True)); cell(P, 18, 3, "=SUM(C10:C16)", fmt="0.00"); cell(P, 18, 4, '=IF(ROUND(C18,4)=1,"OK","HATA: Σ=1,00 olmalı")')
band(P, 20, "TIER EŞİKLERİ — İçsel Risk (Materyalite × Karmaşıklık, 1–25)", 1, 4)
for r, (lab, v, note) in zip((21, 22, 23), [("Tier 1 alt sınır (≥)", 15, "Model Risk Derecesi: Yüksek"), ("Tier 2 alt sınır (≥)", 8, "Derece: Orta"), ("Tier 3 alt sınır (≥)", 3, "altı: İhmal Edilebilir · Derece: Düşük")]):
    cell(P, r, 2, lab, F(10, True)); cell(P, r, 3, v, F(10, False, BLUE), fmt="0.00"); cell(P, r, 4, note)
band(P, 25, "TIER SIRASI → RİSK SINIFI (PMJ) → VALİDASYON FREKANSI", 1, 4)
hdr(P, 26, ["İndeks", "Tier", "Risk Sınıfı (PMJ)", "Önerilen Validasyon Frekansı"])
for i, (t, s, f) in enumerate([("İhmal Edilebilir", "Sınıf 4", "Olay-Tetikli"), ("Tier 3", "Sınıf 3", "3 Yıllık"), ("Tier 2", "Sınıf 2", "2 Yıllık"), ("Tier 1", "Sınıf 1", "Yıllık")]):
    r = 27 + i; cell(P, r, 1, i); cell(P, r, 2, t, F(10, True)); cell(P, r, 3, s); cell(P, r, 4, f, F(10, False, BLUE))
cell(P, 31, 2, "Not: SR 26-2 materyalite bazlı döngüye izin verir; frekans sütunu politikaya göre 'Materyalite-Tetikli' olarak da düzenlenebilir.", F(9, False, GREY))
P.merge_cells("B31:D31")
band(P, 33, "TIER-BAZLI İZLEME METRİK EŞİKLERİ", 1, 7)
hdr(P, 34, ["", "Tier", "PSI", "CSI", "AUC", "Gini", "KS"])
TT = [("Tier 1", .10, .10, .75, .50, .35), ("Tier 2", .20, .20, .70, .42, .30), ("Tier 3", .25, .25, .65, .38, .28), ("İhmal Edilebilir", .30, .30, .60, .35, .25)]
for i, row in enumerate(TT):
    r = 35 + i; cell(P, r, 2, row[0], F(10, True))
    for j, v in enumerate(row[1:]): cell(P, r, 3 + j, v, F(10, False, BLUE), fmt="0.00")
band(P, 40, "DROPDOWN LİSTELERİ (giriş hücrelerinin seçenekleri)", 1, 5)
hdr(P, 41, ["", "1–5 Ölçeği (M/K soruları)", "O1 – Otonomi düzeyi", "B1 – Downstream bağımlılık", "Evet / Hayır"])
for i, v in enumerate(SCALE): cell(P, 42 + i, 2, v)
for i, v in enumerate(O1L): cell(P, 42 + i, 3, v)
for i, v in enumerate(B1L): cell(P, 42 + i, 4, v)
for i, v in enumerate(EHL): cell(P, 42 + i, 5, v)
for col, w in zip("ABCDEFG", [9, 58, 24, 30, 14, 10, 10]): P.column_dimensions[col].width = w

# ============================================================ KRİTİKLİK DEĞERLENDİRMESİ
W = wb.create_sheet("Kritiklik Değerlendirmesi", 0)
L, V, X = 9, 10, 11            # sonuç paneli: etiket (I), değer (J), hesaplama açıklaması (K)
W.cell(1, 1, "HALKBANK — MRM Kritiklik Değerlendirmesi Hesaplayıcısı").font = F(16, True, NAVY)
W.cell(2, 1, "Materyalite × Karmaşıklık → İçsel Risk → Tier · sert kurallar · validasyon frekansı · tier-bazlı metrik eşikleri "
             "(PRA SS1/23 Prensip 1.3 · OSFI E-23 · SR 26-2). MRM Konsolu 'Kritiklik Değerlendirmesi' ekranıyla aynı mantık. Yöntemin tam anlatımı: 'Hesaplama Metodolojisi' sayfası.").font = F(9.5, False, GREY)
W.cell(3, 1, "NASIL KULLANILIR: Sarı zeminli hücrelerde dropdown'dan seçim yapın; sağdaki SONUÇ paneli otomatik hesaplanır. Her sorunun anlamı ve 1–3–5 puan karşılığı "
             "'Açıklama & puanlama rehberi' sütunundadır. Siyah yazılı hücreler formüldür. Ağırlık/eşik politikası 'Parametreler' sayfasındadır.").font = F(9.5, True, RED)
for r in (1, 2, 3): W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=X)
W.row_dimensions[2].height = 28; W.row_dimensions[3].height = 28
for r, lab, ex in [(5, "Model Adı", "IRB PD – Kurumsal Portföy (örnek)"), (6, "Değerlendiren", "2. Hat – MRM Programı"), (7, "Değerlendirme Tarihi", "2026-12-11")]:
    cell(W, r, 1, lab, F(10, True, NAVY)); W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
    cell(W, r, 3, ex, F(10, False, BLUE), INPUT_FILL); W.merge_cells(start_row=r, start_column=3, end_row=r, end_column=6)

dv_scale = DataValidation(type="list", formula1="=Parametreler!$B$42:$B$46", allow_blank=True, showErrorMessage=True, errorTitle="Seçim", error="Listeden seçiniz (1–5).")
dv_o1 = DataValidation(type="list", formula1="=Parametreler!$C$42:$C$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_b1 = DataValidation(type="list", formula1="=Parametreler!$D$42:$D$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_eh = DataValidation(type="list", formula1="=Parametreler!$E$42:$E$43", allow_blank=True, showErrorMessage=True, error="Evet ya da Hayır seçiniz.")
DVS = {"b1": dv_b1, "o1": dv_o1, "eh": dv_eh}
for dv in (dv_scale, dv_o1, dv_b1, dv_eh): W.add_data_validation(dv)

QHDR = ["Kod", "Soru", "Ağırlık", "Seçim (dropdown)", "Puan", "Ağırlıklı Puan", "Açıklama & puanlama rehberi (1 · 3 · 5 ne demek?)"]
def qrow(r, prow, code, expl):
    cell(W, r, 1, f"=Parametreler!A{prow}", F(10, True))
    cell(W, r, 2, f"=Parametreler!B{prow}")
    cell(W, r, 3, f"=Parametreler!C{prow}", fmt="0.00")
    c = cell(W, r, 4, SCALE[EX[code] - 1], F(10, False, BLUE), INPUT_FILL); dv_scale.add(c)
    cell(W, r, 5, f'=IF(D{r}="","",VALUE(LEFT(D{r},1)))', fmt="0")
    cell(W, r, 6, f'=IF(E{r}="","",C{r}*E{r})', fmt="0.00")
    cell(W, r, 7, expl, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = 58

# --- Materyalite (satır 9-17)
band(W, 9, "MATERYALİTE (S.03.A) — her soru 1 (Çok Düşük) … 5 (Çok Yüksek)", 1, 7)
desc_row(W, 10, CATS["Materyalite"], 1, 7)
hdr(W, 11, QHDR)
M_ROWS = list(range(12, 17))
for i, r in enumerate(M_ROWS): qrow(r, 5 + i, f"M{i+1}", Q[i][4])
cell(W, 17, 2, "Materyalite Skoru (1–5) = Σ Ağırlık × Puan", F(10, True, NAVY)); W.merge_cells("B17:E17")
cell(W, 17, 6, f'=IF(COUNTBLANK(D{M_ROWS[0]}:D{M_ROWS[-1]})>0,"",SUM(F{M_ROWS[0]}:F{M_ROWS[-1]}))', F(10, True), RESULT_FILL, "0.00")
cell(W, 17, 7, "Beş boyutun ağırlıklı ortalaması; 1 = etki ihmal edilebilir, 5 = bankayı sarsacak etki.", F(9, False, GREY))

# --- Karmaşıklık (satır 19-29)
band(W, 19, "KARMAŞIKLIK & BELİRSİZLİK (S.03.B) — AI faktörleri dahil", 1, 7)
desc_row(W, 20, CATS["Karmaşıklık"], 1, 7)
hdr(W, 21, QHDR)
K_ROWS = list(range(22, 29))
for i, r in enumerate(K_ROWS): qrow(r, 10 + i, f"K{i+1}", Q[5 + i][4])
cell(W, 29, 2, "Karmaşıklık Skoru (1–5) = Σ Ağırlık × Puan", F(10, True, NAVY)); W.merge_cells("B29:E29")
cell(W, 29, 6, f'=IF(COUNTBLANK(D{K_ROWS[0]}:D{K_ROWS[-1]})>0,"",SUM(F{K_ROWS[0]}:F{K_ROWS[-1]}))', F(10, True), RESULT_FILL, "0.00")
cell(W, 29, 7, "Yedi boyutun ağırlıklı ortalaması; 1 = basit/şeffaf/statik, 5 = karmaşık/opak/otonom.", F(9, False, GREY))

# --- Modifiye & sert kurallar (satır 31-37)
band(W, 31, "MODİFİYE & SERT KURALLAR", 1, 7)
desc_row(W, 32, CATS["Modifiye"], 1, 7)
hdr(W, 33, ["Kod", "Soru", "", "Seçim (dropdown)", "Değer", "Kural", "Açıklama & puanlama rehberi"])
MOD_ROWS = {"B1": 34, "O1": 35, "DUZ": 36, "GENAI": 37}
for code, q, ex, dvk, rule, expl in MOD:
    r = MOD_ROWS[code]
    cell(W, r, 1, code, F(10, True)); cell(W, r, 2, q); cell(W, r, 3, "")
    c = cell(W, r, 4, ex, F(10, False, BLUE), INPUT_FILL); DVS[dvk].add(c)
    if code in ("DUZ", "GENAI"): cell(W, r, 5, f'=IF(D{r}="Evet",1,IF(D{r}="Hayır",0,""))', fmt="0")
    else: cell(W, r, 5, f'=IF(D{r}="","",VALUE(LEFT(D{r},1)))', fmt="0")
    cell(W, r, 6, rule, F(9, False, GREY)); cell(W, r, 7, expl, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = 58
rB1, rO1, rDUZ, rGEN = (MOD_ROWS[k] for k in ("B1", "O1", "DUZ", "GENAI"))
IN_BLANK = f"COUNTBLANK(D{M_ROWS[0]}:D{M_ROWS[-1]})+COUNTBLANK(D{K_ROWS[0]}:D{K_ROWS[-1]})+COUNTBLANK(D{rB1}:D{rGEN})"

# --- Sonuç paneli (I/J/K, satır 9-22)
band(W, 9, "SONUÇ (otomatik)", L, X)
hdr(W, 10, ["Sonuç", "Değer", "Nasıl hesaplanır?"], L)
J = get_column_letter(V)
RES = [
 (11, "Eksik seçim sayısı", f"={IN_BLANK}", "0", "Boş bırakılan seçim adedi; 0 olmalı — aksi hâlde nihai tier hesaplanmaz."),
 (12, "Materyalite Skoru", "=F17", "0.00", "Σ(Ağırlık × Puan), M1…M5; ağırlıklar Parametreler!C5:C9, toplamı 1,00."),
 (13, "Karmaşıklık Skoru", "=F29", "0.00", "Σ(Ağırlık × Puan), K1…K7; ağırlıklar Parametreler!C10:C16, toplamı 1,00."),
 (14, "İçsel Risk (Mat × Karm, 1–25)", f'=IF(OR({J}12="",{J}13=""),"",ROUND({J}12*{J}13,2))', "0.00", "Materyalite × Karmaşıklık: etkinin büyüklüğü ile hata olasılığının çarpımı; 2 ondalık yuvarlanır."),
 (15, "Temel Tier (yalnız skordan)", f'=IF({J}26="","",INDEX(Parametreler!$B$27:$B$30,{J}26+1))', None, "İçsel Risk ≥15 → Tier 1 · ≥8 → Tier 2 · ≥3 → Tier 3 · <3 → İhmal Edilebilir (eşikler Parametreler!C21:C23)."),
 (16, "Sert kural: Düzenleyici → min. Tier 2", f'=IF({J}11>0,"",IF(E{rDUZ}=1,"UYGULANDI","—"))', None, "Düzenleyici/sermaye kullanımı = Evet ise tier en az 2'ye çekilir; temel tier zaten ≥2 ise değişmez."),
 (17, "Sert kural: Tam otonom (O1=3) → min. Tier 2", f'=IF({J}11>0,"",IF(E{rO1}>=3,"UYGULANDI","—"))', None, "O1 = 3 (karar insan gözetimi olmadan uygulanıyor) ise tier en az 2'ye çekilir."),
 (18, "Sert kural: GenAI/temel model → min. Tier 2", f'=IF({J}11>0,"",IF(E{rGEN}=1,"UYGULANDI","—"))', None, "GenAI = Evet ise tier en az 2'ye çekilir ve AI/ML ek değerlendirmesi zorunlu olur."),
 (19, "Sert kural: Çok downstream (B1=3) → +1 kademe", f'=IF({J}11>0,"",IF(E{rB1}>=3,"UYGULANDI","—"))', None, "B1 = 3 ise, min. Tier 2 kuralları uygulandıktan SONRA tier bir kademe yükselir (Tier 1'in üstüne çıkmaz)."),
 (20, "NİHAİ TIER", f'=IF({J}11>0,"Eksik seçim var",INDEX(Parametreler!$B$27:$B$30,{J}30+1))', None, "Sıra: temel tier → min. Tier 2 kuralları → B1 kademe artışı. Hesap ayrıntısı aşağıda."),
 (21, "Risk Sınıfı (PMJ)", f'=IF({J}11>0,"",INDEX(Parametreler!$C$27:$C$30,{J}30+1))', None, "Tier 1 → Sınıf 1 · Tier 2 → Sınıf 2 · Tier 3 → Sınıf 3 · İhmal → Sınıf 4 (PMJ taksonomisi)."),
 (22, "Model Risk Derecesi", f'=IF({J}14="","",IF({J}14>=Parametreler!$C$21,"Yüksek",IF({J}14>=Parametreler!$C$22,"Orta","Düşük")))', None, "Saf skor derecesi: İçsel Risk ≥15 Yüksek · ≥8 Orta · <8 Düşük; sert kurallardan etkilenmez."),
 (23, "Önerilen Validasyon Frekansı", f'=IF({J}11>0,"",INDEX(Parametreler!$D$27:$D$30,{J}30+1))', None, "Tier 1 Yıllık · Tier 2 2 Yıllık · Tier 3 3 Yıllık · İhmal Olay-Tetikli (SR 26-2: materyalite-tetikli döngü de tanımlanabilir)."),
]
for r, lab, f, fmt, how in RES:
    big = r == 20
    cell(W, r, L, lab, F(11 if big else 10, True, RED if big else NAVY))
    cell(W, r, V, f, F(12 if big else 10, big), RESULT_FILL, fmt, Alignment(horizontal="center", vertical="center"))
    cell(W, r, X, how, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = max(W.row_dimensions[r].height or 15, 30)
W.row_dimensions[20].height = 34

band(W, 25, "Hesap ayrıntısı (kontrol amaçlı ara değerler)", L, X)
DET = [
 (26, "Temel tier indeksi (0=İhmal … 3=Tier 1)", f'=IF({J}14="","",IF({J}14>=Parametreler!$C$21,3,IF({J}14>=Parametreler!$C$22,2,IF({J}14>=Parametreler!$C$23,1,0))))', "İçsel riskin düştüğü bant."),
 (27, "Min. Tier 2 kuralı tetiklendi mi?", f'=IF({J}11>0,"",IF(OR(E{rDUZ}=1,E{rO1}>=3,E{rGEN}=1),"Evet","Hayır"))', "Düzenleyici / O1=3 / GenAI kurallarından en az biri."),
 (28, "Kural sonrası indeks", f'=IF({J}26="","",IF({J}27="Evet",MAX({J}26,2),{J}26))', "Tetiklendiyse indeks en az 2 (Tier 2)."),
 (29, "B1 kademe artışı?", f'=IF({J}11>0,"",IF(E{rB1}>=3,"Evet","Hayır"))', "B1 = 3 ise bir kademe yukarı."),
 (30, "Nihai tier indeksi", f'=IF({J}28="","",IF({J}29="Evet",MIN(3,{J}28+1),{J}28))', "Üst sınır 3 (Tier 1)."),
]
for r, lab, f, how in DET:
    cell(W, r, L, lab, F(9, False, GREY)); cell(W, r, V, f, F(9, False, GREY), None, "0", Alignment(horizontal="center")); cell(W, r, X, how, F(9, False, GREY))

band(W, 32, "Tier-bazlı izleme eşikleri (nihai tier'a göre)", L, X)
for i, (mt, how) in enumerate([("PSI", "Popülasyon stabilitesi — üstü aşım"), ("CSI", "Karakteristik stabilite — üstü aşım"), ("AUC", "Ayrım gücü — altı aşım"), ("Gini", "Ayrım gücü — altı aşım"), ("KS", "Ayrım gücü — altı aşım")]):
    r = 33 + i
    cell(W, r, L, f"{mt} eşiği", F(10, True, NAVY))
    cell(W, r, V, f'=IF({J}11>0,"",INDEX(Parametreler!$C$35:$G$38,MATCH({J}20,Parametreler!$B$35:$B$38,0),MATCH("{mt}",Parametreler!$C$34:$G$34,0)))', F(10), RESULT_FILL, "0.00", Alignment(horizontal="center"))
    cell(W, r, X, f"{how}; nihai tier satırından okunur (Parametreler!B34:G38). Tier 1 en sıkı eşik.", F(9, False, GREY))

rng = f"{J}20"
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 1"'], fill=PatternFill("solid", fgColor="F6DFDC"), font=Font(name="Arial", bold=True, color="B5302A", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 2"'], fill=PatternFill("solid", fgColor="F5E7D0"), font=Font(name="Arial", bold=True, color="A9660B", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 3"'], fill=PatternFill("solid", fgColor="D9EDE6"), font=Font(name="Arial", bold=True, color="2A7861", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"İhmal Edilebilir"'], fill=PatternFill("solid", fgColor="E1E6E3"), font=Font(name="Arial", bold=True, color="56635E", size=12)))
W.conditional_formatting.add(f"{J}11", CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor="F6DFDC"), font=Font(name="Arial", bold=True, color="B5302A")))
W.conditional_formatting.add(f"{J}16:{J}19", CellIsRule(operator="equal", formula=['"UYGULANDI"'], font=Font(name="Arial", bold=True, color="A9660B")))

for col, w in zip("ABCDEFGHIJK", [8, 44, 9, 20, 7, 13, 62, 2, 40, 20, 52]): W.column_dimensions[col].width = w
W.freeze_panes = "A5"
W.page_setup.orientation = "landscape"; W.page_setup.fitToWidth = 1; W.page_setup.fitToHeight = 0; W.sheet_properties.pageSetUpPr.fitToPage = True

# ============================================================ HESAPLAMA METODOLOJİSİ
H = wb.create_sheet("Hesaplama Metodolojisi")
for col, w in zip("ABCDE", [8, 46, 58, 24, 40]): H.column_dimensions[col].width = w
H.cell(1, 1, "HESAPLAMA METODOLOJİSİ — kritiklik skoru ve tier nasıl belirlenir?").font = F(14, True, NAVY)
H.cell(2, 1, "Model riski kritikliği iki boyutun çarpımıyla ölçülür: ETKİ (materyalite: model hata yaparsa ne kadar zarar verir?) × OLASILIK (karmaşıklık: model ne kadar kolay hata yapar ve hata fark edilmez?). "
             "Çarpım 'İçsel Risk'tir; eşiklerle Tier'a çevrilir; yönetişim kuralları asgari tier'ı belirler. Bu yaklaşım PRA SS1/23 Prensip 1.3 (materiality & complexity bazlı tiering), OSFI E-23 (risk-bazlı yaklaşım) ve SR 26-2 (modelin bireysel ve toplulaştırılmış riskinin değerlendirilmesi) ile uyumludur.").font = F(10)
H.cell(2, 1).alignment = WRAP_TOP; H.merge_cells("A2:E2"); H.row_dimensions[2].height = 70

band(H, 4, "ADIM ADIM HESAPLAMA (son sütun bu dosyadaki mevcut girişlerle CANLI değerdir)", 1, 5)
hdr(H, 5, ["Adım", "Ne yapılır?", "Formül / kural", "Bu dosyadaki değer", "Not"])
KS = "'Kritiklik Değerlendirmesi'"
STEPS = [
 ("1", "Puanlama: her Materyalite ve Karmaşıklık sorusu 1–5, B1 ve O1 0–3, bayraklar Evet/Hayır seçilir.", "Puan = seçimin baştaki rakamı (ör. '4 - Yüksek' → 4)", f"={KS}!{J}11", "Eksik seçim sayısı 0 olmalı."),
 ("2", "Materyalite Skoru: beş etki boyutunun ağırlıklı ortalaması.", "M = 0,30·M1 + 0,15·M2 + 0,25·M3 + 0,20·M4 + 0,10·M5", f"={KS}!{J}12", "En yüksek ağırlık risk tutarı (M1) ve karar etkisi (M3)."),
 ("3", "Karmaşıklık Skoru: yedi olasılık/belirsizlik boyutunun ağırlıklı ortalaması.", "K = 0,18·K1 + 0,20·K2 + 0,12·K3 + 0,10·K4 + 0,15·K5 + 0,10·K6 + 0,15·K7", f"={KS}!{J}13", "AI faktörleri (K5 opaklık, K6 yanlılık, K7 otonomi) %40 ağırlık taşır."),
 ("4", "İçsel Risk: etki × olasılık.", "İR = ROUND(M × K, 2)  → 1 … 25", f"={KS}!{J}14", "1×1 = 1 en düşük, 5×5 = 25 en yüksek."),
 ("5", "Temel tier: İçsel Risk bantlara ayrılır.", "İR ≥ 15 → Tier 1 · ≥ 8 → Tier 2 · ≥ 3 → Tier 3 · < 3 → İhmal Edilebilir", f"={KS}!{J}15", "Eşikler Parametreler!C21:C23'ten değiştirilebilir."),
 ("6a", "Asgari Tier 2 kuralları (yönetişim gerekçeli).", "Düzenleyici = Evet  VEYA  O1 = 3  VEYA  GenAI = Evet  →  tier = max(tier, Tier 2)", f"={KS}!{J}27", "Skor düşük olsa da bu modeller 'İhmal Edilebilir' sayılamaz."),
 ("6b", "Downstream kademe artışı.", "B1 = 3  →  tier bir kademe yukarı (Tier 1'in üstüne çıkmaz)", f"={KS}!{J}29", "6a'dan SONRA uygulanır; zincirleme etki (SS1/23 1.2)."),
 ("7", "Nihai tier ve türevleri.", "Nihai Tier → Risk Sınıfı (1–4) · Validasyon frekansı · Tier-bazlı metrik eşikleri", f"={KS}!{J}20", "Model Risk Derecesi yalnız İçsel Risk'ten gelir (Yüksek/Orta/Düşük)."),
]
for i, (a, b, c, d, e) in enumerate(STEPS):
    r = 6 + i
    cell(H, r, 1, a, F(10, True, NAVY), None, None, Alignment(horizontal="center", vertical="top"))
    cell(H, r, 2, b, None, None, None, WRAP_TOP); cell(H, r, 3, c, F(9.5, False, "000000"), None, None, WRAP_TOP)
    cell(H, r, 4, d, F(10, True), RESULT_FILL, "0.00" if a in ("2", "3", "4") else "0", Alignment(horizontal="center", vertical="top"))
    cell(H, r, 5, e, F(9, False, GREY), None, None, WRAP_TOP)
    if i % 2:
        for cc in range(1, 6): H.cell(r, cc).fill = ZEBRA if cc != 4 else RESULT_FILL
    H.row_dimensions[r].height = 44

band(H, 15, "NEDEN ÇARPIM, NEDEN AĞIRLIK?", 1, 5)
WHY = [
 "Çarpım: Düşük etkili ama çok karmaşık bir model (1 × 5 = 5) ile yüksek etkili ama basit bir model (5 × 1 = 5) aynı İçsel Risk'te kalır; her iki boyutta da yüksek olan model (5 × 5 = 25) hızla Tier 1'e çıkar. Toplama yerine çarpım, iki boyutun birlikte büyümesini cezalandırır — risk = etki × olasılık mantığı.",
 "Ağırlıklar: Her boyutun ağırlığı o boyutun bankadaki göreli önemini yansıtır ve bloğun toplamı 1,00'dır; böylece skor 1–5 ölçeğinde kalır ve yorumlanabilir. Ağırlıklar Parametreler sayfasında mavi hücrelerdedir; değiştirilirse Σ kontrolü 'OK' kalmalıdır.",
 "Sert kurallar: Skor ne olursa olsun düzenleyici kullanım (sermaye, karşılık), tam otonom karar ve GenAI modelleri en az Tier 2 gözetimine tabidir; çok sayıda modeli besleyen (B1=3) modeller bir kademe daha yukarı alınır. Bu, skorlamanın 'kör noktalarına' karşı yönetişim emniyetidir.",
 "Muhafazakârlık: Eksik seçim varsa tier hesaplanmaz; iş birimi beyanında kritiklik bilgisi verilmezse MRM Konsolu 'Orta' (3) varsayılanını uygular — bilgi vermeyen model asla İhmal Edilebilir'e düşmez.",
]
for i, t in enumerate(WHY):
    r = 16 + i; c = cell(H, r, 1, t, None, ZEBRA if i % 2 else None, None, WRAP_TOP); H.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5); H.row_dimensions[r].height = 46

band(H, 21, "TIER BANTLARI VE SONUÇLARI", 1, 5)
hdr(H, 22, ["Tier", "İçsel Risk aralığı", "Anlamı", "Validasyon / onay", "İzleme eşiği (PSI · AUC)"])
TIERS = [
 ("Tier 1", "15 – 25", "Bankanın sermayesini, karşılığını ya da ana kararlarını belirleyen, karmaşık/opak modeller. En yoğun gözetim.", "Yıllık bağımsız validasyon · Model Risk Komitesi onayı", "PSI 0,10 · AUC 0,75"),
 ("Tier 2", "8 – 15", "Önemli etkili ya da düzenleyici/otonom/GenAI nedeniyle asgari Tier 2'ye çekilen modeller.", "2 yılda bir validasyon · Komite onayı", "PSI 0,20 · AUC 0,70"),
 ("Tier 3", "3 – 8", "Sınırlı etkili, görece basit modeller.", "3 yılda bir validasyon · MRM Programı onayı", "PSI 0,25 · AUC 0,65"),
 ("İhmal Edilebilir", "1 – 3", "Çok düşük etkili, basit, bağımsız araçlar (EUC benzeri). Düzenleyici kullanımda bu sınıf seçilemez.", "Olay-tetikli (materyal değişiklik, performans ihlali)", "PSI 0,30 · AUC 0,60"),
]
for i, row in enumerate(TIERS):
    r = 23 + i
    for j, v in enumerate(row): cell(H, r, 1 + j, v, F(10, j == 0), ZEBRA if i % 2 else None, None, WRAP_TOP)
    H.row_dimensions[r].height = 40

band(H, 28, "SINIR ÖRNEKLERİ (sabit örnekler — mantığı görmek için)", 1, 5)
hdr(H, 29, ["Mat", "Karm → İçsel Risk", "Bayraklar", "Temel → Nihai Tier", "Yorum"])
EXS = [
 ("4,65", "2,75 → 12,79", "Düzenleyici = Evet · B1 = 3", "Tier 2 → Tier 1", "Örnek dosya girişleri (IRB PD – Kurumsal Portföy): düzenleyici kuralı değiştirmez (zaten ≥2), B1 kademe artışı Tier 1 yapar."),
 ("3,00", "3,00 → 9,00", "yok", "Tier 2 → Tier 2", "Orta etki × orta karmaşıklık: Tier 2."),
 ("5,00", "2,00 → 10,00", "yok", "Tier 2 → Tier 2", "Çok yüksek etkili ama basit model yine Tier 2; çarpım etkiyi tek başına Tier 1 yapmaz."),
 ("2,00", "1,50 → 3,00", "yok", "Tier 3 → Tier 3", "Alt sınır tam 3,00 → Tier 3 (≥ kuralı)."),
 ("1,00", "1,00 → 1,00", "GenAI = Evet", "İhmal → Tier 2", "Skor ihmal edilebilir olsa da GenAI asgari Tier 2."),
 ("1,00", "1,00 → 1,00", "GenAI = Evet · B1 = 3", "İhmal → Tier 1", "Asgari Tier 2 + downstream kademe artışı = Tier 1."),
 ("1,00", "1,00 → 1,00", "yok", "İhmal → İhmal", "Hiçbir kural yok: İhmal Edilebilir · Sınıf 4 · Olay-Tetikli."),
]
for i, row in enumerate(EXS):
    r = 30 + i
    for j, v in enumerate(row): cell(H, r, 1 + j, v, F(10, j == 3), ZEBRA if i % 2 else None, None, WRAP_TOP)
    H.row_dimensions[r].height = 32
cell(H, 38, 1, "Kaynak: MRM Konsolu simülasyonu scoreCrit() fonksiyonu; PRA SS1/23 §1.3 'Risk-based model tiering should be used to prioritise validation activities and other risk controls through the model lifecycle…'; OSFI E-23 (2027) risk-bazlı yaklaşım; SR 26-2 (Fed/OCC/FDIC, Nisan 2026 — SR 11-7'nin yerini aldı).", F(9, False, GREY), None, None, WRAP_TOP)
H.merge_cells("A38:E38"); H.row_dimensions[38].height = 40
H.page_setup.orientation = "landscape"; H.page_setup.fitToWidth = 1; H.page_setup.fitToHeight = 0; H.sheet_properties.pageSetUpPr.fitToPage = True

# ============================================================ KURALLAR & DAYANAK
A = wb.create_sheet("Kurallar & Dayanak")
A.column_dimensions["A"].width = 30; A.column_dimensions["B"].width = 110
A.cell(1, 1, "KURALLAR & DAYANAK — özet kurallar, kaynaklar, Archer karşılığı").font = F(14, True, NAVY)
rows = [
 ("Amaç", "Model Risk Yönetimi'nde her modelin kritiklik tier'ını (Tier 1/2/3/İhmal Edilebilir), risk sınıfını ve validasyon frekansını standart bir skorlamayla belirlemek. MRM Konsolu simülasyonundaki 'Kritiklik Değerlendirmesi' ekranı ile aynı formüller."),
 ("Materyalite skoru", "M1×0,30 + M2×0,15 + M3×0,25 + M4×0,20 + M5×0,10 — 1–5 ölçeğinde ağırlıklı ortalama (Σ ağırlık = 1,00)."),
 ("Karmaşıklık skoru", "K1×0,18 + K2×0,20 + K3×0,12 + K4×0,10 + K5×0,15 + K6×0,10 + K7×0,15 — AI faktörleri (açıklanabilirlik, yanlılık, otonomi) dahil."),
 ("İçsel Risk", "Materyalite × Karmaşıklık, 1–25 aralığı, 2 ondalık yuvarlama."),
 ("Temel Tier", "İçsel Risk ≥ 15 → Tier 1 · ≥ 8 → Tier 2 · ≥ 3 → Tier 3 · < 3 → İhmal Edilebilir (eşikler Parametreler sayfasında)."),
 ("Sert kural 1", "Düzenleyici / sermaye kullanımı (IRB, İSEDES, TFRS9, piyasa/AMA) = Evet → minimum Tier 2; 'İhmal Edilebilir' seçilemez."),
 ("Sert kural 2", "Tam otonom karar (O1 = 3) → minimum Tier 2."),
 ("Sert kural 3", "GenAI / temel model = Evet → minimum Tier 2; AI/ML ek değerlendirme zorunlu."),
 ("Sert kural 4", "Downstream bağımlılık B1 = 3 → tier bir kademe yükselir (Tier 1'in üstüne çıkmaz). Sıra: önce min. Tier 2 kuralları, sonra B1 kademe artışı."),
 ("Model Risk Derecesi", "İçsel Risk ≥ 15 Yüksek · ≥ 8 Orta · < 8 Düşük (tier'dan bağımsız, saf skor derecesi)."),
 ("Risk Sınıfı (PMJ)", "Tier 1 → Sınıf 1 · Tier 2 → Sınıf 2 · Tier 3 → Sınıf 3 · İhmal Edilebilir → Sınıf 4."),
 ("Validasyon frekansı", "Tier 1 → Yıllık · Tier 2 → 2 Yıllık · Tier 3 → 3 Yıllık · İhmal → Olay-Tetikli. SR 26-2 materyalite bazlı döngüye de izin verir; politika gereği 'Materyalite-Tetikli' seçeneği tanımlanabilir."),
 ("Metrik eşikleri", "Nihai tier'a göre PSI/CSI/AUC/Gini/KS izleme eşikleri (Tier 1 en sıkı). Kaynak: simülasyon TIER_THRESH tablosu."),
 ("Eksik seçim", "Tüm sorular yanıtlanmadan Nihai Tier hesaplanmaz; SONUÇ panelindeki 'Eksik seçim sayısı' kırmızıya döner."),
 ("Doğrulama örneği", "Örnek girişler (IRB PD – Kurumsal Portföy: M=5,4,5,5,3 · K=3,4,3,4,2,2,1 · B1=3 · O1=0 · Düzenleyici=Evet · GenAI=Hayır) → Materyalite 4,65 · Karmaşıklık 2,75 · İçsel Risk 12,79 · Temel Tier 2 → B1=3 ile Tier 1 · Sınıf 1 · Derece Orta · Yıllık. Simülasyondaki MDL-0001 ile aynı."),
 ("Dayanak", "PRA SS1/23 Prensip 1.3: 'Risk-based model tiering should be used to prioritise validation activities and other risk controls through the model lifecycle…' · OSFI E-23 (2027) risk-bazlı yaklaşım · SR 26-2 (Fed/OCC/FDIC, Nis 2026; SR 11-7'nin yerini aldı) — model riskinin bireysel ve toplulaştırılmış değerlendirmesi, materyalite bazlı validasyon döngüsü · EU AI Act md.14-15 (otonomi, GenAI sağlamlığı)."),
 ("Archer karşılığı", "Questionnaire (12 puanlı soru + 4 bayrak; her sorunun 'help text'i bu dosyadaki açıklama sütunudur) + hesaplanan alanlar (Materyalite, Karmaşıklık, İçsel Risk, Tier) + Values List (Tier, Risk Sınıfı, Frekans) + Notifications (tier değişiminde). Bu Excel, Archer konfigürasyonunun iş kuralı referansıdır."),
 ("Bakım", "Ağırlık, eşik, frekans ve liste değerleri yalnız 'Parametreler' sayfasından değiştirilir; Σ ağırlık kontrolü 'OK' olmalıdır. Soru açıklamaları 'Kritiklik Değerlendirmesi' sayfasının G sütunundadır."),
]
for i, (k, v) in enumerate(rows):
    r = 3 + i
    cell(A, r, 1, k, F(10, True, NAVY)); c = cell(A, r, 2, v); c.alignment = WRAP_TOP
    if i % 2: A.cell(r, 1).fill = ZEBRA; A.cell(r, 2).fill = ZEBRA

wb.save(OUT)
print("saved", OUT, wb.sheetnames)
