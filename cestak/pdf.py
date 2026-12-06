"""PDF výstup: vyúčtování cesty + čestné prohlášení o výdajích bez dokladu."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .calc import Usek, Vydaj, Vysledek, Zaloha, bez_dokladu

FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"
pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))

ZAKLAD = ParagraphStyle("zaklad", fontName="DejaVu", fontSize=9, leading=12)
NADPIS = ParagraphStyle("nadpis", parent=ZAKLAD, fontName="DejaVu-Bold", fontSize=15, leading=19, spaceAfter=4)
SEKCE = ParagraphStyle("sekce", parent=ZAKLAD, fontName="DejaVu-Bold", fontSize=10.5, spaceBefore=7, spaceAfter=3)
STRED = ParagraphStyle("stred", parent=NADPIS, alignment=TA_CENTER)

AKCENT = colors.HexColor("#1f4e79")
SVETLA = colors.HexColor("#eef3f8")


@dataclass
class Hlavicka:
    jmeno: str
    firma: str = ""
    ucel: str = ""
    doprava: str = ""
    zakazka: str = ""
    zacatek: datetime | None = None
    konec: datetime | None = None
    misto_zahajeni: str = ""
    misto_ukonceni: str = ""
    ucet: str = ""
    datum_vyuctovani: date | None = None
    misto_podpisu: str = ""   # v 6. pádě, např. „Praze“


def _c(x: float | None, des: int = 2) -> str:
    if x is None or x == "":
        return ""
    return f"{x:,.{des}f}".replace(",", " ").replace(".", ",")


def _d(x) -> str:
    if x is None:
        return ""
    if isinstance(x, datetime):
        return x.strftime("%-d. %-m. %Y %H:%M")
    return x.strftime("%-d. %-m. %Y")


def _tabulka(data, sirky, zarovnat_vpravo_od: int | None = None, souhrn: bool = False,
             vlevo: tuple[int, ...] = ()) -> Table:
    data = [[Paragraph(str(c), ZAKLAD) if isinstance(c, str) and len(c) > 28 else c for c in r] for r in data]
    t = Table(data, colWidths=[w * mm for w in sirky], repeatRows=1)
    styl = [
        ("FONT", (0, 0), (-1, -1), "DejaVu", 8.5),
        ("FONT", (0, 0), (-1, 0), "DejaVu-Bold", 8.5),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), AKCENT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SVETLA]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8c4d0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    if zarovnat_vpravo_od is not None:
        styl.append(("ALIGN", (zarovnat_vpravo_od, 1), (-1, -1), "RIGHT"))
    for sl in vlevo:
        styl.append(("ALIGN", (sl, 1), (sl, -1), "LEFT"))
    if souhrn:
        styl += [("FONT", (0, -1), (-1, -1), "DejaVu-Bold", 9), ("BACKGROUND", (0, -1), (-1, -1), SVETLA)]
    t.setStyle(TableStyle(styl))
    return t


def vytvor_pdf(h: Hlavicka, useky: list[Usek], zalohy: list[Zaloha], vydaje: list[Vydaj], v: Vysledek) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=13 * mm, bottomMargin=13 * mm,
                            title="Vyúčtování zahraniční pracovní cesty", author=h.jmeno)
    p: list = [Paragraph("Vyúčtování zahraniční pracovní cesty", NADPIS)]

    # 1. hlavička
    info = [
        ["Zaměstnanec", h.jmeno, "Středisko / firma", h.firma],
        ["Účel cesty", h.ucel, "Zakázka / VS", h.zakazka],
        ["Začátek cesty", _d(h.zacatek), "Místo zahájení", h.misto_zahajeni],
        ["Konec cesty", _d(h.konec), "Místo ukončení", h.misto_ukonceni],
        ["Dopravní prostředek", h.doprava, "Účet pro doplatek", h.ucet],
    ]
    t = Table(info, colWidths=[38 * mm, 49 * mm, 34 * mm, 53 * mm])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "DejaVu", 8.5),
        ("FONT", (0, 0), (0, -1), "DejaVu-Bold", 8.5),
        ("FONT", (2, 0), (2, -1), "DejaVu-Bold", 8.5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#d0d8e0")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
    ]))
    p.append(t)

    # 2. úseky
    p.append(Paragraph("Úseky v zahraničí", SEKCE))
    data = [["Země", "Měna", "Sazba", "Vstup", "Výstup", "Hodin", "Stravné"]]
    for u, s in zip(useky, v.stravne_po_usecich):
        hod = (u.vystup - u.vstup).total_seconds() / 3600
        data.append([u.zeme, u.mena, _c(u.sazba, 0), _d(u.vstup), _d(u.vystup), _c(hod), _c(s)])
    p.append(_tabulka(data, [32, 14, 15, 33, 33, 18, 29], zarovnat_vpravo_od=5))

    # 3. stravné po dnech
    p.append(Paragraph("Stravné po kalendářních dnech (§ 170 ZP)", SEKCE))
    data = [["Datum", "Hodin", "Rozhodující stát", "Sazba", "Nárok", "Jídel", "Stravné"]]
    for d in v.dny:
        podil = {0: "0", 1 / 3: "1/3", 2 / 3: "2/3", 1: "plná"}.get(d.podil, _c(d.podil))
        data.append([_d(d.datum), _c(d.hodin_celkem), d.zeme, f"{_c(d.sazba, 0)} {d.mena}".strip(),
                     podil, str(d.jidel or ""), f"{_c(d.stravne)} {d.mena}".strip()])
    p.append(_tabulka(data, [24, 16, 40, 22, 18, 14, 40], zarovnat_vpravo_od=3))

    # 4. zálohy a výdaje
    if zalohy:
        p.append(Paragraph("Vyplacené zálohy", SEKCE))
        data = [["Datum", "Měna", "Částka", "Poznámka"]]
        data += [[_d(z.datum), z.mena, _c(z.castka), z.poznamka] for z in zalohy]
        p.append(_tabulka(data, [28, 18, 30, 98], zarovnat_vpravo_od=2, vlevo=(3,)))

    if vydaje:
        p.append(Paragraph("Prokázané výdaje", SEKCE))
        data = [["Datum", "Popis", "Doklad č.", "Měna", "Částka", "Účtovat", "Doklad"]]
        data += [[_d(x.datum), x.popis, x.cislo_dokladu, x.mena, _c(x.castka),
                  "Ano" if x.uctovat else "Ne", "Ano" if x.doklad else "Ne"] for x in vydaje]
        p.append(_tabulka(data, [22, 50, 26, 14, 28, 17, 17], zarovnat_vpravo_od=4, vlevo=(5, 6)))

    # 5. souhrn – drží se pohromadě s podpisem, aby podpis nezůstal sám na další stránce
    blok: list = [Paragraph("Souhrn a finální saldo (kurz ČNB ke dni nástupu cesty)", SEKCE)]
    data = [["Měna", "Kurz", "Stravné", "Výdaje", "Zálohy", "Saldo v měně", "Saldo v CZK"]]
    for r in v.souhrn:
        data.append([r.mena, _c(r.kurz, 5), _c(r.stravne), _c(r.vydaje), _c(r.zalohy), _c(r.saldo), _c(r.saldo_czk)])
    data.append(["CELKEM", "", "", "", "", "", f"{_c(v.celkem_czk)} Kč"])
    blok.append(_tabulka(data, [18, 22, 24, 26, 24, 28, 32], zarovnat_vpravo_od=1, souhrn=True))
    vysvetleni = ("Firma doplatí zaměstnanci" if v.celkem_czk > 0 else
                  "Zaměstnanec vrací firmě" if v.celkem_czk < 0 else "Vyrovnáno")
    blok.append(Spacer(1, 4))
    blok.append(Paragraph(f"<b>{vysvetleni}: {_c(abs(v.celkem_czk))} Kč</b>", ZAKLAD))

    blok.append(Spacer(1, 12))
    podpis = Table([[f"Datum vyúčtování: {_d(h.datum_vyuctovani)}", "Podpis zaměstnance: ____________________"]],
                   colWidths=[87 * mm, 87 * mm])
    podpis.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "DejaVu", 9)]))
    blok.append(podpis)
    p.append(KeepTogether(blok))

    # 6. čestné prohlášení
    bez = bez_dokladu(vydaje)
    if bez:
        p += [PageBreak(), Spacer(1, 20), Paragraph("ČESTNÉ PROHLÁŠENÍ", STRED),
              Paragraph("o úhradě výdajů na služební cestě", ParagraphStyle("pod", parent=ZAKLAD, alignment=TA_CENTER)),
              Spacer(1, 18),
              Paragraph(f"Já, {h.jmeno}, čestně prohlašuji, že jsem v rámci služební cesty uhradil/a "
                        "níže uvedené částky bez možnosti doložit účetní doklad:", ZAKLAD),
              Spacer(1, 10)]
        data = [["Č.", "Popis", "Datum", "Částka", "Měna"]]
        data += [[str(i), x.popis, _d(x.datum), _c(x.castka), x.mena] for i, x in enumerate(bez, 1)]
        p.append(_tabulka(data, [12, 82, 28, 30, 22], zarovnat_vpravo_od=3))
        misto = h.misto_podpisu or "………"
        p += [Spacer(1, 16),
              Paragraph("Toto čestné prohlášení vydávám pro účely vyúčtování služební cesty.", ZAKLAD),
              Spacer(1, 24),
              Paragraph(f"V {misto} dne {_d(h.datum_vyuctovani)}", ZAKLAD),
              Spacer(1, 36),
              Paragraph("………………………………………<br/>" + h.jmeno, ZAKLAD)]

    doc.build(p)
    return buf.getvalue()
