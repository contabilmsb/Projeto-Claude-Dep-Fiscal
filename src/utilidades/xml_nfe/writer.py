"""
Geração do Excel do extrato de XMLs de NF-e (uma linha por nota).
"""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1B2A4A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)

# (chave, título, largura, formato) — CNPJ como texto para não perder zeros à esquerda.
COLUNAS = [
    ("arquivo", "Arquivo", 34, None),
    ("numero_nf", "Número NF", 12, None),
    ("data_emissao", "Data de Emissão", 16, None),
    ("cnpj_emitente", "CNPJ Emitente", 18, "@"),
    ("cnpj_destinatario", "CNPJ Destinatário", 18, "@"),
    ("cfop", "CFOP", 12, "@"),
    ("valor_total_nota", "Valor Total da Nota", 18, "#,##0.00"),
    ("base_calculo_icms", "Base de Cálculo ICMS", 20, "#,##0.00"),
    ("valor_icms", "Valor ICMS", 14, "#,##0.00"),
    ("base_calculo_ibscbs", "Base de Cálculo IBS/CBS", 20, "#,##0.00"),
    ("valor_ibs", "Valor IBS", 14, "#,##0.00"),
    ("valor_cbs", "Valor CBS", 14, "#,##0.00"),
]
CHAVES_SOMA = (
    "valor_total_nota", "base_calculo_icms", "valor_icms",
    "base_calculo_ibscbs", "valor_ibs", "valor_cbs",
)

# Aba por item da reforma tributária (IBS/CBS). Alíquotas em %, como no XML
# (ex.: 0,90 = 0,90%). CST e cClassTrib como texto para manter os zeros.
COLUNAS_ITENS = [
    ("arquivo", "Arquivo", 34, None),
    ("numero_nf", "Número NF", 12, None),
    ("item", "Item", 7, None),
    ("codigo_produto", "Código do Produto", 16, "@"),
    ("produto", "Produto", 40, None),
    ("ncm", "NCM", 12, "@"),
    ("cst", "CST IBS/CBS", 12, "@"),
    ("cclasstrib", "Class. Tributária (cClassTrib)", 18, "@"),
    ("base_calculo", "Base de Cálculo IBS/CBS", 20, "#,##0.00"),
    ("aliq_cbs", "Alíquota CBS (%)", 14, "0.00##"),
    ("valor_cbs", "Valor CBS", 14, "#,##0.00"),
    ("aliq_ibs_uf", "Alíquota IBS UF (%)", 14, "0.00##"),
    ("valor_ibs_uf", "Valor IBS UF", 14, "#,##0.00"),
    ("aliq_ibs_mun", "Alíquota IBS Município (%)", 16, "0.00##"),
    ("valor_ibs_mun", "Valor IBS Município", 16, "#,##0.00"),
    ("valor_ibs", "Valor IBS Total", 14, "#,##0.00"),
]
CHAVES_SOMA_ITENS = (
    "base_calculo", "valor_cbs", "valor_ibs_uf", "valor_ibs_mun", "valor_ibs",
)


def _cabecalho(ws, colunas):
    for col, (_, titulo, largura, _) in enumerate(colunas, start=1):
        cell = ws.cell(row=1, column=col, value=titulo)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col)].width = largura
    ws.freeze_panes = "A2"


def _aba_itens_reforma(wb, linhas):
    itens = [i for l in linhas for i in (l.get("itens_reforma") or [])]
    if not itens:
        return
    ws = wb.create_sheet("IBS e CBS (Itens)")
    _cabecalho(ws, COLUNAS_ITENS)
    row = 2
    for item in itens:
        for col, (chave, _, _, formato) in enumerate(COLUNAS_ITENS, start=1):
            cell = ws.cell(row=row, column=col, value=item.get(chave))
            if formato:
                cell.number_format = formato
        row += 1
    primeira_soma = next(i for i, c in enumerate(COLUNAS_ITENS, start=1) if c[0] in CHAVES_SOMA_ITENS)
    ws.cell(row=row, column=1, value=f"TOTAL — {len(itens)} item(ns)").font = Font(bold=True)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=primeira_soma - 1)
    for col, (chave, _, _, _) in enumerate(COLUNAS_ITENS, start=1):
        if chave in CHAVES_SOMA_ITENS:
            cell = ws.cell(row=row, column=col, value=round(sum(i.get(chave) or 0.0 for i in itens), 2))
            cell.font = Font(bold=True)
            cell.number_format = "#,##0.00"


def gerar_excel(linhas: list[dict], avisos: list[str]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "XML NFE"

    _cabecalho(ws, COLUNAS)

    row = 2
    for linha in linhas:
        for col, (chave, _, _, formato) in enumerate(COLUNAS, start=1):
            cell = ws.cell(row=row, column=col, value=linha.get(chave))
            if formato:
                cell.number_format = formato
        row += 1

    primeira_soma = next(i for i, c in enumerate(COLUNAS, start=1) if c[0] in CHAVES_SOMA)
    ws.cell(row=row, column=1, value=f"TOTAL — {len(linhas)} NF-e").font = Font(bold=True)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=primeira_soma - 1)
    for col, (chave, _, _, _) in enumerate(COLUNAS, start=1):
        if chave in CHAVES_SOMA:
            cell = ws.cell(row=row, column=col, value=round(sum(l.get(chave) or 0.0 for l in linhas), 2))
            cell.font = Font(bold=True)
            cell.number_format = "#,##0.00"

    _aba_itens_reforma(wb, linhas)

    if avisos:
        ws2 = wb.create_sheet("Avisos")
        ws2.cell(row=1, column=1, value="Avisos do processamento").font = Font(bold=True, size=12)
        for i, aviso in enumerate(avisos, start=3):
            ws2.cell(row=i, column=1, value=aviso)
        ws2.column_dimensions["A"].width = 110

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
