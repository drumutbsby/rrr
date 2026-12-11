# -*- coding: utf-8 -*-
"""Kritiklik Değerlendirmesi hesaplayıcısı (Excel) — v3.
Ölçek 1–5 korunur; 1 = HİÇ ETKİSİ YOK → katkı 0, 5 = YÜKSEK → tam katkı.
Puan → Etki değeri eşlemesi (1→0 · 2→1,25 · 3→2,5 · 4→3,75 · 5→5) Parametreler sayfasındadır;
İçsel Risk 0–25 ölçeğinde kalır, Tier eşikleri (15/8/3) değişmez.
Çalıştırma: /usr/bin/python3.13 mrm-archer/tools/build_kritiklik_xlsx.py ; ardından recalc (LibreOffice)."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter as CL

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
CENTER = Alignment(horizontal="center", vertical="center")

def F(sz=10, b=False, color="000000", i=False):
    return Font(name="Arial", size=sz, bold=b, color=color, italic=i)

def band(ws, row, text, c1, c2):
    ws.cell(row, c1, text).font = F(10, True, "FFFFFF")
    for c in range(c1, c2 + 1): ws.cell(row, c).fill = BAND_FILL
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

def desc_row(ws, row, text, c1, c2, height=44):
    c = ws.cell(row, c1, text); c.font = F(9.5, False, "333333", True); c.alignment = WRAP_TOP
    for cc in range(c1, c2 + 1): ws.cell(row, cc).fill = DESC_FILL
    ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2); ws.row_dimensions[row].height = height

# ------------------------------------------------------------------ içerik
SCALE = ["1 - Hiç etkisi yok", "2 - Düşük", "3 - Orta", "4 - Önemli", "5 - Yüksek"]
EFFECT = [(1, 0.0), (2, 1.25), (3, 2.5), (4, 3.75), (5, 5.0)]          # puan → etki değeri
O1L = ["0 - İnsan onaylı", "1 - Karar destek", "2 - Yarı otonom", "3 - Tam otonom"]
B1L = ["0 - Yok", "1 - Az", "2 - Orta", "3 - Çok"]
EHL = ["Evet", "Hayır"]
Q = [  # kod, soru, ağırlık, blok, açıklama & puanlama rehberi
 ("M1", "Risk tutarı / portföy büyüklüğü / bilanço etkisi", .30, "Materyalite",
  "Model çıktısına dayanan portföyün büyüklüğü, maruz kalınan risk tutarı ve bilançoya etkisi. 1 = hiç etkisi yok (model bir risk tutarını belirlemez) · 2 = ihmal edilebilir tutar (ör. toplam aktifin <%0,5'i) · 3 = orta büyüklükte portföy (%2–5) · 4 = büyük portföy (%5–10) · 5 = bankanın ana portföyleri / >%10. (Yüzdeler örnek eşiktir; MRM politikasına göre kalibre edilir.)"),
 ("M2", "Etkilenen müşteri / işlem sayısı", .15, "Materyalite",
  "Model kararından etkilenen müşteri ya da işlem adedi. 1 = hiç etkisi yok (müşteri/işlem kararına girmez) · 2 = birkaç yüz müşteri, düşük hacim · 3 = on binlerce müşteri, aylık toplu kullanım · 4 = yüz binlerce müşteri · 5 = milyonlarca müşteri ya da gerçek zamanlı yüksek hacimli işlem."),
 ("M3", "Kararlara etki (fiyatlama/karşılık/sermaye/onay)", .25, "Materyalite",
  "Model çıktısının iş kararını ne ölçüde belirlediği. 1 = hiç etkisi yok (karara girmez) · 2 = yalnız bilgilendirme / raporlama · 3 = karar destek, insan onayıyla uygulanır · 4 = kararı büyük ölçüde belirler, istisnalar insana düşer · 5 = fiyatlama, karşılık, sermaye ya da onay/red kararını doğrudan belirler."),
 ("M4", "Ödeme gücü / yasal sermaye / finansal raporlama etkisi", .20, "Materyalite",
  "Modelin sermaye yeterliliği ve mali tablolara etkisi. 1 = hiç etkisi yok · 2 = yalnız iç raporlama · 3 = İSEDES-ICAAP girdisi, dolaylı etki · 4 = mali tablo dipnotu / yönetim raporlaması kalemi · 5 = yasal sermaye (IRB), TFRS 9 karşılık ya da mali tablo kalemlerini doğrudan belirler (BDDK denetim kapsamı)."),
 ("M5", "İtibar / müşteri / davranışsal etki", .10, "Materyalite",
  "Model hatasının müşteri, kamuoyu ve düzenleyici nezdinde yaratacağı etki. 1 = hiç etkisi yok (müşteriye yansımaz) · 2 = sınırlı iç rahatsızlık · 3 = şikâyet riski, sınırlı müşteri etkisi · 4 = müşteri mağduriyeti, basın riski · 5 = müşteri hakları, ayrımcılık, düzenleyici yaptırım riski (ör. kredi reddi, GenAI çıktıları)."),
 ("K1", "Girdi veri niteliği/kalitesi (alternatif/yapılandırılmamış?)", .18, "Karmaşıklık",
  "Girdi verisinin türü, kaynağı ve kalite kontrolü. 1 = hiç etkisi yok (veri karmaşıklığı taşımıyor: tek, doğrulanmış kaynak) · 2 = yapılandırılmış, kalite kontrollü iç veri · 3 = karma kaynaklar, kısmi kalite sorunları · 4 = dış/üçüncü taraf veri, lineage eksik · 5 = alternatif / yapılandırılmamış veri (metin, görüntü), temsil gücü zayıf."),
 ("K2", "Metodoloji / varsayım karmaşıklığı", .20, "Karmaşıklık",
  "Yöntemin ve kritik varsayımların karmaşıklığı. 1 = hiç etkisi yok (deterministik kural / aritmetik, varsayım yok) · 2 = lineer / skorkart, az sayıda varsayım · 3 = çok değişkenli istatistik, test edilebilir varsayımlar · 4 = ağaç toplulukları / yoğun varsayım seti · 5 = derin öğrenme, LLM, test edilmesi güç kritik varsayımlar."),
 ("K3", "Uygulama bütünlüğü / entegrasyon karmaşıklığı", .12, "Karmaşıklık",
  "Modelin üretime taşınma ve sistemler arası akış karmaşıklığı. 1 = hiç etkisi yok (tek araç, manuel) · 2 = tek sistem, kolay kontrol · 3 = birkaç sistem arası toplu veri akışı · 4 = çok sistemli entegrasyon, kod replikasyonu gerekli · 5 = gerçek zamanlı otomatik karar hattı, replikasyon/kod riski yüksek."),
 ("K4", "Kullanım sıklığı ve yaygınlığı", .10, "Karmaşıklık",
  "Modelin ne sıklıkla ve kaç süreçte kullanıldığı. 1 = hiç etkisi yok (tek seferlik analiz) · 2 = ad-hoc / yıllık · 3 = aylık-çeyreklik, tek birim · 4 = haftalık, birkaç birim · 5 = günlük / gerçek zamanlı, çok sayıda birim ve süreç besler."),
 ("K5", "Açıklanabilirlik / şeffaflık / yorumlanabilirlik (opaklık)", .15, "Karmaşıklık",
  "Çıktının nasıl üretildiğinin anlaşılabilirliği. 1 = hiç etkisi yok (tam şeffaf: kural, aritmetik) · 2 = skorkart / lineer, katsayılar okunur · 3 = kısmen yorumlanabilir (ağaç toplulukları + SHAP/LIME) · 4 = yalnız post-hoc açıklama, reason-code kısıtlı · 5 = kara kutu (derin ağ, LLM), gerekçe üretilemez."),
 ("K6", "Tasarımcı / veri yanlılığı potansiyeli", .10, "Karmaşıklık",
  "Verideki ya da tasarımdaki yanlılığın korumalı gruplara etki olasılığı. 1 = hiç etkisi yok (birey/müşteri verisi yok) · 2 = korumalı değişken yok, risk düşük · 3 = dolaylı (proxy) değişkenler var, test edilmiş · 4 = proxy var, test kısmi · 5 = korumalı gruplara etki olası, fairness testi yok ya da başarısız (4/5 kuralı ihlali)."),
 ("K7", "Otonomi / dinamik yeniden kalibrasyon", .15, "Karmaşıklık",
  "Modelin insan onayı olmadan değişme derecesi. 1 = hiç etkisi yok (statik, parametreleri sabit) · 2 = değişiklikler onaylı ve seyrek · 3 = periyodik planlı retraining, onaylı · 4 = sık otomatik retraining, sonradan gözden geçirilir · 5 = kendi kendine öğrenen / online güncellenen, insan onayı olmadan davranışı değişir."),
]
CATS = {
 "Materyalite": "NE ÖLÇER: Model hata yaparsa ya da yanlış kullanılırsa bankanın maruz kalacağı etkinin BÜYÜKLÜĞÜ (SS1/23 P1.3 'materiality'). Her boyut 1–5 puanlanır; 1 = HİÇ ETKİSİ YOK (katkı 0), 5 = YÜKSEK (tam katkı). Puan, Parametreler'deki eşlemeyle 0–5 'etki değeri'ne çevrilir ve ağırlıklı ortalaması Materyalite Skoru'dur (0–5).",
 "Karmaşıklık": "NE ÖLÇER: Modelin hata üretme ve hatanın fark edilmeme OLASILIĞINI artıran unsurlar — veri, metodoloji, uygulama, kullanım yaygınlığı, opaklık, yanlılık, otonomi (SR 26-2 'complexity' + AI/ML faktörleri). 1 = bu unsur modelde HİÇ karmaşıklık/belirsizlik doğurmuyor (katkı 0), 5 = yüksek. Ağırlıklı etki ortalaması Karmaşıklık Skoru'dur (0–5).",
 "Modifiye": "NE YAPAR: Skordan bağımsız, yönetişim gerekçeli asgari kurallar. Düzenleyici kullanım, tam otonomi ve GenAI için nihai tier en az Tier 2'ye çekilir; yoğun downstream bağımlılığı (B1=3) tier'ı bir kademe yükseltir. Skoru DEĞİŞTİRMEZ, nihai tier'ı belirler.",
}
MOD = [
 ("B1", "Downstream (beslenen) model / karar bağımlılığı (0–3)", "3 - Çok", "b1", "B1 = 3 → tier bir kademe yükselir",
  "Bu modelin çıktısını kaç model/karar süreci kullanıyor? 0 = hiçbiri · 1 = tek model · 2 = 2–3 model · 3 = 4+ model ya da bir Tier 1 modeli besliyor (ör. PD → BKZ, EAD, erken uyarı). Yüksek bağımlılık hatayı zincirleme yayar (SS1/23 1.2 'inter-dependencies')."),
 ("O1", "İnsan gözetimi olmadan otomatik karara girme (0–3)", "0 - İnsan onaylı", "o1", "O1 = 3 (tam otonom) → min. Tier 2",
  "Karar hattında insanın rolü. 0 = her karar insan onaylı · 1 = karar destek, insan son sözü söyler · 2 = yarı otonom, yalnız istisnalar insana düşer · 3 = tam otonom, karar insan gözetimi olmadan uygulanır (EU AI Act md.14)."),
 ("DUZ", "Düzenleyici / sermaye kullanımı (IRB, İSEDES, TFRS9, piyasa/AMA)", "Evet", "eh", "Evet → min. Tier 2 ('İhmal Edilebilir' seçilemez)",
  "Model yasal sermaye, İSEDES/ICAAP, TFRS 9 karşılık ya da piyasa riski (VaR/AMA) gibi düzenleyici hesap ve raporlamada kullanılıyorsa Evet. BDDK denetim kapsamındaki modeller ihmal edilebilir sayılamaz."),
 ("GENAI", "GenAI / temel model", "Hayır", "eh", "Evet → min. Tier 2 + AI/ML ek değerlendirme zorunlu",
  "Model bir temel modele (LLM, difüzyon, ajan/tool-use) dayanıyorsa Evet. Halüsinasyon, prompt injection ve üçüncü taraf bağımlılığı nedeniyle asgari Tier 2 ve AI/ML ek değerlendirmesi (EU AI Act md.15, NIST AI 600-1) gerekir."),
]
EX = {"M1": 5, "M2": 4, "M3": 5, "M4": 5, "M5": 3, "K1": 3, "K2": 4, "K3": 3, "K4": 4, "K5": 2, "K6": 2, "K7": 1}

wb = Workbook()

# ============================================================ PARAMETRELER
P = wb.active; P.title = "Parametreler"
P.cell(1, 1, "PARAMETRELER — ağırlıklar, puan→etki eşlemesi, eşikler, listeler").font = F(14, True, NAVY)
P.cell(2, 1, "Mavi yazılı hücreler politika değişikliğinde düzenlenebilir; 'Kritiklik Değerlendirmesi' sayfası buradan okur. "
             "Ağırlıklar ve tier eşikleri MRM Konsolu simülasyonundaki tanımlarla aynıdır; puan→etki eşlemesi v3'te eklendi (1 = hiç etkisi yok → 0).").font = F(9, False, GREY)
band(P, 3, "AĞIRLIKLAR (Σ her blokta 1,00 olmalı)", 1, 4)
hdr(P, 4, ["Kod", "Soru", "Ağırlık", "Blok"])
for i, (k, q, w, blk, _) in enumerate(Q):
    r = 5 + i
    cell(P, r, 1, k, F(10, True)); cell(P, r, 2, q); cell(P, r, 3, w, F(10, False, BLUE), fmt="0.00"); cell(P, r, 4, blk)
cell(P, 17, 2, "Σ Materyalite ağırlıkları", F(10, True)); cell(P, 17, 3, "=SUM(C5:C9)", fmt="0.00"); cell(P, 17, 4, '=IF(ROUND(C17,4)=1,"OK","HATA: Σ=1,00 olmalı")')
cell(P, 18, 2, "Σ Karmaşıklık ağırlıkları", F(10, True)); cell(P, 18, 3, "=SUM(C10:C16)", fmt="0.00"); cell(P, 18, 4, '=IF(ROUND(C18,4)=1,"OK","HATA: Σ=1,00 olmalı")')

band(P, 20, "TIER EŞİKLERİ — İçsel Risk (Materyalite × Karmaşıklık, 0–25)", 1, 4)
for r, (lab, v, note) in zip((21, 22, 23), [("Tier 1 alt sınır (≥)", 15, "Model Risk Derecesi: Yüksek"), ("Tier 2 alt sınır (≥)", 8, "Derece: Orta"), ("Tier 3 alt sınır (≥)", 3, "altı: İhmal Edilebilir · Derece: Düşük")]):
    cell(P, r, 2, lab, F(10, True)); cell(P, r, 3, v, F(10, False, BLUE), fmt="0.00"); cell(P, r, 4, note)

band(P, 25, "TIER SIRASI → RİSK SINIFI (PMJ) → VALİDASYON FREKANSI", 1, 4)
hdr(P, 26, ["İndeks", "Tier", "Risk Sınıfı (PMJ)", "Önerilen Validasyon Frekansı"])
for i, (t, s, f) in enumerate([("İhmal Edilebilir", "Sınıf 4", "Olay-Tetikli"), ("Tier 3", "Sınıf 3", "3 Yıllık"), ("Tier 2", "Sınıf 2", "2 Yıllık"), ("Tier 1", "Sınıf 1", "Yıllık")]):
    r = 27 + i; cell(P, r, 1, i); cell(P, r, 2, t, F(10, True)); cell(P, r, 3, s); cell(P, r, 4, f, F(10, False, BLUE))
cell(P, 31, 2, "Not: SR 26-2 materyalite bazlı döngüye izin verir; frekans sütunu politikaya göre 'Materyalite-Tetikli' olarak da düzenlenebilir.", F(9, False, GREY)); P.merge_cells("B31:D31")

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

band(P, 48, "PUAN → ETKİ DEĞERİ EŞLEMESİ (1 = hiç etkisi yok → 0 · 5 = yüksek → 5)", 1, 4)
hdr(P, 49, ["Puan", "Anlamı", "Etki değeri (0–5)", "Not"])
for i, (p, e) in enumerate(EFFECT):
    r = 50 + i
    cell(P, r, 1, p, F(10, True), None, "0", CENTER); cell(P, r, 2, SCALE[i].split(" - ")[1])
    cell(P, r, 3, e, F(10, False, BLUE), None, "0.00", CENTER)
    cell(P, r, 4, "Katkı yok — bu boyut modelde hiç etki/karmaşıklık doğurmuyor" if p == 1 else ("Tam katkı" if p == 5 else "Doğrusal ara kademe: (puan − 1) × 1,25"), F(9, False, GREY))
cell(P, 55, 2, "Eşleme doğrusaldır; banka politikası isterse ara kademeler (ör. 2→1,0 · 4→4,0) burada değiştirilebilir. Etki değeri 0–5 tutulduğu için İçsel Risk 0–25 ölçeğinde kalır ve tier eşikleri değişmez.", F(9, False, GREY)); P.merge_cells("B55:D55"); P.row_dimensions[55].height = 30
EFF_P, EFF_V = "Parametreler!$A$50:$A$54", "Parametreler!$C$50:$C$54"
for col, w in zip("ABCDEFG", [9, 58, 24, 30, 14, 10, 10]): P.column_dimensions[col].width = w

# ============================================================ KRİTİKLİK DEĞERLENDİRMESİ
W = wb.create_sheet("Kritiklik Değerlendirmesi", 0)
cKOD, cSORU, cW, cSEL, cPUAN, cEFF, cWT, cEXP, cSP, cL, cV, cX = range(1, 13)
Lc, Vc, Xc = CL(cL), CL(cV), CL(cX)
W.cell(1, 1, "HALKBANK — MRM Kritiklik Değerlendirmesi Hesaplayıcısı (v3)").font = F(16, True, NAVY)
W.cell(2, 1, "Materyalite × Karmaşıklık → İçsel Risk → Tier · sert kurallar · validasyon frekansı · tier-bazlı metrik eşikleri "
             "(PRA SS1/23 Prensip 1.3 · OSFI E-23 · SR 26-2). Ölçek 1–5: 1 = HİÇ ETKİSİ YOK (katkı 0), 5 = YÜKSEK. Yöntemin tam anlatımı: 'Hesaplama Metodolojisi' sayfası.").font = F(9.5, False, GREY)
W.cell(3, 1, "NASIL KULLANILIR: Sarı zeminli hücrelerde dropdown'dan seçim yapın; sağdaki SONUÇ paneli otomatik hesaplanır. Her sorunun anlamı ve 1…5 puan karşılığı "
             "'Açıklama & puanlama rehberi' sütunundadır. Siyah yazılı hücreler formüldür. Ağırlık, puan→etki eşlemesi ve eşikler 'Parametreler' sayfasındadır.").font = F(9.5, True, RED)
for r in (1, 2, 3): W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=cX)
W.row_dimensions[2].height = 28; W.row_dimensions[3].height = 28
for r, lab, ex in [(5, "Model Adı", "IRB PD – Kurumsal Portföy (örnek)"), (6, "Değerlendiren", "2. Hat – MRM Programı"), (7, "Değerlendirme Tarihi", "2026-12-11")]:
    cell(W, r, 1, lab, F(10, True, NAVY)); W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
    cell(W, r, 3, ex, F(10, False, BLUE), INPUT_FILL); W.merge_cells(start_row=r, start_column=3, end_row=r, end_column=7)

dv_scale = DataValidation(type="list", formula1="=Parametreler!$B$42:$B$46", allow_blank=True, showErrorMessage=True, errorTitle="Seçim", error="Listeden seçiniz (1–5).")
dv_o1 = DataValidation(type="list", formula1="=Parametreler!$C$42:$C$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_b1 = DataValidation(type="list", formula1="=Parametreler!$D$42:$D$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_eh = DataValidation(type="list", formula1="=Parametreler!$E$42:$E$43", allow_blank=True, showErrorMessage=True, error="Evet ya da Hayır seçiniz.")
DVS = {"b1": dv_b1, "o1": dv_o1, "eh": dv_eh}
for dv in (dv_scale, dv_o1, dv_b1, dv_eh): W.add_data_validation(dv)

QHDR = ["Kod", "Soru", "Ağırlık", "Seçim (dropdown)", "Puan (1–5)", "Etki değeri (0–5)", "Ağırlıklı etki", "Açıklama & puanlama rehberi (1 = hiç etkisi yok … 5 = yüksek)"]
def qrow(r, prow, code, expl):
    cell(W, r, cKOD, f"=Parametreler!A{prow}", F(10, True))
    cell(W, r, cSORU, f"=Parametreler!B{prow}")
    cell(W, r, cW, f"=Parametreler!C{prow}", fmt="0.00")
    c = cell(W, r, cSEL, SCALE[EX[code] - 1], F(10, False, BLUE), INPUT_FILL); dv_scale.add(c)
    cell(W, r, cPUAN, f'=IF({CL(cSEL)}{r}="","",VALUE(LEFT({CL(cSEL)}{r},1)))', fmt="0", align=CENTER)
    cell(W, r, cEFF, f'=IF({CL(cPUAN)}{r}="","",INDEX({EFF_V},MATCH({CL(cPUAN)}{r},{EFF_P},0)))', fmt="0.00", align=CENTER)
    cell(W, r, cWT, f'=IF({CL(cEFF)}{r}="","",{CL(cW)}{r}*{CL(cEFF)}{r})', fmt="0.00", align=CENTER)
    cell(W, r, cEXP, expl, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = 66

band(W, 9, "MATERYALİTE (S.03.A) — her soru 1 (Hiç etkisi yok) … 5 (Yüksek)", 1, cEXP)
desc_row(W, 10, CATS["Materyalite"], 1, cEXP)
hdr(W, 11, QHDR)
M_ROWS = list(range(12, 17))
for i, r in enumerate(M_ROWS): qrow(r, 5 + i, f"M{i+1}", Q[i][4])
cell(W, 17, cSORU, "Materyalite Skoru (0–5) = Σ Ağırlık × Etki değeri", F(10, True, NAVY)); W.merge_cells(start_row=17, start_column=cSORU, end_row=17, end_column=cEFF)
cell(W, 17, cWT, f'=IF(COUNTBLANK({CL(cSEL)}{M_ROWS[0]}:{CL(cSEL)}{M_ROWS[-1]})>0,"",SUM({CL(cWT)}{M_ROWS[0]}:{CL(cWT)}{M_ROWS[-1]}))', F(10, True), RESULT_FILL, "0.00", CENTER)
cell(W, 17, cEXP, "Beş boyutun ağırlıklı etki ortalaması; 0 = hiçbir boyutta etki yok, 5 = her boyutta yüksek etki.", F(9, False, GREY))

band(W, 19, "KARMAŞIKLIK & BELİRSİZLİK (S.03.B) — her soru 1 (Hiç etkisi yok) … 5 (Yüksek)", 1, cEXP)
desc_row(W, 20, CATS["Karmaşıklık"], 1, cEXP)
hdr(W, 21, QHDR)
K_ROWS = list(range(22, 29))
for i, r in enumerate(K_ROWS): qrow(r, 10 + i, f"K{i+1}", Q[5 + i][4])
cell(W, 29, cSORU, "Karmaşıklık Skoru (0–5) = Σ Ağırlık × Etki değeri", F(10, True, NAVY)); W.merge_cells(start_row=29, start_column=cSORU, end_row=29, end_column=cEFF)
cell(W, 29, cWT, f'=IF(COUNTBLANK({CL(cSEL)}{K_ROWS[0]}:{CL(cSEL)}{K_ROWS[-1]})>0,"",SUM({CL(cWT)}{K_ROWS[0]}:{CL(cWT)}{K_ROWS[-1]}))', F(10, True), RESULT_FILL, "0.00", CENTER)
cell(W, 29, cEXP, "Yedi boyutun ağırlıklı etki ortalaması; 0 = basit/şeffaf/statik, 5 = karmaşık/opak/otonom.", F(9, False, GREY))

band(W, 31, "MODİFİYE & SERT KURALLAR", 1, cEXP)
desc_row(W, 32, CATS["Modifiye"], 1, cEXP)
hdr(W, 33, ["Kod", "Soru", "", "Seçim (dropdown)", "Değer", "", "Kural", "Açıklama & puanlama rehberi"])
MOD_ROWS = {"B1": 34, "O1": 35, "DUZ": 36, "GENAI": 37}
for code, q, ex, dvk, rule, expl in MOD:
    r = MOD_ROWS[code]
    cell(W, r, cKOD, code, F(10, True)); cell(W, r, cSORU, q); cell(W, r, cW, ""); cell(W, r, cEFF, "")
    c = cell(W, r, cSEL, ex, F(10, False, BLUE), INPUT_FILL); DVS[dvk].add(c)
    if code in ("DUZ", "GENAI"): cell(W, r, cPUAN, f'=IF({CL(cSEL)}{r}="Evet",1,IF({CL(cSEL)}{r}="Hayır",0,""))', fmt="0", align=CENTER)
    else: cell(W, r, cPUAN, f'=IF({CL(cSEL)}{r}="","",VALUE(LEFT({CL(cSEL)}{r},1)))', fmt="0", align=CENTER)
    cell(W, r, cWT, rule, F(9, False, GREY)); cell(W, r, cEXP, expl, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = 58
E = CL(cPUAN); S = CL(cSEL)
rB1, rO1, rDUZ, rGEN = (MOD_ROWS[k] for k in ("B1", "O1", "DUZ", "GENAI"))
IN_BLANK = f"COUNTBLANK({S}{M_ROWS[0]}:{S}{M_ROWS[-1]})+COUNTBLANK({S}{K_ROWS[0]}:{S}{K_ROWS[-1]})+COUNTBLANK({S}{rB1}:{S}{rGEN})"

# --- Sonuç paneli
band(W, 9, "SONUÇ (otomatik)", cL, cX)
hdr(W, 10, ["Sonuç", "Değer", "Nasıl hesaplanır?"], cL)
J = Vc
RES = [
 (11, "Eksik seçim sayısı", f"={IN_BLANK}", "0", "Boş bırakılan seçim adedi; 0 olmalı — aksi hâlde nihai tier hesaplanmaz."),
 (12, "Materyalite Skoru (0–5)", f"={CL(cWT)}17", "0.00", "Σ(Ağırlık × Etki değeri), M1…M5. Etki değeri: 1→0 · 2→1,25 · 3→2,5 · 4→3,75 · 5→5 (Parametreler!A50:C54)."),
 (13, "Karmaşıklık Skoru (0–5)", f"={CL(cWT)}29", "0.00", "Σ(Ağırlık × Etki değeri), K1…K7; ağırlıklar Parametreler!C10:C16, toplamı 1,00."),
 (14, "İçsel Risk (Mat × Karm, 0–25)", f'=IF(OR({J}12="",{J}13=""),"",ROUND({J}12*{J}13,2))', "0.00", "Materyalite × Karmaşıklık: etkinin büyüklüğü ile hata olasılığının çarpımı; 2 ondalık yuvarlanır. Her iki blokta 'hiç etkisi yok' seçilirse 0."),
 (15, "Temel Tier (yalnız skordan)", f'=IF({J}26="","",INDEX(Parametreler!$B$27:$B$30,{J}26+1))', None, "İçsel Risk ≥15 → Tier 1 · ≥8 → Tier 2 · ≥3 → Tier 3 · <3 → İhmal Edilebilir (eşikler Parametreler!C21:C23)."),
 (16, "Sert kural: Düzenleyici → min. Tier 2", f'=IF({J}11>0,"",IF({E}{rDUZ}=1,"UYGULANDI","—"))', None, "Düzenleyici/sermaye kullanımı = Evet ise tier en az 2'ye çekilir; temel tier zaten ≥2 ise değişmez."),
 (17, "Sert kural: Tam otonom (O1=3) → min. Tier 2", f'=IF({J}11>0,"",IF({E}{rO1}>=3,"UYGULANDI","—"))', None, "O1 = 3 (karar insan gözetimi olmadan uygulanıyor) ise tier en az 2'ye çekilir."),
 (18, "Sert kural: GenAI/temel model → min. Tier 2", f'=IF({J}11>0,"",IF({E}{rGEN}=1,"UYGULANDI","—"))', None, "GenAI = Evet ise tier en az 2'ye çekilir ve AI/ML ek değerlendirmesi zorunlu olur."),
 (19, "Sert kural: Çok downstream (B1=3) → +1 kademe", f'=IF({J}11>0,"",IF({E}{rB1}>=3,"UYGULANDI","—"))', None, "B1 = 3 ise, min. Tier 2 kuralları uygulandıktan SONRA tier bir kademe yükselir (Tier 1'in üstüne çıkmaz)."),
 (20, "NİHAİ TIER", f'=IF({J}11>0,"Eksik seçim var",INDEX(Parametreler!$B$27:$B$30,{J}30+1))', None, "Sıra: temel tier → min. Tier 2 kuralları → B1 kademe artışı. Hesap ayrıntısı aşağıda."),
 (21, "Risk Sınıfı (PMJ)", f'=IF({J}11>0,"",INDEX(Parametreler!$C$27:$C$30,{J}30+1))', None, "Tier 1 → Sınıf 1 · Tier 2 → Sınıf 2 · Tier 3 → Sınıf 3 · İhmal → Sınıf 4 (PMJ taksonomisi)."),
 (22, "Model Risk Derecesi", f'=IF({J}14="","",IF({J}14>=Parametreler!$C$21,"Yüksek",IF({J}14>=Parametreler!$C$22,"Orta","Düşük")))', None, "Saf skor derecesi: İçsel Risk ≥15 Yüksek · ≥8 Orta · <8 Düşük; sert kurallardan etkilenmez."),
 (23, "Önerilen Validasyon Frekansı", f'=IF({J}11>0,"",INDEX(Parametreler!$D$27:$D$30,{J}30+1))', None, "Tier 1 Yıllık · Tier 2 2 Yıllık · Tier 3 3 Yıllık · İhmal Olay-Tetikli (SR 26-2: materyalite-tetikli döngü de tanımlanabilir)."),
]
for r, lab, f, fmt, how in RES:
    big = r == 20
    cell(W, r, cL, lab, F(11 if big else 10, True, RED if big else NAVY))
    cell(W, r, cV, f, F(12 if big else 10, big), RESULT_FILL, fmt, CENTER)
    cell(W, r, cX, how, F(9, False, "333333"), None, None, WRAP_TOP)
    W.row_dimensions[r].height = max(W.row_dimensions[r].height or 15, 32)
W.row_dimensions[20].height = 36

band(W, 25, "Hesap ayrıntısı (kontrol amaçlı ara değerler)", cL, cX)
DET = [
 (26, "Temel tier indeksi (0=İhmal … 3=Tier 1)", f'=IF({J}14="","",IF({J}14>=Parametreler!$C$21,3,IF({J}14>=Parametreler!$C$22,2,IF({J}14>=Parametreler!$C$23,1,0))))', "İçsel riskin düştüğü bant."),
 (27, "Min. Tier 2 kuralı tetiklendi mi?", f'=IF({J}11>0,"",IF(OR({E}{rDUZ}=1,{E}{rO1}>=3,{E}{rGEN}=1),"Evet","Hayır"))', "Düzenleyici / O1=3 / GenAI kurallarından en az biri."),
 (28, "Kural sonrası indeks", f'=IF({J}26="","",IF({J}27="Evet",MAX({J}26,2),{J}26))', "Tetiklendiyse indeks en az 2 (Tier 2)."),
 (29, "B1 kademe artışı?", f'=IF({J}11>0,"",IF({E}{rB1}>=3,"Evet","Hayır"))', "B1 = 3 ise bir kademe yukarı."),
 (30, "Nihai tier indeksi", f'=IF({J}28="","",IF({J}29="Evet",MIN(3,{J}28+1),{J}28))', "Üst sınır 3 (Tier 1)."),
]
for r, lab, f, how in DET:
    cell(W, r, cL, lab, F(9, False, GREY)); cell(W, r, cV, f, F(9, False, GREY), None, "0", CENTER); cell(W, r, cX, how, F(9, False, GREY))

band(W, 32, "Tier-bazlı izleme eşikleri (nihai tier'a göre)", cL, cX)
for i, (mt, how) in enumerate([("PSI", "Popülasyon stabilitesi — üstü aşım"), ("CSI", "Karakteristik stabilite — üstü aşım"), ("AUC", "Ayrım gücü — altı aşım"), ("Gini", "Ayrım gücü — altı aşım"), ("KS", "Ayrım gücü — altı aşım")]):
    r = 33 + i
    cell(W, r, cL, f"{mt} eşiği", F(10, True, NAVY))
    cell(W, r, cV, f'=IF({J}11>0,"",INDEX(Parametreler!$C$35:$G$38,MATCH({J}20,Parametreler!$B$35:$B$38,0),MATCH("{mt}",Parametreler!$C$34:$G$34,0)))', F(10), RESULT_FILL, "0.00", CENTER)
    cell(W, r, cX, f"{how}; nihai tier satırından okunur (Parametreler!B34:G38). Tier 1 en sıkı eşik.", F(9, False, GREY))

for nm, fill, col in [("Tier 1", "F6DFDC", "B5302A"), ("Tier 2", "F5E7D0", "A9660B"), ("Tier 3", "D9EDE6", "2A7861"), ("İhmal Edilebilir", "E1E6E3", "56635E")]:
    W.conditional_formatting.add(f"{J}20", CellIsRule(operator="equal", formula=[f'"{nm}"'], fill=PatternFill("solid", fgColor=fill), font=Font(name="Arial", bold=True, color=col, size=12)))
W.conditional_formatting.add(f"{J}11", CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor="F6DFDC"), font=Font(name="Arial", bold=True, color="B5302A")))
W.conditional_formatting.add(f"{J}16:{J}19", CellIsRule(operator="equal", formula=['"UYGULANDI"'], font=Font(name="Arial", bold=True, color="A9660B")))
for col, w in zip("ABCDEFGHIJKL", [8, 42, 9, 20, 8, 9, 10, 62, 2, 40, 20, 52]): W.column_dimensions[col].width = w
W.freeze_panes = "A5"
W.page_setup.orientation = "landscape"; W.page_setup.fitToWidth = 1; W.page_setup.fitToHeight = 0; W.sheet_properties.pageSetUpPr.fitToPage = True

# ============================================================ HESAPLAMA METODOLOJİSİ
H = wb.create_sheet("Hesaplama Metodolojisi")
for col, w in zip("ABCDE", [8, 46, 60, 24, 40]): H.column_dimensions[col].width = w
H.cell(1, 1, "HESAPLAMA METODOLOJİSİ — kritiklik skoru ve tier nasıl belirlenir? (v3: 1 = hiç etkisi yok)").font = F(14, True, NAVY)
H.cell(2, 1, "Model riski kritikliği iki boyutun çarpımıyla ölçülür: ETKİ (materyalite: model hata yaparsa ne kadar zarar verir?) × OLASILIK (karmaşıklık: model ne kadar kolay hata yapar ve hata fark edilmez?). "
             "Her soru 1–5 puanlanır; 1 'hiç etkisi yok' demektir ve hesaba 0 katkı yapar — bir modelin bir alt maddede hiç etki doğurmayan niteliği böylece skoru şişirmez. 5 'yüksek'tir, tam katkı yapar. "
             "Çarpım 'İçsel Risk'tir (0–25); eşiklerle Tier'a çevrilir; yönetişim kuralları asgari tier'ı belirler. PRA SS1/23 Prensip 1.3, OSFI E-23 ve SR 26-2 ile uyumludur.").font = F(10)
H.cell(2, 1).alignment = WRAP_TOP; H.merge_cells("A2:E2"); H.row_dimensions[2].height = 84

band(H, 4, "ADIM ADIM HESAPLAMA (son sütun bu dosyadaki mevcut girişlerle CANLI değerdir)", 1, 5)
hdr(H, 5, ["Adım", "Ne yapılır?", "Formül / kural", "Bu dosyadaki değer", "Not"])
KS = "'Kritiklik Değerlendirmesi'"
STEPS = [
 ("1", "Puanlama: her Materyalite ve Karmaşıklık sorusu 1–5 seçilir (1 = hiç etkisi yok, 5 = yüksek); B1 ve O1 0–3; bayraklar Evet/Hayır.", "Puan = seçimin baştaki rakamı (ör. '4 - Önemli' → 4)", f"={KS}!{J}11", "Eksik seçim sayısı 0 olmalı."),
 ("2", "Etki değeri: puan 0–5 ölçeğine çevrilir; 1 puan 0 katkı yapar.", "Etki = (Puan − 1) × 1,25  →  1→0 · 2→1,25 · 3→2,5 · 4→3,75 · 5→5 (Parametreler!A50:C54)", "—", "Eşleme tablosu düzenlenebilir; doğrusal varsayılan."),
 ("3", "Materyalite Skoru: beş etki boyutunun ağırlıklı ortalaması.", "M = 0,30·E(M1) + 0,15·E(M2) + 0,25·E(M3) + 0,20·E(M4) + 0,10·E(M5)", f"={KS}!{J}12", "En yüksek ağırlık risk tutarı (M1) ve karar etkisi (M3)."),
 ("4", "Karmaşıklık Skoru: yedi olasılık/belirsizlik boyutunun ağırlıklı ortalaması.", "K = 0,18·E(K1) + 0,20·E(K2) + 0,12·E(K3) + 0,10·E(K4) + 0,15·E(K5) + 0,10·E(K6) + 0,15·E(K7)", f"={KS}!{J}13", "AI faktörleri (K5 opaklık, K6 yanlılık, K7 otonomi) %40 ağırlık taşır."),
 ("5", "İçsel Risk: etki × olasılık.", "İR = ROUND(M × K, 2)  →  0 … 25", f"={KS}!{J}14", "0 = hiçbir boyutta etki/karmaşıklık yok; 25 = her boyutta yüksek."),
 ("6", "Temel tier: İçsel Risk bantlara ayrılır.", "İR ≥ 15 → Tier 1 · ≥ 8 → Tier 2 · ≥ 3 → Tier 3 · < 3 → İhmal Edilebilir", f"={KS}!{J}15", "Eşikler Parametreler!C21:C23'ten değiştirilebilir."),
 ("7a", "Asgari Tier 2 kuralları (yönetişim gerekçeli).", "Düzenleyici = Evet  VEYA  O1 = 3  VEYA  GenAI = Evet  →  tier = max(tier, Tier 2)", f"={KS}!{J}27", "Skor düşük olsa da bu modeller 'İhmal Edilebilir' sayılamaz."),
 ("7b", "Downstream kademe artışı.", "B1 = 3  →  tier bir kademe yukarı (Tier 1'in üstüne çıkmaz)", f"={KS}!{J}29", "7a'dan SONRA uygulanır; zincirleme etki (SS1/23 1.2)."),
 ("8", "Nihai tier ve türevleri.", "Nihai Tier → Risk Sınıfı (1–4) · Validasyon frekansı · Tier-bazlı metrik eşikleri", f"={KS}!{J}20", "Model Risk Derecesi yalnız İçsel Risk'ten gelir (Yüksek/Orta/Düşük)."),
]
for i, (a, b, c, d, e) in enumerate(STEPS):
    r = 6 + i
    cell(H, r, 1, a, F(10, True, NAVY), None, None, Alignment(horizontal="center", vertical="top"))
    cell(H, r, 2, b, None, None, None, WRAP_TOP); cell(H, r, 3, c, F(9.5), None, None, WRAP_TOP)
    cell(H, r, 4, d, F(10, True), RESULT_FILL, "0.00" if a in ("3", "4", "5") else "0", Alignment(horizontal="center", vertical="top"))
    cell(H, r, 5, e, F(9, False, GREY), None, None, WRAP_TOP)
    if i % 2:
        for cc in (1, 2, 3, 5): H.cell(r, cc).fill = ZEBRA
    H.row_dimensions[r].height = 46

band(H, 16, "NEDEN 1 = HİÇ ETKİSİ YOK → 0? NEDEN ÇARPIM, NEDEN AĞIRLIK?", 1, 5)
WHY = [
 "Sıfır katkı: Eski yaklaşımda en düşük puan (1) bile ağırlık × 1 kadar katkı yapıyordu; hiçbir boyutta etkisi olmayan bir model dahi 1 × 1 = 1 İçsel Risk alıyordu. v3'te '1 - Hiç etkisi yok' seçimi 0 etki değeriyle hesaba girer: bir modelin bir alt maddede hiç etki doğurmayan niteliği skoru şişirmez, 'Orta' ve 'Yüksek' arasındaki fark daha belirgin olur.",
 "Çarpım: Düşük etkili ama çok karmaşık bir model ile yüksek etkili ama basit bir model benzer İçsel Risk'te kalır; her iki boyutta da yüksek olan model (5 × 5 = 25) hızla Tier 1'e çıkar. Çarpım, iki boyutun birlikte büyümesini cezalandırır — risk = etki × olasılık mantığı.",
 "Ağırlıklar: Her boyutun ağırlığı o boyutun bankadaki göreli önemini yansıtır ve bloğun toplamı 1,00'dır; etki değerleri 0–5 tutulduğu için skor 0–5, İçsel Risk 0–25 ölçeğinde kalır ve eski tier eşikleri (15/8/3) geçerliliğini korur.",
 "Sert kurallar: Skor ne olursa olsun düzenleyici kullanım (sermaye, karşılık), tam otonom karar ve GenAI modelleri en az Tier 2 gözetimine tabidir; çok sayıda modeli besleyen (B1=3) modeller bir kademe daha yukarı alınır. Bu, skorlamanın kör noktalarına karşı yönetişim emniyetidir.",
 "Kalibrasyon notu: 0-katkılı ölçekte 'tümü Orta' (3) bir model 2,5 × 2,5 = 6,25 ile Tier 3'e düşer (eski ölçekte 9 → Tier 2). Politika bunu fazla gevşek bulursa Parametreler'de Tier 2 alt sınırı (ör. 6,25) ya da puan→etki eşlemesi (ör. 3→3,0) ayarlanabilir.",
]
for i, t in enumerate(WHY):
    r = 17 + i; cell(H, r, 1, t, None, ZEBRA if i % 2 else None, None, WRAP_TOP); H.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5); H.row_dimensions[r].height = 52

band(H, 23, "TIER BANTLARI VE SONUÇLARI", 1, 5)
hdr(H, 24, ["Tier", "İçsel Risk aralığı", "Anlamı", "Validasyon / onay", "İzleme eşiği (PSI · AUC)"])
TIERS = [
 ("Tier 1", "15 – 25", "Bankanın sermayesini, karşılığını ya da ana kararlarını belirleyen, karmaşık/opak modeller. En yoğun gözetim.", "Yıllık bağımsız validasyon · Model Risk Komitesi onayı", "PSI 0,10 · AUC 0,75"),
 ("Tier 2", "8 – 15", "Önemli etkili ya da düzenleyici/otonom/GenAI nedeniyle asgari Tier 2'ye çekilen modeller.", "2 yılda bir validasyon · Komite onayı", "PSI 0,20 · AUC 0,70"),
 ("Tier 3", "3 – 8", "Sınırlı etkili, görece basit modeller.", "3 yılda bir validasyon · MRM Programı onayı", "PSI 0,25 · AUC 0,65"),
 ("İhmal Edilebilir", "0 – 3", "Çok düşük etkili, basit, bağımsız araçlar (EUC benzeri). Düzenleyici kullanımda bu sınıf seçilemez.", "Olay-tetikli (materyal değişiklik, performans ihlali)", "PSI 0,30 · AUC 0,60"),
]
for i, row in enumerate(TIERS):
    r = 25 + i
    for j, v in enumerate(row): cell(H, r, 1 + j, v, F(10, j == 0), ZEBRA if i % 2 else None, None, WRAP_TOP)
    H.row_dimensions[r].height = 40

band(H, 30, "SINIR ÖRNEKLERİ (0-katkılı ölçekle; sabit örnekler)", 1, 5)
hdr(H, 31, ["Mat", "Karm → İçsel Risk", "Bayraklar", "Temel → Nihai Tier", "Yorum"])
EXS = [
 ("4,56", "2,19 → 9,98", "Düzenleyici = Evet · B1 = 3", "Tier 2 → Tier 1", "Örnek dosya girişleri (IRB PD – Kurumsal Portföy): düzenleyici kuralı değiştirmez (zaten ≥2), B1 kademe artışı Tier 1 yapar."),
 ("2,50", "2,50 → 6,25", "yok", "Tier 3 → Tier 3", "Tüm sorular 'Orta' (3): 0-katkılı ölçekte Tier 3 — bkz. kalibrasyon notu."),
 ("3,75", "3,75 → 14,06", "yok", "Tier 2 → Tier 2", "Tüm sorular 'Önemli' (4): Tier 1 sınırının hemen altında."),
 ("5,00", "5,00 → 25,00", "yok", "Tier 1 → Tier 1", "Tüm sorular 'Yüksek' (5): tavan."),
 ("5,00", "1,25 → 6,25", "yok", "Tier 3 → Tier 3", "Çok yüksek etkili ama tüm karmaşıklık boyutları 'Düşük' (2): basit model Tier 3'te kalır."),
 ("0,00", "0,00 → 0,00", "GenAI = Evet", "İhmal → Tier 2", "Tüm sorular 'Hiç etkisi yok' (1): İçsel Risk 0; GenAI asgari Tier 2."),
 ("0,00", "0,00 → 0,00", "GenAI = Evet · B1 = 3", "İhmal → Tier 1", "Asgari Tier 2 + downstream kademe artışı = Tier 1."),
 ("0,00", "0,00 → 0,00", "yok", "İhmal → İhmal", "Hiçbir kural yok: İhmal Edilebilir · Sınıf 4 · Olay-Tetikli."),
]
for i, row in enumerate(EXS):
    r = 32 + i
    for j, v in enumerate(row): cell(H, r, 1 + j, v, F(10, j == 3), ZEBRA if i % 2 else None, None, WRAP_TOP)
    H.row_dimensions[r].height = 32
cell(H, 41, 1, "Kaynak: MRM Konsolu simülasyonu scoreCrit() (ağırlıklar, eşikler, sert kurallar); puan→etki eşlemesi v3'te Excel'e eklendi. PRA SS1/23 §1.3 'Risk-based model tiering should be used to prioritise validation activities and other risk controls through the model lifecycle…'; OSFI E-23 (2027) risk-bazlı yaklaşım; SR 26-2 (Fed/OCC/FDIC, Nisan 2026 — SR 11-7'nin yerini aldı).", F(9, False, GREY), None, None, WRAP_TOP)
H.merge_cells("A41:E41"); H.row_dimensions[41].height = 44
H.page_setup.orientation = "landscape"; H.page_setup.fitToWidth = 1; H.page_setup.fitToHeight = 0; H.sheet_properties.pageSetUpPr.fitToPage = True

# ============================================================ KURALLAR & DAYANAK
A = wb.create_sheet("Kurallar & Dayanak")
A.column_dimensions["A"].width = 30; A.column_dimensions["B"].width = 110
A.cell(1, 1, "KURALLAR & DAYANAK — özet kurallar, kaynaklar, Archer karşılığı").font = F(14, True, NAVY)
rows = [
 ("Amaç", "Model Risk Yönetimi'nde her modelin kritiklik tier'ını (Tier 1/2/3/İhmal Edilebilir), risk sınıfını ve validasyon frekansını standart bir skorlamayla belirlemek."),
 ("Ölçek", "Her soru 1–5: 1 = Hiç etkisi yok · 2 = Düşük · 3 = Orta · 4 = Önemli · 5 = Yüksek. Hesapta etki değeri kullanılır: 1→0 · 2→1,25 · 3→2,5 · 4→3,75 · 5→5."),
 ("Materyalite skoru", "Σ(ağırlık × etki değeri), M1…M5; ağırlıklar 0,30 / 0,15 / 0,25 / 0,20 / 0,10 (Σ = 1,00). Aralık 0–5."),
 ("Karmaşıklık skoru", "Σ(ağırlık × etki değeri), K1…K7; ağırlıklar 0,18 / 0,20 / 0,12 / 0,10 / 0,15 / 0,10 / 0,15 (Σ = 1,00). Aralık 0–5."),
 ("İçsel Risk", "Materyalite × Karmaşıklık, 0–25 aralığı, 2 ondalık yuvarlama."),
 ("Temel Tier", "İçsel Risk ≥ 15 → Tier 1 · ≥ 8 → Tier 2 · ≥ 3 → Tier 3 · < 3 → İhmal Edilebilir (eşikler Parametreler sayfasında)."),
 ("Sert kural 1", "Düzenleyici / sermaye kullanımı = Evet → minimum Tier 2; 'İhmal Edilebilir' seçilemez."),
 ("Sert kural 2", "Tam otonom karar (O1 = 3) → minimum Tier 2."),
 ("Sert kural 3", "GenAI / temel model = Evet → minimum Tier 2; AI/ML ek değerlendirme zorunlu."),
 ("Sert kural 4", "Downstream bağımlılık B1 = 3 → tier bir kademe yükselir (Tier 1'in üstüne çıkmaz). Sıra: önce min. Tier 2 kuralları, sonra B1."),
 ("Model Risk Derecesi", "İçsel Risk ≥ 15 Yüksek · ≥ 8 Orta · < 8 Düşük (tier'dan bağımsız)."),
 ("Risk Sınıfı (PMJ)", "Tier 1 → Sınıf 1 · Tier 2 → Sınıf 2 · Tier 3 → Sınıf 3 · İhmal Edilebilir → Sınıf 4."),
 ("Validasyon frekansı", "Tier 1 → Yıllık · Tier 2 → 2 Yıllık · Tier 3 → 3 Yıllık · İhmal → Olay-Tetikli; SR 26-2 uyarınca 'Materyalite-Tetikli' seçeneği tanımlanabilir."),
 ("Metrik eşikleri", "Nihai tier'a göre PSI/CSI/AUC/Gini/KS izleme eşikleri (Tier 1 en sıkı)."),
 ("Eksik seçim", "Tüm sorular yanıtlanmadan Nihai Tier hesaplanmaz; 'Eksik seçim sayısı' kırmızıya döner."),
 ("Doğrulama örneği", "Örnek girişler (IRB PD – Kurumsal Portföy: M=5,4,5,5,3 · K=3,4,3,4,2,2,1 · B1=3 · O1=0 · Düzenleyici=Evet · GenAI=Hayır) → Materyalite 4,56 · Karmaşıklık 2,19 · İçsel Risk 9,98 · Temel Tier 2 → B1=3 ile Tier 1 · Sınıf 1 · Derece Orta · Yıllık."),
 ("Simülasyonla fark", "MRM Konsolu simülasyonu puanı doğrudan (1→1 … 5→5) kullanır; bu Excel v3'te 1 = hiç etkisi yok → 0 eşlemesi uygulanır. Bankanın benimsediği ölçek simülasyona ve Archer konfigürasyonuna da taşınmalıdır."),
 ("Dayanak", "PRA SS1/23 Prensip 1.3 'Risk-based model tiering…' · OSFI E-23 (2027) risk-bazlı yaklaşım · SR 26-2 (Fed/OCC/FDIC, Nis 2026; SR 11-7'nin yerini aldı) · EU AI Act md.14-15 (otonomi, GenAI sağlamlığı)."),
 ("Archer karşılığı", "Questionnaire (12 puanlı soru + 4 bayrak; 'help text' = bu dosyadaki açıklama sütunu) + hesaplanan alanlar (Etki değeri, Materyalite, Karmaşıklık, İçsel Risk, Tier) + Values List (Tier, Risk Sınıfı, Frekans) + Notifications (tier değişiminde)."),
 ("Bakım", "Ağırlık, puan→etki eşlemesi, eşik, frekans ve liste değerleri yalnız 'Parametreler' sayfasından değiştirilir; Σ ağırlık kontrolü 'OK' olmalıdır."),
]
for i, (k, v) in enumerate(rows):
    r = 3 + i
    cell(A, r, 1, k, F(10, True, NAVY)); c = cell(A, r, 2, v); c.alignment = WRAP_TOP
    if i % 2: A.cell(r, 1).fill = ZEBRA; A.cell(r, 2).fill = ZEBRA

wb.save(OUT)
print("saved", OUT, wb.sheetnames)
