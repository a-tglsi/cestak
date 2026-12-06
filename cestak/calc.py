"""Výpočet vyúčtování zahraniční pracovní cesty.

Logika odpovídá původní Excel šabloně (list „Stravné po dnech“ a „Souhrn“):

* stravné se počítá po kalendářních dnech (§ 170 zákoníku práce),
* za den se sečte veškerý čas v zahraničí a použije se sazba státu,
  kde byl zaměstnanec ten den nejdéle,
* pod 1 h nárok 0, 1–12 h 1/3 sazby, nad 12 do 18 h 2/3, nad 18 h plná sazba,
* krácení za každé bezplatné jídlo: 70 % (1/3), 35 % (2/3), 25 % (plná sazba),
* vše se převádí kurzem ČNB ke dni nástupu cesty (§ 183 odst. 5 ZP).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# ---------------------------------------------------------------- sazby
def nacti_sazby(rok: int = 2026) -> dict[str, tuple[str, float]]:
    """Vrátí {země: (měna, denní sazba)} z data/sazby_<rok>.csv."""
    soubor = DATA_DIR / f"sazby_{rok}.csv"
    with open(soubor, encoding="utf-8") as f:
        return {r["zeme"]: (r["mena"], float(r["sazba"])) for r in csv.DictReader(f)}


# ---------------------------------------------------------------- datové typy
@dataclass
class Usek:
    zeme: str
    vstup: datetime
    vystup: datetime
    mena: str = ""
    sazba: float = 0.0


@dataclass
class Zaloha:
    mena: str
    castka: float
    datum: date | None = None
    poznamka: str = ""


@dataclass
class Vydaj:
    popis: str
    mena: str
    castka: float
    uctovat: bool = True      # False = platila firma přímo, na zaměstnance se neúčtuje
    doklad: bool = True       # False = jde do čestného prohlášení
    datum: date | None = None
    cislo_dokladu: str = ""


@dataclass
class Den:
    datum: date
    hodiny_po_usecich: list[float]
    hodin_celkem: float
    usek: int | None            # index rozhodujícího úseku (0-based)
    zeme: str
    mena: str
    sazba: float
    podil: float
    jidel: int
    kraceni: float
    stravne: float


@dataclass
class RadekSouhrnu:
    mena: str
    kurz: float | None
    stravne: float
    vydaje: float
    zalohy: float

    @property
    def saldo(self) -> float:
        return self.stravne + self.vydaje - self.zalohy

    @property
    def saldo_czk(self) -> float | None:
        if self.kurz is None:
            return None
        return self.saldo * self.kurz


@dataclass
class Vysledek:
    dny: list[Den]
    stravne_po_usecich: list[float]
    souhrn: list[RadekSouhrnu]
    varovani: list[str] = field(default_factory=list)

    @property
    def celkem_czk(self) -> float:
        return round(sum(r.saldo_czk or 0 for r in self.souhrn), 2)


# ---------------------------------------------------------------- pravidla
def podil_sazby(hodin: float) -> float:
    if hodin < 1:
        return 0.0
    if hodin <= 12:
        return 1 / 3
    if hodin <= 18:
        return 2 / 3
    return 1.0


def kraceni_za_jidlo(podil: float) -> float:
    if podil == 0:
        return 0.0
    if podil == 1:
        return 0.25
    if podil > 0.5:
        return 0.35
    return 0.70


def _hodiny_v_dni(usek: Usek, den: date) -> float:
    zacatek = datetime.combine(den, datetime.min.time())
    konec = zacatek + timedelta(days=1)
    prekryv = min(usek.vystup, konec) - max(usek.vstup, zacatek)
    return round(max(0.0, prekryv.total_seconds() / 3600), 2)


# ---------------------------------------------------------------- výpočet
def stravne_po_dnech(useky: list[Usek], jidla: dict[date, int] | None = None) -> list[Den]:
    jidla = jidla or {}
    useky = [u for u in useky if u.zeme and u.vstup and u.vystup]
    if not useky:
        return []

    den = min(u.vstup for u in useky).date()
    posledni_vystup = max(u.vystup for u in useky)
    dny: list[Den] = []

    while datetime.combine(den, datetime.min.time()) < posledni_vystup:
        hodiny = [_hodiny_v_dni(u, den) for u in useky]
        celkem = min(24.0, sum(hodiny))
        if celkem == 0:
            dny.append(Den(den, hodiny, 0, None, "", "", 0, 0, 0, 0, 0))
        else:
            i = hodiny.index(max(hodiny))           # stát, kde byl nejdéle
            u = useky[i]
            podil = podil_sazby(celkem)
            kr = kraceni_za_jidlo(podil)
            n = int(jidla.get(den, 0) or 0)
            castka = round(max(0.0, u.sazba * podil * (1 - n * kr)), 2) if u.sazba else 0.0
            dny.append(Den(den, hodiny, celkem, i, u.zeme, u.mena, u.sazba, podil, n, kr, castka))
        den += timedelta(days=1)
    return dny


def zkontroluj_useky(useky: list[Usek], dny: list[Den]) -> list[str]:
    varovani = []
    for u in useky:
        if u.vstup and u.vystup and u.vystup < u.vstup:
            varovani.append(f"Úsek {u.zeme}: výstup je dřív než vstup.")
    if any(sum(d.hodiny_po_usecich) > 24.01 for d in dny):
        varovani.append("Úseky se časově překrývají – zkontroluj vstupy a výstupy.")
    return varovani


def spocitej(
    useky: list[Usek],
    zalohy: list[Zaloha],
    vydaje: list[Vydaj],
    kurzy: dict[str, float | None],
    jidla: dict[date, int] | None = None,
) -> Vysledek:
    dny = stravne_po_dnech(useky, jidla)
    platne = [u for u in useky if u.zeme and u.vstup and u.vystup]

    stravne_usek = [0.0] * len(platne)
    for d in dny:
        if d.usek is not None:
            stravne_usek[d.usek] += d.stravne

    meny: dict[str, RadekSouhrnu] = {}

    def radek(mena: str) -> RadekSouhrnu:
        if mena not in meny:
            kurz = 1.0 if mena == "CZK" else kurzy.get(mena)
            meny[mena] = RadekSouhrnu(mena, kurz, 0.0, 0.0, 0.0)
        return meny[mena]

    for u, s in zip(platne, stravne_usek):
        if s:
            radek(u.mena).stravne += s
    for v in vydaje:
        if v.uctovat and v.castka:
            radek(v.mena).vydaje += v.castka
    for z in zalohy:
        if z.castka:
            radek(z.mena).zalohy += z.castka

    varovani = zkontroluj_useky(platne, dny)
    chybi = [r.mena for r in meny.values() if r.kurz is None]
    if chybi:
        varovani.append("Chybí kurz pro: " + ", ".join(chybi) + " – doplň ho ručně.")

    souhrn = sorted(meny.values(), key=lambda r: (r.mena != "CZK", r.mena))
    return Vysledek(dny, [round(s, 2) for s in stravne_usek], souhrn, varovani)


def bez_dokladu(vydaje: list[Vydaj]) -> list[Vydaj]:
    """Výdaje do čestného prohlášení: účtují se, ale nemají doklad."""
    return [v for v in vydaje if v.uctovat and not v.doklad and v.castka]
