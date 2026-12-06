"""Kurzy ČNB ke dni nástupu cesty.

* hlavní měny (EUR, USD, PLN…) – denní kurzovní lístek k danému datu,
* ostatní měny (UAH, MDL…) – ČNB je vyhlašuje měsíčně, bere se lístek
  z předchozího měsíce (stejně jako v makru původní Excel šablony).
"""
from __future__ import annotations

from datetime import date

import requests

API = "https://api.cnb.cz/cnbapi"
TIMEOUT = 10


def _kurzy_z_odpovedi(data: dict) -> dict[str, float]:
    return {r["currencyCode"]: r["rate"] / r["amount"] for r in data.get("rates", [])}


def hlavni_meny(den: date) -> dict[str, float]:
    r = requests.get(f"{API}/exrates/daily", params={"date": den.isoformat(), "lang": "CZ"}, timeout=TIMEOUT)
    r.raise_for_status()
    return _kurzy_z_odpovedi(r.json())


def ostatni_meny(den: date) -> dict[str, float]:
    rok, mesic = (den.year, den.month - 1) if den.month > 1 else (den.year - 1, 12)
    r = requests.get(f"{API}/fxrates/daily-month", params={"yearMonth": f"{rok}-{mesic:02d}", "lang": "CZ"},
                     timeout=TIMEOUT)
    r.raise_for_status()
    kurzy: dict[str, float] = {}
    for rate in r.json().get("rates", []):
        kurzy.setdefault(rate["currencyCode"], rate["rate"] / rate["amount"])
    return kurzy


def kurzy_k_datu(den: date, meny: set[str]) -> tuple[dict[str, float], list[str]]:
    """Vrátí ({měna: CZK za 1 jednotku}, [chyby]) pro požadované měny."""
    meny = {m for m in meny if m and m != "CZK"}
    vysledek: dict[str, float] = {}
    chyby: list[str] = []
    if not meny:
        return vysledek, chyby
    try:
        hlavni = hlavni_meny(den)
        vysledek.update({m: hlavni[m] for m in meny if m in hlavni})
    except requests.RequestException as e:
        chyby.append(f"Denní kurzy ČNB se nepodařilo stáhnout ({e.__class__.__name__}).")
    zbyva = meny - vysledek.keys()
    if zbyva:
        try:
            ostatni = ostatni_meny(den)
            vysledek.update({m: ostatni[m] for m in zbyva if m in ostatni})
        except requests.RequestException as e:
            chyby.append(f"Kurzy ostatních měn ČNB se nepodařilo stáhnout ({e.__class__.__name__}).")
    return vysledek, chyby
