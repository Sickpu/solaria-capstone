import numpy as np
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

# ==============================================================================
# 1. CARICAMENTO E PULIZIA DEI DATI
# ==============================================================================
# keep_default_na=False evita che la sigla automobilistica di Napoli ("NA") venga letta come NaN
el = pd.read_excel(
    "Elenco_Province_Uts.xlsx", sheet_name="Province_Uts", keep_default_na=False
)
el.replace("", np.nan, inplace=True)

pop = pd.read_excel(
    "popolazione_province_2025.xlsx", sheet_name="Popolazione_province"
)
cons = pd.read_excel("consumo_2025.xlsx", sheet_name="Sheet1", header=2)

# Unione anagrafica province + popolazione ISTAT tramite codice provincia storico
merged_geo = pd.merge(
    el,
    pop[["cod_prov_storico", "popolazione_residente", "data_riferimento"]],
    left_on="Codice Provincia (storico)",
    right_on="cod_prov_storico",
    how="left",
)

# Normalizzazione dei 4 toponimi che differiscono tra consumo_2025 e Elenco_Province_Uts
name_map = {
    "Reggio Nell'Emilia": "Reggio nell'Emilia",
    "Pesaro E Urbino": "Pesaro e Urbino",
    "Reggio Di Calabria": "Reggio Calabria",
    "Aosta": "Valle d'Aosta/Vallée d'Aoste",
}
cons["Provincia_norm"] = cons["Provincia"].str.strip().replace(name_map)


# Conversione della colonna testuale "YoY settore" (es. "⤴ 2.6% ") in numero decimale
def parse_yoy(val):
  if pd.isna(val):
    return np.nan
  s = str(val).replace("⤵", "").replace("⤴", "").replace("%", "").strip()
  try:
    return float(s) / 100.0
  except ValueError:
    return np.nan


# Filtro sul settore "Domestico" (consumi delle famiglie)
dom = cons[cons["Settore"] == "Domestico"].copy()
dom["YoY_num"] = dom["YoY settore"].apply(parse_yoy)

# Calcolo consumi totali provinciali (somma di tutti i settori: Industria, Servizi, Domestico, Agricoltura)
tot_cons = (
    cons.groupby("Provincia_norm", as_index=False)["Sum of Consumi (GWh)"]
    .sum()
    .rename(columns={"Sum of Consumi (GWh)": "Consumi_Totali_GWh"})
)

# Merge finale delle 107 province e ordinamento decrescente per consumi famiglie
df = pd.merge(
    merged_geo,
    dom[["Provincia_norm", "Sum of Consumi (GWh)", "YoY_num"]],
    left_on="Provincia/Uts",
    right_on="Provincia_norm",
    how="left",
)
df = pd.merge(df, tot_cons, on="Provincia_norm", how="left")
df = df.sort_values(by="Sum of Consumi (GWh)", ascending=False).reset_index(
    drop=True
)

# ==============================================================================
# 2. CONFIGURAZIONE STILI EXCEL (OPENPYXL)
# ==============================================================================
wb = openpyxl.Workbook()

DARK_HEADER = "1F3A3D"
ACCENT_FILL = "E6EFEF"
ZEBRA_FILL = "F7FAFA"
TOTAL_FILL = "DCE7E8"
BORDER_COLOR = "CBD5D6"
WHITE = "FFFFFF"
TEXT_DARK = "1E292B"
TEXT_MUTED = "526063"

thin_side = Side(border_style="thin", color=BORDER_COLOR)
med_bottom = Side(border_style="medium", color=DARK_HEADER)
double_bottom = Side(border_style="double", color=DARK_HEADER)

grid_border = Border(
    left=thin_side, right=thin_side, top=thin_side, bottom=thin_side
)
header_border = Border(
    left=thin_side, right=thin_side, top=thin_side, bottom=med_bottom
)
total_border = Border(
    left=thin_side, right=thin_side, top=thin_side, bottom=double_bottom
)

font_title = Font(name="Calibri", size=15, bold=True, color=DARK_HEADER)
font_subtitle = Font(name="Calibri", size=10, italic=True, color=TEXT_MUTED)
font_sec = Font(name="Calibri", size=11, bold=True, color=DARK_HEADER)
font_header = Font(name="Calibri", size=10, bold=True, color=WHITE)
font_data = Font(name="Calibri", size=10, bold=False, color=TEXT_DARK)
font_data_bold = Font(name="Calibri", size=10, bold=True, color=TEXT_DARK)
font_total = Font(name="Calibri", size=10, bold=True, color=DARK_HEADER)
font_kpi_lbl = Font(name="Calibri", size=9, bold=True, color=TEXT_MUTED)
font_kpi_val = Font(name="Calibri", size=14, bold=True, color=DARK_HEADER)

fill_header = PatternFill("solid", fgColor=DARK_HEADER)
fill_zebra = PatternFill("solid", fgColor=ZEBRA_FILL)
fill_white = PatternFill("solid", fgColor=WHITE)
fill_total = PatternFill("solid", fgColor=TOTAL_FILL)
fill_kpi = PatternFill("solid", fgColor=ACCENT_FILL)

# ==============================================================================
# 3. FOGLIO 1: Dati_Province
# ==============================================================================
ws_data = wb.active
ws_data.title = "Dati_Province"
ws_data.views.sheetView[0].showGridLines = True

ws_data["A1"] = (
    "Consumi Elettrici per Famiglie (Settore Domestico) per Provincia e UTS"
)
ws_data["A1"].font = font_title
ws_data["A2"] = (
    "Fonte dati: Elaborazione su Elenco_Province_Uts, consumo_2025 (settore"
    " Domestico, filtro file Anno 2020) e popolazione_province_2025 (ISTAT"
    " al 01/01/2025)"
)
ws_data["A2"].font = font_subtitle

headers = [
    "Pos.",
    "Cod. Storico",
    "Cod. NUTS3",
    "Sigla",
    "Provincia / UTS",
    "Tipologia Ente",
    "Regione",
    "Ripartizione",
    "Popolazione Residente",
    "Consumi Famiglie (GWh)",
    "Consumi Famiglie (MWh)",
    "Consumo Pro Capite (kWh/ab.)",
    "Var. YoY Domestico",
    "Consumi Totali Prov. (GWh)",
    "Quota Famiglie su Totale",
]

header_row = 4
for col_idx, h in enumerate(headers, start=1):
  cell = ws_data.cell(row=header_row, column=col_idx, value=h)
  cell.font = font_header
  cell.fill = fill_header
  cell.alignment = Alignment(
      horizontal="center" if col_idx not in [5, 6, 7, 8] else "left",
      vertical="center",
      wrap_text=True,
  )
  cell.border = header_border
ws_data.row_dimensions[header_row].height = 28

start_row = 5
for idx, r in df.iterrows():
  row_num = start_row + idx
  fill = fill_zebra if idx % 2 == 1 else fill_white

  ws_data.cell(row=row_num, column=1, value=f"=RANK(J{row_num},$J$5:$J$111)")
  ws_data.cell(row=row_num, column=2, value=int(r["Codice Provincia (storico)"]))
  ws_data.cell(row=row_num, column=3, value=r["Codice NUTS3 2024"])
  ws_data.cell(row=row_num, column=4, value=r["Sigla automobilistica"])
  ws_data.cell(row=row_num, column=5, value=r["Provincia/Uts"])
  ws_data.cell(
      row=row_num, column=6, value=r["Descrizione tipologia Provincia/Uts"]
  )
  ws_data.cell(row=row_num, column=7, value=r["Regione"])
  ws_data.cell(row=row_num, column=8, value=r["Ripartizione geografica"])
  ws_data.cell(row=row_num, column=9, value=int(r["popolazione_residente"]))
  ws_data.cell(
      row=row_num, column=10, value=round(float(r["Sum of Consumi (GWh)"]), 4)
  )
  ws_data.cell(row=row_num, column=11, value=f"=J{row_num}*1000")
  ws_data.cell(row=row_num, column=12, value=f"=(J{row_num}*1000000)/I{row_num}")
  ws_data.cell(row=row_num, column=13, value=float(r["YoY_num"]))
  ws_data.cell(
      row=row_num, column=14, value=round(float(r["Consumi_Totali_GWh"]), 4)
  )
  ws_data.cell(row=row_num, column=15, value=f"=J{row_num}/N{row_num}")

  for c in range(1, 16):
    cell = ws_data.cell(row=row_num, column=c)
    cell.fill = fill
    cell.border = grid_border
    cell.font = font_data_bold if c in [5, 10] else font_data
    if c in [1, 2, 3, 4]:
      cell.alignment = Alignment(horizontal="center", vertical="center")
    elif c in [5, 6, 7, 8]:
      cell.alignment = Alignment(horizontal="left", vertical="center")
    else:
      cell.alignment = Alignment(horizontal="right", vertical="center")

  ws_data.cell(row=row_num, column=1).number_format = "0"
  ws_data.cell(row=row_num, column=2).number_format = "000"
  ws_data.cell(row=row_num, column=9).number_format = "#,##0"
  ws_data.cell(row=row_num, column=10).number_format = "#,##0.00"
  ws_data.cell(row=row_num, column=11).number_format = "#,##0"
  ws_data.cell(row=row_num, column=12).number_format = "#,##0.0"
  ws_data.cell(row=row_num, column=13).number_format = "+0.0%;-0.0%;0.0%"
  ws_data.cell(row=row_num, column=14).number_format = "#,##0.00"
  ws_data.cell(row=row_num, column=15).number_format = "0.0%"
  ws_data.row_dimensions[row_num].height = 20

end_row = start_row + len(df) - 1  # Riga 111
tot_row = end_row + 1  # Riga 112

# Riga Totale / Media Nazionale
ws_data.cell(
    row=tot_row, column=5, value="TOTALE / MEDIA NAZIONALE (107 Province)"
)
ws_data.cell(row=tot_row, column=9, value=f"=SUM(I{start_row}:I{end_row})")
ws_data.cell(row=tot_row, column=10, value=f"=SUM(J{start_row}:J{end_row})")
ws_data.cell(row=tot_row, column=11, value=f"=SUM(K{start_row}:K{end_row})")
ws_data.cell(row=tot_row, column=12, value=f"=(J{tot_row}*1000000)/I{tot_row}")
ws_data.cell(row=tot_row, column=13, value=f"=AVERAGE(M{start_row}:M{end_row})")
ws_data.cell(row=tot_row, column=14, value=f"=SUM(N{start_row}:N{end_row})")
ws_data.cell(row=tot_row, column=15, value=f"=J{tot_row}/N{tot_row}")

for c in range(1, 16):
  cell = ws_data.cell(row=tot_row, column=c)
  cell.fill = fill_total
  cell.border = total_border
  cell.font = font_total
  if c >= 9:
    cell.alignment = Alignment(horizontal="right", vertical="center")

ws_data.cell(row=tot_row, column=9).number_format = "#,##0"
ws_data.cell(row=tot_row, column=10).number_format = "#,##0.00"
ws_data.cell(row=tot_row, column=11).number_format = "#,##0"
ws_data.cell(row=tot_row, column=12).number_format = "#,##0.0"
ws_data.cell(row=tot_row, column=13).number_format = "+0.0%;-0.0%;0.0%"
ws_data.cell(row=tot_row, column=14).number_format = "#,##0.00"
ws_data.cell(row=tot_row, column=15).number_format = "0.0%"
ws_data.row_dimensions[tot_row].height = 24

# Formattazione condizionale su Consumo Pro Capite e Var. YoY
ws_data.conditional_formatting.add(
    f"L{start_row}:L{end_row}",
    ColorScaleRule(
        start_type="min",
        start_color="F4F8F8",
        mid_type="percentile",
        mid_value=50,
        mid_color="A9C9CC",
        end_type="max",
        end_color="3B7A80",
    ),
)
ws_data.conditional_formatting.add(
    f"M{start_row}:M{end_row}",
    ColorScaleRule(
        start_type="num",
        start_value=-0.04,
        start_color="F5D0CE",
        mid_type="num",
        mid_value=0,
        mid_color="FFFFFF",
        end_type="num",
        end_value=0.06,
        end_color="CBE8D8",
    ),
)

ws_data.freeze_panes = "F5"
ws_data.auto_filter.ref = f"A4:O{end_row}"

col_widths_data = {
    1: 7,
    2: 12,
    3: 12,
    4: 8,
    5: 28,
    6: 22,
    7: 24,
    8: 15,
    9: 20,
    10: 21,
    11: 21,
    12: 24,
    13: 17,
    14: 22,
    15: 20,
}
for col_idx, w in col_widths_data.items():
  ws_data.column_dimensions[get_column_letter(col_idx)].width = w

# ==============================================================================
# 4. FOGLIO 2: Sintesi_e_Grafici
# ==============================================================================
ws_dash = wb.create_sheet(title="Sintesi_e_Grafici")
ws_dash.views.sheetView[0].showGridLines = True

ws_dash["A1"] = (
    "Dashboard Consumi Elettrici Domestici (Famiglie) — Analisi Territoriale"
)
ws_dash["A1"].font = font_title
ws_dash["A2"] = (
    "Riepilogo per ripartizione geografica, regione e principali province"
    " italiane"
)
ws_dash["A2"].font = font_subtitle

# Schede KPI nazionali
kpis = [
    (
        "A",
        "B",
        "CONSUMI FAMIGLIE ITALIA",
        "=Dati_Province!J112",
        '#,##0.00 "GWh"',
    ),
    (
        "C",
        "D",
        "CONSUMO PRO CAPITE MEDIO",
        "=Dati_Province!L112",
        '#,##0.0 "kWh/ab."',
    ),
    ("E", "F", "QUOTA SU CONSUMI TOTALI", "=Dati_Province!O112", "0.0%"),
    ("G", "H", "POPOLAZIONE RESIDENTE", "=Dati_Province!I112", "#,##0"),
]
ws_dash.row_dimensions[4].height = 18
ws_dash.row_dimensions[5].height = 26

for c1, c2, lbl, formula, num_fmt in kpis:
  ws_dash.merge_cells(f"{c1}4:{c2}4")
  ws_dash.merge_cells(f"{c1}5:{c2}5")
  cell_lbl = ws_dash[f"{c1}4"]
  cell_lbl.value = lbl
  cell_lbl.font = font_kpi_lbl
  cell_lbl.alignment = Alignment(horizontal="center", vertical="center")
  cell_lbl.fill = fill_kpi

  cell_val = ws_dash[f"{c1}5"]
  cell_val.value = formula
  cell_val.font = font_kpi_val
  cell_val.alignment = Alignment(horizontal="center", vertical="center")
  cell_val.fill = fill_kpi
  cell_val.number_format = num_fmt

  for col_l in [c1, c2]:
    ws_dash[f"{col_l}4"].border = Border(
        top=thin_side, left=thin_side, right=thin_side
    )
    ws_dash[f"{col_l}5"].border = Border(
        bottom=med_bottom, left=thin_side, right=thin_side
    )

# Tabella 1: Riepilogo per Ripartizione Geografica
ws_dash["A7"] = "1. Riepilogo per Ripartizione Geografica"
ws_dash["A7"].font = font_sec

rip_headers = [
    "Ripartizione",
    "N. Province",
    "Popolazione",
    "Consumi Famiglie (GWh)",
    "Consumo Pro Capite (kWh/ab.)",
    "Consumi Totali (GWh)",
    "Quota Famiglie",
]
for idx, h in enumerate(rip_headers, start=1):
  c = ws_dash.cell(row=8, column=idx, value=h)
  c.font = font_header
  c.fill = fill_header
  c.alignment = Alignment(
      horizontal="left" if idx == 1 else "center",
      vertical="center",
      wrap_text=True,
  )
  c.border = header_border
ws_dash.row_dimensions[8].height = 26

ripartizioni = ["Nord-ovest", "Sud", "Nord-est", "Centro", "Isole"]
for i, rip_name in enumerate(ripartizioni):
  r_num = 9 + i
  fill = fill_zebra if i % 2 == 1 else fill_white
  ws_dash.cell(row=r_num, column=1, value=rip_name)
  ws_dash.cell(
      row=r_num, column=2, value=f"=COUNTIF(Dati_Province!$H$5:$H$111, A{r_num})"
  )
  ws_dash.cell(
      row=r_num,
      column=3,
      value=f"=SUMIF(Dati_Province!$H$5:$H$111, A{r_num}, Dati_Province!$I$5:$I$111)",
  )
  ws_dash.cell(
      row=r_num,
      column=4,
      value=f"=SUMIF(Dati_Province!$H$5:$H$111, A{r_num}, Dati_Province!$J$5:$J$111)",
  )
  ws_dash.cell(row=r_num, column=5, value=f"=(D{r_num}*1000000)/C{r_num}")
  ws_dash.cell(
      row=r_num,
      column=6,
      value=f"=SUMIF(Dati_Province!$H$5:$H$111, A{r_num}, Dati_Province!$N$5:$N$111)",
  )
  ws_dash.cell(row=r_num, column=7, value=f"=D{r_num}/F{r_num}")

  for col_i in range(1, 8):
    cell = ws_dash.cell(row=r_num, column=col_i)
    cell.fill = fill
    cell.border = grid_border
    cell.font = font_data_bold if col_i in [1, 4] else font_data
    cell.alignment = Alignment(
        horizontal="left" if col_i == 1 else ("center" if col_i == 2 else "right"),
        vertical="center",
    )
  ws_dash.cell(row=r_num, column=2).number_format = "0"
  ws_dash.cell(row=r_num, column=3).number_format = "#,##0"
  ws_dash.cell(row=r_num, column=4).number_format = "#,##0.00"
  ws_dash.cell(row=r_num, column=5).number_format = "#,##0.0"
  ws_dash.cell(row=r_num, column=6).number_format = "#,##0.00"
  ws_dash.cell(row=r_num, column=7).number_format = "0.0%"
  ws_dash.row_dimensions[r_num].height = 20

# Riga Totale Ripartizioni
ws_dash.cell(row=14, column=1, value="Totale Italia")
ws_dash.cell(row=14, column=2, value="=SUM(B9:B13)")
ws_dash.cell(row=14, column=3, value="=SUM(C9:C13)")
ws_dash.cell(row=14, column=4, value="=SUM(D9:D13)")
ws_dash.cell(row=14, column=5, value="=(D14*1000000)/C14")
ws_dash.cell(row=14, column=6, value="=SUM(F9:F13)")
ws_dash.cell(row=14, column=7, value="=D14/F14")

for col_i in range(1, 8):
  cell = ws_dash.cell(row=14, column=col_i)
  cell.fill = fill_total
  cell.border = total_border
  cell.font = font_total
  cell.alignment = Alignment(
      horizontal="left" if col_i == 1 else ("center" if col_i == 2 else "right"),
      vertical="center",
  )
ws_dash.cell(row=14, column=2).number_format = "0"
ws_dash.cell(row=14, column=3).number_format = "#,##0"
ws_dash.cell(row=14, column=4).number_format = "#,##0.00"
ws_dash.cell(row=14, column=5).number_format = "#,##0.0"
ws_dash.cell(row=14, column=6).number_format = "#,##0.00"
ws_dash.cell(row=14, column=7).number_format = "0.0%"
ws_dash.row_dimensions[14].height = 22

# Tabella 2: Riepilogo per Regione
ws_dash["A16"] = "2. Riepilogo per Regione (ordinato per consumi famiglie)"
ws_dash["A16"].font = font_sec

for idx, h in enumerate(rip_headers, start=1):
  val_h = "Regione" if idx == 1 else h
  c = ws_dash.cell(row=17, column=idx, value=val_h)
  c.font = font_header
  c.fill = fill_header
  c.alignment = Alignment(
      horizontal="left" if idx == 1 else "center",
      vertical="center",
      wrap_text=True,
  )
  c.border = header_border
ws_dash.row_dimensions[17].height = 26

regioni_ordered = (
    df.groupby("Regione")["Sum of Consumi (GWh)"]
    .sum()
    .sort_values(ascending=False)
    .index.tolist()
)

for i, reg_name in enumerate(regioni_ordered):
  r_num = 18 + i
  fill = fill_zebra if i % 2 == 1 else fill_white
  ws_dash.cell(row=r_num, column=1, value=reg_name)
  ws_dash.cell(
      row=r_num, column=2, value=f"=COUNTIF(Dati_Province!$G$5:$G$111, A{r_num})"
  )
  ws_dash.cell(
      row=r_num,
      column=3,
      value=f"=SUMIF(Dati_Province!$G$5:$G$111, A{r_num}, Dati_Province!$I$5:$I$111)",
  )
  ws_dash.cell(
      row=r_num,
      column=4,
      value=f"=SUMIF(Dati_Province!$G$5:$G$111, A{r_num}, Dati_Province!$J$5:$J$111)",
  )
  ws_dash.cell(row=r_num, column=5, value=f"=(D{r_num}*1000000)/C{r_num}")
  ws_dash.cell(
      row=r_num,
      column=6,
      value=f"=SUMIF(Dati_Province!$G$5:$G$111, A{r_num}, Dati_Province!$N$5:$N$111)",
  )
  ws_dash.cell(row=r_num, column=7, value=f"=D{r_num}/F{r_num}")

  for col_i in range(1, 8):
    cell = ws_dash.cell(row=r_num, column=col_i)
    cell.fill = fill
    cell.border = grid_border
    cell.font = font_data_bold if col_i in [1, 4] else font_data
    cell.alignment = Alignment(
        horizontal="left" if col_i == 1 else ("center" if col_i == 2 else "right"),
        vertical="center",
    )
  ws_dash.cell(row=r_num, column=2).number_format = "0"
  ws_dash.cell(row=r_num, column=3).number_format = "#,##0"
  ws_dash.cell(row=r_num, column=4).number_format = "#,##0.00"
  ws_dash.cell(row=r_num, column=5).number_format = "#,##0.0"
  ws_dash.cell(row=r_num, column=6).number_format = "#,##0.00"
  ws_dash.cell(row=r_num, column=7).number_format = "0.0%"
  ws_dash.row_dimensions[r_num].height = 19

reg_tot_row = 18 + len(regioni_ordered)  # Riga 38
ws_dash.cell(row=reg_tot_row, column=1, value="Totale Italia")
ws_dash.cell(row=reg_tot_row, column=2, value="=SUM(B18:B37)")
ws_dash.cell(row=reg_tot_row, column=3, value="=SUM(C18:C37)")
ws_dash.cell(row=reg_tot_row, column=4, value="=SUM(D18:D37)")
ws_dash.cell(row=reg_tot_row, column=5, value="=(D38*1000000)/C38")
ws_dash.cell(row=reg_tot_row, column=6, value="=SUM(F18:F37)")
ws_dash.cell(row=reg_tot_row, column=7, value="=D38/F38")

for col_i in range(1, 8):
  cell = ws_dash.cell(row=reg_tot_row, column=col_i)
  cell.fill = fill_total
  cell.border = total_border
  cell.font = font_total
  cell.alignment = Alignment(
      horizontal="left" if col_i == 1 else ("center" if col_i == 2 else "right"),
      vertical="center",
  )
ws_dash.cell(row=reg_tot_row, column=2).number_format = "0"
ws_dash.cell(row=reg_tot_row, column=3).number_format = "#,##0"
ws_dash.cell(row=reg_tot_row, column=4).number_format = "#,##0.00"
ws_dash.cell(row=reg_tot_row, column=5).number_format = "#,##0.0"
ws_dash.cell(row=reg_tot_row, column=6).number_format = "#,##0.00"
ws_dash.cell(row=reg_tot_row, column=7).number_format = "0.0%"
ws_dash.row_dimensions[reg_tot_row].height = 22

# Grafico 1: Top 15 Province per Consumi Famiglie (GWh)
chart1 = BarChart()
chart1.type = "bar"
chart1.style = 10
chart1.title = "Top 15 Province per Consumi Famiglie (GWh)"
chart1.x_axis.title = "GWh"
chart1.legend = None
data1 = Reference(ws_data, min_col=10, min_row=4, max_row=19)
cats1 = Reference(ws_data, min_col=5, min_row=5, max_row=19)
chart1.add_data(data1, titles_from_data=True)
chart1.set_categories(cats1)
chart1.width = 16
chart1.height = 11
chart1.series[0].graphicalProperties.solidFill = "2E5256"
ws_dash.add_chart(chart1, "I7")

# Grafico 2: Consumo Pro Capite per Ripartizione Geografica (kWh/ab.)
chart2 = BarChart()
chart2.type = "col"
chart2.style = 10
chart2.title = "Consumo Pro Capite per Ripartizione (kWh/ab.)"
chart2.y_axis.title = "kWh / abitante"
chart2.legend = None
data2 = Reference(ws_dash, min_col=5, min_row=8, max_row=13)
cats2 = Reference(ws_dash, min_col=1, min_row=9, max_row=13)
chart2.add_data(data2, titles_from_data=True)
chart2.set_categories(cats2)
chart2.width = 16
chart2.height = 9.5
chart2.series[0].graphicalProperties.solidFill = "4C858B"
ws_dash.add_chart(chart2, "I24")

col_widths_dash = {1: 26, 2: 13, 3: 18, 4: 22, 5: 24, 6: 21, 7: 16, 8: 4}
for col_idx, w in col_widths_dash.items():
  ws_dash.column_dimensions[get_column_letter(col_idx)].width = w

# ==============================================================================
# 5. FOGLIO 3: Note_Metodologiche
# ==============================================================================
ws_note = wb.create_sheet(title="Note_Metodologiche")
ws_note.views.sheetView[0].showGridLines = True

ws_note["A1"] = "Note Metodologiche e Fonti Dati"
ws_note["A1"].font = font_title

notes_rows = [
    ("Parametro", "Dettaglio"),
    (
        "File di origine 1",
        (
            "consumo_2025.xlsx — Estratto settore 'Domestico' (consumi"
            " elettrici delle famiglie in GWh e variazione annua YoY). Nota:"
            " l'intestazione del file originale riporta il filtro 'Anno is"
            " 2020'."
        ),
    ),
    (
        "File di origine 2",
        (
            "popolazione_province_2025.xlsx — Dataset ISTAT Popolazione"
            " residente al 1° gennaio 2025 (totale Italia = 58.943.464"
            " abitanti su 107 province)."
        ),
    ),
    (
        "File di origine 3",
        (
            "Elenco_Province_Uts.xlsx — Classificazione territoriale ufficiale"
            " (codice storico, codice NUTS3, sigla automobilistica, tipologia"
            " ente, regione e ripartizione geografica)."
        ),
    ),
    (
        "Normalizzazione nomi",
        (
            "Allineati 4 toponimi tra i dataset: Aosta -> Valle d'Aosta/Vallée"
            " d'Aoste; Pesaro E Urbino -> Pesaro e Urbino; Reggio Di Calabria"
            " -> Reggio Calabria; Reggio Nell'Emilia -> Reggio nell'Emilia."
        ),
    ),
    (
        "Metriche calcolate",
        (
            "• Consumi Famiglie (MWh) = Consumi (GWh) × 1.000\n• Consumo Pro"
            " Capite (kWh/ab.) = (Consumi in GWh × 1.000.000) / Popolazione"
            " Residente\n• Quota Famiglie su Totale = Consumi Domestico / Somma"
            " Consumi di tutti i settori (Industria, Servizi, Domestico,"
            " Agricoltura)"
        ),
    ),
]

for r_idx, (k, v) in enumerate(notes_rows, start=3):
  c1 = ws_note.cell(row=r_idx, column=1, value=k)
  c2 = ws_note.cell(row=r_idx, column=2, value=v)
  if r_idx == 3:
    c1.font = font_header
    c2.font = font_header
    c1.fill = fill_header
    c2.fill = fill_header
    c1.border = header_border
    c2.border = header_border
    ws_note.row_dimensions[r_idx].height = 24
  else:
    c1.font = font_data_bold
    c2.font = font_data
    c1.fill = fill_zebra if r_idx % 2 == 0 else fill_white
    c2.fill = fill_zebra if r_idx % 2 == 0 else fill_white
    c1.border = grid_border
    c2.border = grid_border
    c1.alignment = Alignment(horizontal="left", vertical="top")
    c2.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws_note.row_dimensions[r_idx].height = 42 if r_idx == 8 else 32

ws_note.column_dimensions["A"].width = 24
ws_note.column_dimensions["B"].width = 95

# Salvataggio file finale
wb.save("Consumi_Famiglie_Province_2025.xlsx")
print("File generato: Consumi_Famiglie_Province_2025.xlsx")