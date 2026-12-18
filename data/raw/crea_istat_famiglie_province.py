from pathlib import Path
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

# ==============================================================================
# 1. PERCORSI FILE
# ==============================================================================
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FILE_ELENCO = PROJECT_ROOT / "data" / "raw" / "istat" / "Elenco_Province_Uts.xlsx"
FILE_POPOLAZIONE = PROJECT_ROOT / "data" / "raw" / "istat" / "popolazione_province_2025.xlsx"
FILE_CONSUMO = PROJECT_ROOT / "data" / "raw" / "terna" / "consumo_2025.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "ISTAT_famiglie_province_2025.xlsx"

# ==============================================================================
# 2. LETTURA DATI NORMALIZZATI
# ==============================================================================
el = pd.read_excel(
    FILE_ELENCO, sheet_name="Province_Uts", keep_default_na=False
)
pop = pd.read_excel(
    FILE_POPOLAZIONE, sheet_name="Popolazione_province"
)
cons = pd.read_excel(FILE_CONSUMO, sheet_name="Sheet1", header=2)

name_map = {
    "Reggio Nell'Emilia": "Reggio nell'Emilia",
    "Pesaro E Urbino": "Pesaro e Urbino",
    "Reggio Di Calabria": "Reggio Calabria",
    "Aosta": "Valle d'Aosta/Vallée d'Aoste",
}
cons["Provincia_norm"] = cons["Provincia"].str.strip().replace(name_map)
dom = cons.loc[cons["Settore"] == "Domestico", ["Provincia_norm", "Sum of Consumi (GWh)"]]

df = el.merge(
    pop[["cod_prov_storico", "popolazione_residente"]],
    left_on="Codice Provincia (storico)",
    right_on="cod_prov_storico",
    how="left",
    validate="one_to_one",
)
df = df.merge(
    dom,
    left_on="Provincia/Uts",
    right_on="Provincia_norm",
    how="left",
    validate="one_to_one",
)

df = pd.DataFrame({
    "Cod. Storico": pd.to_numeric(df["Codice Provincia (storico)"], errors="coerce").astype("Int64"),
    "Cod. ISTAT": pd.to_numeric(df["Codice Provincia/Uts"], errors="coerce").astype("Int64"),
    "Sigla": df["Sigla automobilistica"],
    "Provincia / UTS": df["Provincia/Uts"],
    "Regione": df["Regione"],
    "Ripartizione": df["Ripartizione geografica"],
    "Popolazione (2025)": pd.to_numeric(df["popolazione_residente"], errors="coerce").astype("Int64"),
    "Consumi Domestico (GWh)": pd.to_numeric(df["Sum of Consumi (GWh)"], errors="coerce"),
})

missing = df[df[["Cod. Storico", "Cod. ISTAT", "Popolazione (2025)", "Consumi Domestico (GWh)"]].isna().any(axis=1)]
if len(missing):
    raise ValueError(f"Province con dati mancanti: {missing['Provincia / UTS'].tolist()}")

df["Cod. Storico"] = df["Cod. Storico"].astype(int)
df["Cod. ISTAT"] = df["Cod. ISTAT"].astype(int)
df["Popolazione (2025)"] = df["Popolazione (2025)"].astype(int)
if len(df) != 107:
    raise ValueError(f"Attese 107 province, trovate {len(df)}")
df = df.sort_values("Popolazione (2025)", ascending=False).reset_index(drop=True)

# ==============================================================================
# 3. CREAZIONE WORKBOOK EXCEL
# ==============================================================================
wb = openpyxl.Workbook()

# Stili
dark_fill = PatternFill("solid", fgColor="1F3A3D")
sub_fill = PatternFill("solid", fgColor="2E5256")
zebra_fill = PatternFill("solid", fgColor="F4F7F7")
white_fill = PatternFill("solid", fgColor="FFFFFF")
input_fill = PatternFill("solid", fgColor="FFF9E6")
total_fill = PatternFill("solid", fgColor="DCE7E8")
accent_fill = PatternFill("solid", fgColor="E8F0F0")

font_title = Font(name="Calibri", size=14, bold=True, color="1F3A3D")
font_sub = Font(name="Calibri", size=10, italic=True, color="4A5E61")
font_hdr = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
font_row = Font(name="Calibri", size=10, color="1E292B")
font_bold = Font(name="Calibri", size=10, bold=True, color="1E292B")
font_input = Font(name="Calibri", size=10, bold=True, color="8A6D00")
font_tot = Font(name="Calibri", size=10, bold=True, color="1F3A3D")

thin = Side(border_style="thin", color="CBD5D6")
border_cell = Border(left=thin, right=thin, top=thin, bottom=thin)

# ---------------- Foglio 1: Parametri ----------------
ws_p = wb.active
ws_p.title = "Parametri"
ws_p.views.sheetView[0].showGridLines = True

ws_p["A1"] = "Parametri e Istruzioni — Famiglie per Provincia (ISTAT)"
ws_p["A1"].font = font_title
ws_p["A2"] = (
    "Dimensione media stimata da ISTAT (Previsioni popolazione e famiglie,"
    " base 1° gennaio 2025)"
)
ws_p["A2"].font = font_sub

ws_p["A3"] = "Componenti medi per famiglia (Italia 2025)"
ws_p["A3"].font = font_bold
ws_p["A3"].fill = accent_fill
ws_p["A3"].border = border_cell
ws_p["B3"] = 2.20
ws_p["B3"].font = font_input
ws_p["B3"].fill = input_fill
ws_p["B3"].border = border_cell
ws_p["B3"].number_format = "0.00"
ws_p["B3"].alignment = Alignment(horizontal="right", vertical="center")

ws_p["A5"] = "Come inserire i dati ufficiali ISTAT:"
ws_p["A5"].font = Font(name="Calibri", size=11, bold=True, color="1F3A3D")
istruzioni = [
    (
        "1. Vai su IstatData (https://esploradati.istat.it/) o Demo ISTAT"
        " (https://demo.istat.it/) nella sezione Popolazione e famiglie."
    ),
    (
        "2. Esporta in CSV/Excel la tavola delle famiglie residenti per"
        " provincia (107 province / UTS)."
    ),
    (
        "3. Incolla i valori ufficiali nella colonna gialla 'Famiglie ISTAT"
        " (dato reale)' del foglio 'Famiglie_Province'."
    ),
    (
        "4. Tutte le metriche reali (componenti medi per famiglia e consumo"
        " domestico kWh/famiglia) si aggiorneranno automaticamente."
    ),
    (
        "5. Fino all'inserimento dei dati ufficiali, la colonna 'Stima Famiglie"
        " (media 2,20 ab.)' fornisce una stima basata sulla media nazionale."
    ),
]
for i, text in enumerate(istruzioni, start=6):
  ws_p.cell(row=i, column=1, value=text).font = font_row

ws_p.column_dimensions["A"].width = 65
ws_p.column_dimensions["B"].width = 16

# ---------------- Foglio 2: Famiglie_Province ----------------
ws = wb.create_sheet("Famiglie_Province")
ws.views.sheetView[0].showGridLines = True
ws.freeze_panes = "E4"

ws["A1"] = (
    "ISTAT — Numero di Famiglie e Consumi Domestici per Provincia (107"
    " Province / UTS)"
)
ws["A1"].font = font_title
ws["A2"] = (
    "Popolazione 2025 e Consumi Domestico (GWh) dai dataset caricati | Colonna"
    " gialla pronta per i valori ufficiali ISTAT"
)
ws["A2"].font = font_sub

headers = [
    "Cod. Storico",
    "Cod. ISTAT",
    "Sigla",
    "Provincia / UTS",
    "Regione",
    "Ripartizione",
    "Popolazione (2025)",
    "Consumi Domestico (GWh)",
    "Famiglie ISTAT (dato reale)",
    "Stima Famiglie (media 2,20 ab.)",
    "Componenti medi / fam. (reale)",
    "Consumo Dom. / fam. kWh (reale)",
    "Consumo Dom. / fam. kWh (stima)",
]

for c_idx, h in enumerate(headers, start=1):
  cell = ws.cell(row=3, column=c_idx, value=h)
  cell.font = font_hdr
  cell.fill = sub_fill if c_idx == 9 else dark_fill
  cell.border = border_cell
  cell.alignment = Alignment(
      horizontal="center" if c_idx <= 3 else ("left" if c_idx <= 6 else "right"),
      vertical="center",
      wrap_text=True,
  )
ws.row_dimensions[3].height = 30

for idx, r in df.iterrows():
  rn = 4 + idx
  fl = zebra_fill if idx % 2 == 1 else white_fill

  vals = [
      int(r["Cod. Storico"]),
      str(r["Cod. ISTAT"]) if pd.notna(r["Cod. ISTAT"]) else "",
      str(r["Sigla"]),
      str(r["Provincia / UTS"]),
      str(r["Regione"]),
      str(r["Ripartizione"]),
      int(r["Popolazione (2025)"]),
      round(float(r["Consumi Domestico (GWh)"]), 4),
      None,  # Colonna gialla modificabile per i dati reali ISTAT
      f"=ROUND(G{rn}/Parametri!$B$3,0)",
      f'=IF(I{rn}>0,G{rn}/I{rn},"")',
      f'=IF(I{rn}>0,(H{rn}*1000000)/I{rn},"")',
      f"=(H{rn}*1000000)/J{rn}",
  ]

  for c_idx, v in enumerate(vals, start=1):
    cell = ws.cell(row=rn, column=c_idx, value=v)
    cell.border = border_cell
    if c_idx == 9:
      cell.fill = input_fill
      cell.font = font_input
    else:
      cell.fill = fl
      cell.font = font_bold if c_idx == 4 else font_row
    cell.alignment = Alignment(
        horizontal=(
            "center" if c_idx <= 3 else ("left" if c_idx <= 6 else "right")
        ),
        vertical="center",
    )

  ws.cell(row=rn, column=1).number_format = "000"
  ws.cell(row=rn, column=7).number_format = "#,##0"
  ws.cell(row=rn, column=8).number_format = "#,##0.00"
  ws.cell(row=rn, column=9).number_format = "#,##0"
  ws.cell(row=rn, column=10).number_format = "#,##0"
  ws.cell(row=rn, column=11).number_format = "0.00"
  ws.cell(row=rn, column=12).number_format = "#,##0"
  ws.cell(row=rn, column=13).number_format = "#,##0"

tot_rn = 4 + len(df)
ws.cell(row=tot_rn, column=4, value="TOTALE / MEDIA NAZIONALE (107 Province)")
ws.cell(row=tot_rn, column=7, value=f"=SUM(G4:G{tot_rn-1})")
ws.cell(row=tot_rn, column=8, value=f"=SUM(H4:H{tot_rn-1})")
ws.cell(
    row=tot_rn,
    column=9,
    value=f'=IF(COUNT(I4:I{tot_rn-1})>0,SUM(I4:I{tot_rn-1}),"")',
)
ws.cell(row=tot_rn, column=10, value=f"=SUM(J4:J{tot_rn-1})")
ws.cell(
    row=tot_rn,
    column=11,
    value=f'=IF(I{tot_rn}>0,G{tot_rn}/I{tot_rn},"")',
)
ws.cell(
    row=tot_rn,
    column=12,
    value=f'=IF(I{tot_rn}>0,(H{tot_rn}*1000000)/I{tot_rn},"")',
)
ws.cell(row=tot_rn, column=13, value=f"=(H{tot_rn}*1000000)/J{tot_rn}")

for c_idx in range(1, len(headers) + 1):
  cell = ws.cell(row=tot_rn, column=c_idx)
  cell.fill = total_fill
  cell.border = border_cell
  cell.font = font_tot
  if c_idx >= 7:
    cell.alignment = Alignment(horizontal="right", vertical="center")
ws.cell(row=tot_rn, column=7).number_format = "#,##0"
ws.cell(row=tot_rn, column=8).number_format = "#,##0.00"
ws.cell(row=tot_rn, column=9).number_format = "#,##0"
ws.cell(row=tot_rn, column=10).number_format = "#,##0"
ws.cell(row=tot_rn, column=11).number_format = "0.00"
ws.cell(row=tot_rn, column=12).number_format = "#,##0"
ws.cell(row=tot_rn, column=13).number_format = "#,##0"

col_widths = [11, 11, 8, 26, 22, 16, 17, 19, 20, 22, 20, 22, 22]
for c_idx, w in enumerate(col_widths, start=1):
  ws.column_dimensions[get_column_letter(c_idx)].width = w
ws.auto_filter.ref = f"A3:M{tot_rn-1}"

# ---------------- Foglio 3: Riepilogo_Regionale ----------------
ws_r = wb.create_sheet("Riepilogo_Regionale")
ws_r.views.sheetView[0].showGridLines = True
ws_r.freeze_panes = "B4"

ws_r["A1"] = (
    "Riepilogo Regionale — Popolazione, Stima Famiglie e Consumi Domestici"
)
ws_r["A1"].font = font_title

r_headers = [
    "Regione",
    "N. Province",
    "Popolazione (2025)",
    "Consumi Domestico (GWh)",
    "Famiglie ISTAT (reale)",
    "Stima Famiglie (2,20 ab.)",
    "Consumo Dom. / fam. kWh (stima)",
]
for c_idx, h in enumerate(r_headers, start=1):
  cell = ws_r.cell(row=3, column=c_idx, value=h)
  cell.font = font_hdr
  cell.fill = dark_fill
  cell.border = border_cell
  cell.alignment = Alignment(
      horizontal="left" if c_idx == 1 else "right",
      vertical="center",
      wrap_text=True,
  )
ws_r.row_dimensions[3].height = 28

regioni = sorted(df["Regione"].unique().tolist())
for idx, reg in enumerate(regioni):
  rn = 4 + idx
  fl = zebra_fill if idx % 2 == 1 else white_fill
  ws_r.cell(row=rn, column=1, value=reg)
  ws_r.cell(
      row=rn,
      column=2,
      value=f"=COUNTIF(Famiglie_Province!$E$4:$E$110,A{rn})",
  )
  ws_r.cell(
      row=rn,
      column=3,
      value=(
          f"=SUMIF(Famiglie_Province!$E$4:$E$110,A{rn},Famiglie_Province!$G$4:$G$110)"
      ),
  )
  ws_r.cell(
      row=rn,
      column=4,
      value=(
          f"=SUMIF(Famiglie_Province!$E$4:$E$110,A{rn},Famiglie_Province!$H$4:$H$110)"
      ),
  )
  ws_r.cell(
      row=rn,
      column=5,
      value=(
          f"=IF(SUMIF(Famiglie_Province!$E$4:$E$110,A{rn},Famiglie_Province!$I$4:$I$110)>0,"
          f'SUMIF(Famiglie_Province!$E$4:$E$110,A{rn},Famiglie_Province!$I$4:$I$110),"")'
      ),
  )
  ws_r.cell(
      row=rn,
      column=6,
      value=(
          f"=SUMIF(Famiglie_Province!$E$4:$E$110,A{rn},Famiglie_Province!$J$4:$J$110)"
      ),
  )
  ws_r.cell(row=rn, column=7, value=f"=(D{rn}*1000000)/F{rn}")

  for c_idx in range(1, 8):
    c = ws_r.cell(row=rn, column=c_idx)
    c.fill = fl
    c.border = border_cell
    c.font = font_bold if c_idx == 1 else font_row
    c.alignment = Alignment(
        horizontal="left" if c_idx == 1 else "right", vertical="center"
    )
  ws_r.cell(row=rn, column=2).number_format = "#,##0"
  ws_r.cell(row=rn, column=3).number_format = "#,##0"
  ws_r.cell(row=rn, column=4).number_format = "#,##0.00"
  ws_r.cell(row=rn, column=5).number_format = "#,##0"
  ws_r.cell(row=rn, column=6).number_format = "#,##0"
  ws_r.cell(row=rn, column=7).number_format = "#,##0"

r_tot = 4 + len(regioni)
ws_r.cell(row=r_tot, column=1, value="TOTALE ITALIA")
for c_idx, fmt in [
    (2, "#,##0"),
    (3, "#,##0"),
    (4, "#,##0.00"),
    (5, "#,##0"),
    (6, "#,##0"),
]:
  col_l = get_column_letter(c_idx)
  if c_idx == 5:
    c = ws_r.cell(
        row=r_tot,
        column=c_idx,
        value=f'=IF(COUNT(E4:E{r_tot-1})>0,SUM(E4:E{r_tot-1}),"")',
    )
  else:
    c = ws_r.cell(
        row=r_tot, column=c_idx, value=f"=SUM({col_l}4:{col_l}{r_tot-1})"
    )
  c.number_format = fmt
c_kwh = ws_r.cell(row=r_tot, column=7, value=f"=(D{r_tot}*1000000)/F{r_tot}")
c_kwh.number_format = "#,##0"

for c_idx in range(1, 8):
  c = ws_r.cell(row=r_tot, column=c_idx)
  c.fill = total_fill
  c.border = border_cell
  c.font = font_tot
  c.alignment = Alignment(
      horizontal="left" if c_idx == 1 else "right", vertical="center"
  )

for c_idx, w in enumerate([26, 12, 18, 22, 20, 22, 24], start=1):
  ws_r.column_dimensions[get_column_letter(c_idx)].width = w

chart = BarChart()
chart.type = "col"
chart.style = 10
chart.title = "Stima Famiglie per Regione (media ISTAT 2,20 ab.)"
chart.y_axis.title = "Famiglie"
chart.x_axis.title = "Regione"
data_ref = Reference(ws_r, min_col=6, min_row=3, max_row=r_tot - 1)
cats_ref = Reference(ws_r, min_col=1, min_row=4, max_row=r_tot - 1)
chart.add_data(data_ref, titles_from_data=True)
chart.set_categories(cats_ref)
chart.legend = None
chart.width = 22
chart.height = 12
ws_r.add_chart(chart, "A27")

wb.save(OUTPUT_FILE)
print(f"File generato con successo: {OUTPUT_FILE}")