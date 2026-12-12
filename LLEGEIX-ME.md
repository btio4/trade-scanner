# Escàner R al mòbil

Una pàgina web que s'instal·la al mòbil com una app. Cada nit (després del tancament dels EUA) GitHub
analitza l'S&P 500 + Nasdaq-100 amb el patró R i el filtre de marcs alts. Tu només obres l'app i hi ha
les R del dia, sense ordinador i sense esperar.

Tot és gratuït. Necessites un compte de GitHub i uns 15 minuts, només la primera vegada.

## Instal·lació (una sola vegada)

### 1. Compte de GitHub
Entra a github.com i crea un compte gratuït (si ja en tens, salta aquest pas).

### 2. Crea el repositori
- A dalt a la dreta: **+ → New repository**.
- Nom: `trade-scanner` (pots posar-ne un altre).
- Marca **Public** (és necessari perquè la pàgina web sigui gratuïta; només contindrà la llista de R, cap dada personal).
- **No** marquis "Add a README".
- Prem **Create repository**.

### 3. Puja els fitxers
- A la pàgina del repositori buit, clica **uploading an existing file**.
- Descomprimeix el ZIP i **arrossega tot el contingut de la carpeta `trade-scanner`** (les carpetes `docs` i `.github`, i els fitxers `.py` i `requirements.txt`) a la finestra del navegador.
- Espera que acabi de pujar i prem **Commit changes**.

**Comprova que s'ha pujat la carpeta `.github`.** Ha de sortir `.github/workflows/scan.yml` a la llista de fitxers. Si no hi és (algunes vegades els fitxers amb punt al davant no s'arrosseguen):
1. **Add file → Create new file**.
2. Al nom escriu exactament: `.github/workflows/scan.yml` (en escriure les barres es creen les carpetes).
3. Obre el fitxer `scan.yml` del ZIP amb el Bloc de notes, copia'n tot el contingut i enganxa'l.
4. **Commit changes**.

### 4. Activa la pàgina web
- Al repositori: **Settings → Pages**.
- A *Source* tria **Deploy from a branch**.
- A *Branch* tria **main** i la carpeta **/docs**, i prem **Save**.
- Al cap d'un minut apareix l'adreça de la teva pàgina, del tipus
  `https://EL-TEU-USUARI.github.io/trade-scanner/`

### 5. Fes la primera anàlisi
- Pestanya **Actions**. Si et demana activar-les, accepta.
- Clica **Escàner R diari** (a l'esquerra) → **Run workflow** → **Run workflow**.
- Tarda entre 5 i 15 minuts. Quan surti una **marca verda ✔**, ja hi ha dades.
- Si surt una creu roja, clica'l, copia'm l'error i ho arreglem.

### 6. Instal·la l'app al mòbil
- Obre l'adreça de la pàgina al Chrome del mòbil.
- Menú **⋮ → Instal·la l'aplicació** (o **Afegeix a la pantalla d'inici**).
- Ja tens la icona "Escàner R" com qualsevol altra app.

## Ús diari

- Obre l'app: hi ha les R de l'última anàlisi. El botó **Actualitza** recarrega la pàgina amb les dades més noves.
- L'anàlisi s'executa sola de dilluns a divendres a les 22:30 UTC (23:30 a Catalunya a l'hivern, 00:30 a l'estiu).
- A **Ajustos i filtres** canvies capital, risc, marcs grans a favor, descartar/reduir risc, longs/shorts, dia/setmana i
  univers. Es queden guardats al telèfon i es calculen a l'instant (no cal tornar a analitzar).
- Cada targeta té un enllaç **Gràfic** que obre l'acció a TradingView per verificar el patró.
- Si vols una anàlisi immediata: al peu de la pàgina hi ha **Forçar una anàlisi ara**.

## Notes importants

- **Només velles confirmades.** L'anàlisi corre després del tancament i, si es llança durant la sessió, ignora la vela del dia.
- **Dades de Yahoo Finance.** De vegades Yahoo limita les peticions des de servidors. Si l'anàlisi no pot baixar
  almenys la meitat dels actius, no sobreescriu les dades anteriors. A dalt de la pàgina veuràs quants actius
  s'han analitzat; si és molt menys del total, avisa'm.
- **Tot el Nasdaq.** Per defecte s'analitza el Nasdaq-100. Per analitzar tot el Nasdaq (molts més actius, molt més lent),
  edita `.github/workflows/scan.yml` i canvia `--nasdaq 100` per `--nasdaq all`.
- Els preus són en dòlars; el capital que posis a l'app també s'ha d'entendre en dòlars (aproximat).
- Eina d'ajuda a la decisió, no un consell financer. Valida l'estratègia amb un backtest abans d'arriscar diners reals.

## Què conté el paquet

| Fitxer | Per a què serveix |
|---|---|
| `docs/index.html` | La pàgina/app del mòbil |
| `docs/data.json` | Les dades del dia (les sobreescriu l'anàlisi automàtica) |
| `scan_to_json.py` | Analitza els actius i genera `data.json` |
| `strat_screener.py` | La lògica del patró R (la mateixa que ja fas servir a l'ordinador) |
| `.github/workflows/scan.yml` | L'ordre que fa córrer l'anàlisi cada nit |
