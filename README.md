[README.md](https://github.com/user-attachments/files/35949175/README.md)
# 🧳 Cesťák – vyúčtování zahraniční pracovní cesty

Webová aplikace, která spočítá vyúčtování zahraniční pracovní cesty podle zákoníku práce, sama stáhne kurzy ČNB a vygeneruje PDF k podpisu včetně čestného prohlášení.

**▶ Živé demo:** https://cestak-vyuctovani.streamlit.app

![Zadání cesty](docs/01-zadani-cesty.png)

---

## Problém

Vyúčtování zahraniční cesty patří k nejotravnějším papírům v kanceláři:

- **Stravné se počítá po kalendářních dnech.** Když zaměstnanec projede během jednoho dne víc států, platí sazba toho, kde byl nejdéle (§ 170 ZP). Výsledná částka navíc závisí na počtu hodin (1/3, 2/3, plná) a krátí se za každé bezplatné jídlo.
- **Výdaje jsou v několika měnách** a všechno se musí přepočítat kurzem ČNB ke dni nástupu cesty (§ 183 ZP). Méně obvyklé měny (UAH, MDL) ČNB vyhlašuje jen měsíčně.
- **Výdaje bez účtenky** se musí doložit čestným prohlášením.

Zaměstnanec vyplnil cestovní příkaz a veškeré počítání pak zůstalo na účetní. Musela rozpočítat, kolik hodin byl zaměstnanec v které zemi, dohledat sazby z vyhlášky, kurzy ČNB ke dni nástupu cesty a ručně přepočítat zálohy a výdaje v různých měnách.

## Vývoj: Excel → aplikace

**1. verze: Excel s VBA makrem.** Nejdřív jsem postavila šablonu v Excelu: výpočet stravného po dnech přes vzorce, makro, které stahovalo kurzy z API ČNB, a automaticky generované čestné prohlášení. Šablonu jsme používali v práci. Excel ale vyžaduje povolená makra, při vkládání řádků se rozbíjí vzorce a nedá se snadno sdílet.

**2. verze: tahle aplikace.** Celou logiku jsem přepsala do Pythonu. Výpočty jsou oddělené od UI a pokryté testy, které ověřují, že aplikace dává **na korunu stejné výsledky jako původní Excel**.

## Výsledek

- **Účetní už nic nepočítá.** Dostane hotové vyúčtování se stravným po dnech, kurzy ČNB a finálním saldem, které jen zaúčtuje a vyplatí.
- **Výpočet je pokaždé stejný** a jde ho zpětně zkontrolovat, protože u každého dne je vidět rozhodující stát, počet hodin a nárok.
- **Čestné prohlášení** pro výdaje bez dokladu vznikne automaticky.

## Co aplikace umí

- **Úseky cesty:** vybereš zemi a měna i sazba se doplní samy podle vyhlášky č. 489/2025 Sb. (176 zemí).
- **Stravné po dnech:** za každý den spočítá hodiny v zahraničí a určí rozhodující stát i nárok (1/3, 2/3, plná). Do tabulky jen dopíšeš počet bezplatných jídel.
- **Kurzy ČNB** stáhne automaticky ke dni nástupu cesty, a to včetně „ostatních měn“ z měsíčního lístku. Kurz jde i ručně přepsat.
- **Zálohy a výdaje** v libovolných měnách. U výdaje se dá označit, že ho platila firma přímo, nebo že k němu chybí doklad.
- **Souhrn** podle měn a finální saldo v Kč: kolik firma doplácí, nebo kolik zaměstnanec vrací.
- **Kontroly:** upozorní na překrývající se úseky, výstup ze země dřív než vstup a chybějící kurz.
- **PDF k podpisu:** vyúčtování a čestné prohlášení pro výdaje bez dokladu, které se vytvoří automaticky.

![Stravné po dnech](docs/02-stravne-po-dnech.png)

![Souhrn a export](docs/03-souhrn-a-export.png)

**Ukázka výstupu:** [docs/ukazka-vyuctovani.pdf](docs/ukazka-vyuctovani.pdf)

<img src="docs/04-pdf-vyuctovani.png" width="420" alt="PDF vyúčtování">

## Pravidla výpočtu

| Doba v zahraničí za den | Nárok | Krácení za 1 bezplatné jídlo |
|---|---|---|
| méně než 1 h | 0 | – |
| 1–12 h | 1/3 sazby | 70 % |
| nad 12 do 18 h | 2/3 sazby | 35 % |
| nad 18 h | plná sazba | 25 % |

Sazby jsou uložené v `data/sazby_2026.csv`. Když ministerstvo vydá novou vyhlášku, stačí přidat nový soubor.

## Technologie

| Část | Použito |
|---|---|
| UI | Python, Streamlit (editovatelné tabulky) |
| Výpočty | čistý Python (`cestak/calc.py`), bez závislosti na UI |
| Kurzy | REST API ČNB (`api.cnb.cz`) |
| PDF | ReportLab |
| Testy | pytest – výsledky porovnané s původní Excel šablonou |

```
app.py              # Streamlit UI
cestak/calc.py      # stravné po dnech, souhrn podle měn, kontroly
cestak/cnb.py       # stahování kurzů ČNB
cestak/pdf.py       # PDF vyúčtování + čestné prohlášení
data/sazby_2026.csv # sazby zahraničního stravného
tests/              # testy proti výsledkům z Excelu
```

## Spuštění

```bash
pip install -r requirements.txt
streamlit run app.py
```

Testy: `pip install pytest && python -m pytest`

Aplikace je předvyplněná ukázkovými daty (smyšlený zaměstnanec, reálné sazby a kurzy).

---

**Autorka:** Adéla Tölgyesi · [LinkedIn] · adela.tolgyesi@outlook.com
