"""Výsledky musí sedět s původní Excel šablonou (stejná vstupní data, stejné výsledky)."""
from datetime import date, datetime

import pytest

from cestak.calc import Usek, Vydaj, Zaloha, bez_dokladu, nacti_sazby, spocitej

SAZBY = nacti_sazby(2026)


def usek(zeme, vstup, vystup):
    mena, sazba = SAZBY[zeme]
    return Usek(zeme, vstup, vystup, mena, sazba)


@pytest.fixture
def cesta():
    useky = [
        usek("Polsko", datetime(2026, 9, 29, 16, 30), datetime(2026, 9, 30, 4, 0)),
        usek("Ukrajina", datetime(2026, 9, 30, 4, 0), datetime(2026, 10, 10, 9, 0)),
        usek("Polsko", datetime(2026, 10, 10, 9, 0), datetime(2026, 10, 10, 15, 0)),
    ]
    zalohy = [Zaloha("CZK", 5000)]
    vydaje = [
        Vydaj("ubytování", "UAH", 22250),
        Vydaj("nafta", "UAH", 12976.58),
        Vydaj("ubytování", "UAH", 4560),
    ]
    kurzy = {"EUR": 24.415, "UAH": 0.47025}
    return useky, zalohy, vydaje, kurzy


def test_stravne_po_dnech_jako_excel(cesta):
    useky, zalohy, vydaje, kurzy = cesta
    v = spocitej(useky, zalohy, vydaje, kurzy)
    assert len(v.dny) == 12
    assert v.dny[0].stravne == 16.67          # 29. 9.: 7,5 h v Polsku → 1/3 z 50 EUR
    assert v.dny[1].zeme == "Ukrajina"         # 30. 9.: 4 h PL + 20 h UA → rozhoduje UA
    assert v.dny[-1].stravne == 30             # 10. 10.: 15 h → 2/3 z 45 EUR
    assert v.stravne_po_usecich == [16.67, 480, 0]


def test_celkove_saldo_jako_excel(cesta):
    v = spocitej(*cesta)
    souhrn = {r.mena: r for r in v.souhrn}
    assert souhrn["CZK"].saldo_czk == -5000
    assert souhrn["EUR"].saldo_czk == pytest.approx(12126.198, abs=0.01)
    assert souhrn["UAH"].saldo_czk == pytest.approx(18709.639, abs=0.01)
    assert v.celkem_czk == pytest.approx(25835.84, abs=0.01)
    assert v.varovani == []


def test_kraceni_za_jidla(cesta):
    useky, zalohy, vydaje, kurzy = cesta
    v = spocitej(useky, zalohy, vydaje, kurzy, jidla={date(2026, 10, 1): 1, date(2026, 10, 10): 2})
    den = {d.datum: d for d in v.dny}
    assert den[date(2026, 10, 1)].stravne == 33.75    # 45 × (1 − 0,25)
    assert den[date(2026, 10, 10)].stravne == 9.0     # 30 × (1 − 2 × 0,35)


def test_prekryv_useku_hlasi_varovani():
    useky = [
        usek("Polsko", datetime(2026, 5, 1, 8), datetime(2026, 5, 1, 20)),
        usek("Německo", datetime(2026, 5, 1, 10), datetime(2026, 5, 1, 23)),
    ]
    v = spocitej(useky, [], [], {"EUR": 25})
    assert any("překrývají" in w for w in v.varovani)


def test_cestne_prohlaseni_jen_bez_dokladu():
    vydaje = [Vydaj("taxi", "EUR", 20, doklad=False), Vydaj("hotel", "EUR", 100),
              Vydaj("letenka", "CZK", 5000, uctovat=False, doklad=False)]
    assert [v.popis for v in bez_dokladu(vydaje)] == ["taxi"]
