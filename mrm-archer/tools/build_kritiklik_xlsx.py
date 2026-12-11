# -*- coding: utf-8 -*-
"""Kritiklik Değerlendirmesi hesaplayıcısı (Excel) — MRM Konsolu 'Kritiklik Değerlendirmesi'
ekranındaki skorlama mantığının birebir formül karşılığı.
Çalıştırma: /usr/bin/python3.13 mrm-archer/tools/build_kritiklik_xlsx.py
Ardından formüllerin hesaplanması için recalc (LibreOffice) gerekir."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter

OUT = "/home/user/rrr/mrm-archer/Kritiklik_Degerlendirmesi_Hesaplayici.xlsx"
NAVY, RED, GREY = "004A93", "E2001A", "666666"
INPUT_FILL = PatternFill("solid", fgColor="FFFF00")   # doldurulacak hücre
BAND_FILL = PatternFill("solid", fgColor=NAVY)
ZEBRA = PatternFill("solid", fgColor="F5F5F5")
RESULT_FILL = PatternFill("solid", fgColor="E8EEF7")
thin = Side(style="thin", color="C8CED6")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)

def F(sz=10, b=False, color="000000", i=False):
    return Font(name="Arial", size=sz, bold=b, color=color, italic=i)

def band(ws, row, text, c1=1, c2=6):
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

wb = Workbook()

# ============================================================ PARAMETRELER
P = wb.active; P.title = "Parametreler"
P.cell(1, 1, "PARAMETRELER — ağırlıklar, eşikler, listeler").font = F(14, True, NAVY)
P.cell(2, 1, "Bu sayfadaki değerler MRM Konsolu simülasyonundaki WEIGHTS / TIER_THRESH / FREQ tanımlarıyla birebir aynıdır. "
             "Mavi yazılı hücreler politika değişikliğinde düzenlenebilir; 'Kritiklik Değerlendirmesi' sayfası buradan okur.").font = F(9, False, GREY)
band(P, 3, "AĞIRLIKLAR (Σ her blokta 1,00 olmalı)", 1, 4)
hdr(P, 4, ["Kod", "Soru", "Ağırlık", "Blok"])
Q = [
 ("M1", "Risk tutarı / portföy büyüklüğü / bilanço etkisi", .30, "Materyalite"),
 ("M2", "Etkilenen müşteri / işlem sayısı", .15, "Materyalite"),
 ("M3", "Kararlara etki (fiyatlama/karşılık/sermaye/onay)", .25, "Materyalite"),
 ("M4", "Ödeme gücü / yasal sermaye / finansal raporlama etkisi", .20, "Materyalite"),
 ("M5", "İtibar / müşteri / davranışsal etki", .10, "Materyalite"),
 ("K1", "Girdi veri niteliği/kalitesi (alternatif/yapılandırılmamış?)", .18, "Karmaşıklık"),
 ("K2", "Metodoloji / varsayım karmaşıklığı", .20, "Karmaşıklık"),
 ("K3", "Uygulama bütünlüğü / entegrasyon karmaşıklığı", .12, "Karmaşıklık"),
 ("K4", "Kullanım sıklığı ve yaygınlığı", .10, "Karmaşıklık"),
 ("K5", "Açıklanabilirlik / şeffaflık / yorumlanabilirlik (opaklık)", .15, "Karmaşıklık"),
 ("K6", "Tasarımcı / veri yanlılığı potansiyeli", .10, "Karmaşıklık"),
 ("K7", "Otonomi / dinamik yeniden kalibrasyon", .15, "Karmaşıklık"),
]
for i, (k, q, w, blk) in enumerate(Q):
    r = 5 + i
    cell(P, r, 1, k, F(10, True)); cell(P, r, 2, q); cell(P, r, 3, w, F(10, False, "0000FF"), fmt="0.00"); cell(P, r, 4, blk)
cell(P, 17, 2, "Σ Materyalite ağırlıkları", F(10, True)); cell(P, 17, 3, "=SUM(C5:C9)", fmt="0.00"); cell(P, 17, 4, '=IF(ROUND(C17,4)=1,"OK","HATA: Σ=1,00 olmalı")')
cell(P, 18, 2, "Σ Karmaşıklık ağırlıkları", F(10, True)); cell(P, 18, 3, "=SUM(C10:C16)", fmt="0.00"); cell(P, 18, 4, '=IF(ROUND(C18,4)=1,"OK","HATA: Σ=1,00 olmalı")')

band(P, 20, "TIER EŞİKLERİ — İçsel Risk (Materyalite × Karmaşıklık, 1–25)", 1, 4)
for r, (lab, v, note) in zip((21, 22, 23), [("Tier 1 alt sınır (≥)", 15, "Model Risk Derecesi: Yüksek"), ("Tier 2 alt sınır (≥)", 8, "Derece: Orta"), ("Tier 3 alt sınır (≥)", 3, "altı: İhmal Edilebilir · Derece: Düşük")]):
    cell(P, r, 2, lab, F(10, True)); cell(P, r, 3, v, F(10, False, "0000FF"), fmt="0.00"); cell(P, r, 4, note)

band(P, 25, "TIER SIRASI → RİSK SINIFI (PMJ) → VALİDASYON FREKANSI", 1, 4)
hdr(P, 26, ["İndeks", "Tier", "Risk Sınıfı (PMJ)", "Önerilen Validasyon Frekansı"])
for i, (t, s, f) in enumerate([("İhmal Edilebilir", "Sınıf 4", "Olay-Tetikli"), ("Tier 3", "Sınıf 3", "3 Yıllık"), ("Tier 2", "Sınıf 2", "2 Yıllık"), ("Tier 1", "Sınıf 1", "Yıllık")]):
    r = 27 + i; cell(P, r, 1, i); cell(P, r, 2, t, F(10, True)); cell(P, r, 3, s); cell(P, r, 4, f, F(10, False, "0000FF"))
cell(P, 31, 2, "Not: SR 26-2 materyalite bazlı döngüye izin verir; frekans sütunu politikaya göre 'Materyalite-Tetikli' olarak da düzenlenebilir.", F(9, False, GREY))
P.merge_cells("B31:D31")

band(P, 33, "TIER-BAZLI İZLEME METRİK EŞİKLERİ", 1, 7)
hdr(P, 34, ["", "Tier", "PSI", "CSI", "AUC", "Gini", "KS"])
TT = [("Tier 1", .10, .10, .75, .50, .35), ("Tier 2", .20, .20, .70, .42, .30), ("Tier 3", .25, .25, .65, .38, .28), ("İhmal Edilebilir", .30, .30, .60, .35, .25)]
for i, row in enumerate(TT):
    r = 35 + i; cell(P, r, 2, row[0], F(10, True))
    for j, v in enumerate(row[1:]):
        cell(P, r, 3 + j, v, F(10, False, "0000FF"), fmt="0.00")

band(P, 40, "DROPDOWN LİSTELERİ (giriş hücrelerinin seçenekleri)", 1, 5)
hdr(P, 41, ["", "1–5 Ölçeği (M/K soruları)", "O1 – Otonomi düzeyi", "B1 – Downstream bağımlılık", "Evet / Hayır"])
SCALE = ["1 - Çok Düşük", "2 - Düşük", "3 - Orta", "4 - Yüksek", "5 - Çok Yüksek"]
O1L = ["0 - İnsan onaylı", "1 - Karar destek", "2 - Yarı otonom", "3 - Tam otonom"]
B1L = ["0 - Yok", "1 - Az", "2 - Orta", "3 - Çok"]
EHL = ["Evet", "Hayır"]
for i, v in enumerate(SCALE): cell(P, 42 + i, 2, v)
for i, v in enumerate(O1L): cell(P, 42 + i, 3, v)
for i, v in enumerate(B1L): cell(P, 42 + i, 4, v)
for i, v in enumerate(EHL): cell(P, 42 + i, 5, v)
for col, w in zip("ABCDEFG", [9, 58, 24, 30, 14, 10, 10]): P.column_dimensions[col].width = w

# ============================================================ KRİTİKLİK DEĞERLENDİRMESİ
W = wb.create_sheet("Kritiklik Değerlendirmesi", 0)
W.cell(1, 1, "HALKBANK — MRM Kritiklik Değerlendirmesi Hesaplayıcısı").font = F(16, True, NAVY)
W.cell(2, 1, "Materyalite × Karmaşıklık → İçsel Risk → Tier · sert kurallar · validasyon frekansı · tier-bazlı metrik eşikleri "
             "(PRA SS1/23 Prensip 1.3 · OSFI E-23 · SR 26-2). MRM Konsolu 'Kritiklik Değerlendirmesi' ekranıyla aynı mantık.").font = F(9.5, False, GREY)
W.cell(3, 1, "NASIL KULLANILIR: Sarı zeminli hücrelerde dropdown'dan seçim yapın; sağdaki SONUÇ paneli otomatik hesaplanır. "
             "Siyah yazılı hücreler formüldür, değiştirmeyin. Ağırlık/eşik politikası 'Parametreler' sayfasındadır.").font = F(9.5, True, RED)
for r in (1, 2, 3): W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=9)

for r, lab, ex in [(5, "Model Adı", "IRB PD – Kurumsal Portföy (örnek)"), (6, "Değerlendiren", "2. Hat – MRM Programı"), (7, "Değerlendirme Tarihi", "2026-12-11")]:
    cell(W, r, 1, lab, F(10, True, NAVY)); W.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
    cell(W, r, 3, ex, F(10, False, "0000FF"), INPUT_FILL); W.merge_cells(start_row=r, start_column=3, end_row=r, end_column=6)

# --- Materyalite
band(W, 9, "MATERYALİTE (S.03.A) — her soru 1 (Çok Düşük) … 5 (Çok Yüksek)")
hdr(W, 10, ["Kod", "Soru", "Ağırlık", "Seçim (dropdown)", "Puan", "Ağırlıklı Puan"])
EX = {"M1": 5, "M2": 4, "M3": 5, "M4": 5, "M5": 3, "K1": 3, "K2": 4, "K3": 3, "K4": 4, "K5": 2, "K6": 2, "K7": 1}
dv_scale = DataValidation(type="list", formula1="=Parametreler!$B$42:$B$46", allow_blank=True, showErrorMessage=True, errorTitle="Seçim", error="Listeden seçiniz (1–5).")
dv_o1 = DataValidation(type="list", formula1="=Parametreler!$C$42:$C$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_b1 = DataValidation(type="list", formula1="=Parametreler!$D$42:$D$45", allow_blank=True, showErrorMessage=True, error="Listeden seçiniz (0–3).")
dv_eh = DataValidation(type="list", formula1="=Parametreler!$E$42:$E$43", allow_blank=True, showErrorMessage=True, error="Evet ya da Hayır seçiniz.")
for dv in (dv_scale, dv_o1, dv_b1, dv_eh): W.add_data_validation(dv)

def qrow(r, prow, code):
    cell(W, r, 1, f"=Parametreler!A{prow}", F(10, True))
    cell(W, r, 2, f"=Parametreler!B{prow}")
    cell(W, r, 3, f"=Parametreler!C{prow}", fmt="0.00")
    c = cell(W, r, 4, SCALE[EX[code] - 1], F(10, False, "0000FF"), INPUT_FILL); dv_scale.add(c)
    cell(W, r, 5, f'=IF(D{r}="","",VALUE(LEFT(D{r},1)))', fmt="0")
    cell(W, r, 6, f'=IF(E{r}="","",C{r}*E{r})', fmt="0.00")

for i in range(5): qrow(11 + i, 5 + i, f"M{i+1}")
cell(W, 16, 2, "Materyalite Skoru (1–5)", F(10, True, NAVY)); W.merge_cells("B16:E16")
cell(W, 16, 6, '=IF(COUNTBLANK(D11:D15)>0,"",SUM(F11:F15))', F(10, True), RESULT_FILL, "0.00")

# --- Karmaşıklık
band(W, 18, "KARMAŞIKLIK & BELİRSİZLİK (S.03.B) — AI faktörleri dahil")
hdr(W, 19, ["Kod", "Soru", "Ağırlık", "Seçim (dropdown)", "Puan", "Ağırlıklı Puan"])
for i in range(7): qrow(20 + i, 10 + i, f"K{i+1}")
cell(W, 27, 2, "Karmaşıklık Skoru (1–5)", F(10, True, NAVY)); W.merge_cells("B27:E27")
cell(W, 27, 6, '=IF(COUNTBLANK(D20:D26)>0,"",SUM(F20:F26))', F(10, True), RESULT_FILL, "0.00")

# --- Modifiye & sert kurallar
band(W, 29, "MODİFİYE & SERT KURALLAR")
hdr(W, 30, ["Kod", "Soru", "", "Seçim (dropdown)", "Değer", "Kural"])
MOD = [
 (31, "B1", "Downstream (beslenen) model / karar bağımlılığı (0–3)", "3 - Çok", dv_b1, "B1 = 3 → tier bir kademe yükselir"),
 (32, "O1", "İnsan gözetimi olmadan otomatik karara girme (0–3)", "0 - İnsan onaylı", dv_o1, "O1 = 3 (tam otonom) → min. Tier 2"),
 (33, "DUZ", "Düzenleyici / sermaye kullanımı (IRB, İSEDES, TFRS9, piyasa/AMA)", "Evet", dv_eh, "Evet → min. Tier 2 ('İhmal Edilebilir' seçilemez)"),
 (34, "GENAI", "GenAI / temel model", "Hayır", dv_eh, "Evet → min. Tier 2 + AI/ML ek değerlendirme zorunlu"),
]
for r, code, q, ex, dv, rule in MOD:
    cell(W, r, 1, code, F(10, True)); cell(W, r, 2, q); cell(W, r, 3, "")
    c = cell(W, r, 4, ex, F(10, False, "0000FF"), INPUT_FILL); dv.add(c)
    if code in ("DUZ", "GENAI"):
        cell(W, r, 5, f'=IF(D{r}="Evet",1,IF(D{r}="Hayır",0,""))', fmt="0")
    else:
        cell(W, r, 5, f'=IF(D{r}="","",VALUE(LEFT(D{r},1)))', fmt="0")
    cell(W, r, 6, rule, F(9, False, GREY))

# --- Sonuç paneli (H/I)
band(W, 9, "SONUÇ (otomatik)", 8, 9)
RES = [
 (10, "Eksik seçim sayısı", "=COUNTBLANK(D11:D15)+COUNTBLANK(D20:D26)+COUNTBLANK(D31:D34)", "0"),
 (11, "Materyalite Skoru", "=F16", "0.00"),
 (12, "Karmaşıklık Skoru", "=F27", "0.00"),
 (13, "İçsel Risk (Mat × Karm, 1–25)", '=IF(OR(I11="",I12=""),"",ROUND(I11*I12,2))', "0.00"),
 (14, "Temel Tier (yalnız skordan)", '=IF(I25="","",INDEX(Parametreler!$B$27:$B$30,I25+1))', None),
 (15, "Sert kural: Düzenleyici → min. Tier 2", '=IF(I10>0,"",IF(E33=1,"UYGULANDI","—"))', None),
 (16, "Sert kural: Tam otonom (O1=3) → min. Tier 2", '=IF(I10>0,"",IF(E32>=3,"UYGULANDI","—"))', None),
 (17, "Sert kural: GenAI/temel model → min. Tier 2", '=IF(I10>0,"",IF(E34=1,"UYGULANDI","—"))', None),
 (18, "Sert kural: Çok downstream (B1=3) → +1 kademe", '=IF(I10>0,"",IF(E31>=3,"UYGULANDI","—"))', None),
 (19, "NİHAİ TIER", '=IF(I10>0,"Eksik seçim var",INDEX(Parametreler!$B$27:$B$30,I29+1))', None),
 (20, "Risk Sınıfı (PMJ)", '=IF(I10>0,"",INDEX(Parametreler!$C$27:$C$30,I29+1))', None),
 (21, "Model Risk Derecesi", '=IF(I13="","",IF(I13>=Parametreler!$C$21,"Yüksek",IF(I13>=Parametreler!$C$22,"Orta","Düşük")))', None),
 (22, "Önerilen Validasyon Frekansı", '=IF(I10>0,"",INDEX(Parametreler!$D$27:$D$30,I29+1))', None),
]
for r, lab, f, fmt in RES:
    big = r == 19
    cell(W, r, 8, lab, F(11 if big else 10, True, NAVY if not big else RED))
    cell(W, r, 9, f, F(12 if big else 10, big), RESULT_FILL, fmt, Alignment(horizontal="center", vertical="center"))
W.row_dimensions[19].height = 26

band(W, 24, "Hesap ayrıntısı (kontrol amaçlı)", 8, 9)
DET = [
 (25, "Temel tier indeksi (0=İhmal … 3=Tier 1)", '=IF(I13="","",IF(I13>=Parametreler!$C$21,3,IF(I13>=Parametreler!$C$22,2,IF(I13>=Parametreler!$C$23,1,0))))'),
 (26, "Min. Tier 2 kuralı tetiklendi mi?", '=IF(I10>0,"",IF(OR(E33=1,E32>=3,E34=1),"Evet","Hayır"))'),
 (27, "Kural sonrası indeks", '=IF(I25="","",IF(I26="Evet",MAX(I25,2),I25))'),
 (28, "B1 kademe artışı?", '=IF(I10>0,"",IF(E31>=3,"Evet","Hayır"))'),
 (29, "Nihai tier indeksi", '=IF(I27="","",IF(I28="Evet",MIN(3,I27+1),I27))'),
]
for r, lab, f in DET:
    cell(W, r, 8, lab, F(9, False, GREY)); cell(W, r, 9, f, F(9, False, GREY), None, "0", Alignment(horizontal="center"))

band(W, 31, "Tier-bazlı izleme eşikleri (nihai tier'a göre)", 8, 9)
for i, mt in enumerate(["PSI", "CSI", "AUC", "Gini", "KS"]):
    r = 32 + i
    cell(W, r, 8, f"{mt} eşiği", F(10, True, NAVY))
    cell(W, r, 9, f'=IF(I10>0,"",INDEX(Parametreler!$C$35:$G$38,MATCH(I19,Parametreler!$B$35:$B$38,0),MATCH("{mt}",Parametreler!$C$34:$G$34,0)))', F(10), RESULT_FILL, "0.00", Alignment(horizontal="center"))

# koşullu biçimlendirme: nihai tier rengi
rng = "I19"
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 1"'], fill=PatternFill("solid", fgColor="F6DFDC"), font=Font(name="Arial", bold=True, color="B5302A", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 2"'], fill=PatternFill("solid", fgColor="F5E7D0"), font=Font(name="Arial", bold=True, color="A9660B", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Tier 3"'], fill=PatternFill("solid", fgColor="D9EDE6"), font=Font(name="Arial", bold=True, color="2A7861", size=12)))
W.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"İhmal Edilebilir"'], fill=PatternFill("solid", fgColor="E1E6E3"), font=Font(name="Arial", bold=True, color="56635E", size=12)))
W.conditional_formatting.add("I10", CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor="F6DFDC"), font=Font(name="Arial", bold=True, color="B5302A")))
W.conditional_formatting.add("I15:I18", CellIsRule(operator="equal", formula=['"UYGULANDI"'], font=Font(name="Arial", bold=True, color="A9660B")))

for col, w in zip("ABCDEFGHI", [8, 56, 9, 20, 7, 14, 3, 40, 22]): W.column_dimensions[col].width = w
W.freeze_panes = "A5"

# ============================================================ AÇIKLAMA
A = wb.create_sheet("Açıklama")
A.column_dimensions["A"].width = 30; A.column_dimensions["B"].width = 110
A.cell(1, 1, "AÇIKLAMA — hesaplama kuralları, kaynaklar, Archer karşılığı").font = F(14, True, NAVY)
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
 ("Doğrulama örneği", "Örnek girişler (IRB PD – Kurumsal Portföy: M=5,4,5,5,3 · K=3,4,3,4,2,2,1 · B1=3 · O1=0 · Düzenleyici=Evet · GenAI=Hayır) → Materyalite 4,65 · Karmaşıklık 2,75 · İçsel Risk 12,79 · Temel Tier 2 → Düzenleyici kuralı (zaten ≥2) → B1=3 ile Tier 1 · Sınıf 1 · Derece Orta · Yıllık. Simülasyondaki MDL-0001 ile aynı."),
 ("Dayanak", "PRA SS1/23 Prensip 1.3: 'Risk-based model tiering should be used to prioritise validation activities and other risk controls through the model lifecycle…' · OSFI E-23 (2027) risk-bazlı yaklaşım · SR 26-2 (Fed/OCC/FDIC, Nis 2026; SR 11-7'nin yerini aldı) — model riskinin bireysel ve toplulaştırılmış değerlendirmesi, materyalite bazlı validasyon döngüsü."),
 ("Archer karşılığı", "Questionnaire (12 puanlı soru + 4 bayrak) + hesaplanan alanlar (Materyalite, Karmaşıklık, İçsel Risk, Tier) + Values List (Tier, Risk Sınıfı, Frekans) + Notifications (tier değişiminde). Bu Excel, Archer konfigürasyonunun iş kuralı referansıdır."),
 ("Bakım", "Ağırlık, eşik, frekans ve liste değerleri yalnız 'Parametreler' sayfasından değiştirilir; Σ ağırlık kontrolü 'OK' olmalıdır."),
]
for i, (k, v) in enumerate(rows):
    r = 3 + i
    cell(A, r, 1, k, F(10, True, NAVY)); c = cell(A, r, 2, v); c.alignment = Alignment(wrap_text=True, vertical="top")
    if i % 2: A.cell(r, 1).fill = ZEBRA; A.cell(r, 2).fill = ZEBRA

wb.save(OUT)
print("saved", OUT)
