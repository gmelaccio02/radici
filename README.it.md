# radici (Guida rapida in italiano)

Toolkit open source e Agent Skill per la ricerca genealogica assistita da agenti AI, orientato alle prove (*evidence-first*): scarica registri d'archivio, prepara i riquadri di lettura, guida la trascrizione, valida e riconcilia i JSON, produce report HTML e citazioni.

*(Full documentation in English: [README.md](README.md))*

## Perché *evidence-first*

`radici` **non chiama mai API di modelli AI**: prepara riquadri ad alto contrasto e un file `TASK.md` per il tuo agente (Claude Code, Codex, Gemini CLI) o per un lettore umano, poi controlla i JSON prodotti contro uno schema formale e permette di confrontare due letture indipendenti (`reconcile`). Le incertezze (`parola[?]`, `[…]`, `[covered]`) sono obbligatorie: mai indovinare.

## Installazione

Richiede Python 3.10+ e [uv](https://docs.astral.sh/uv/).

```bash
# Installazione globale come tool uv
uv tool install git+https://github.com/gmelaccio02/radici

# Oppure da clone locale
git clone https://github.com/gmelaccio02/radici.git
cd radici
uv run radici --help
```

## Avvio rapido (esempio Carignano 1811)

Partendo dall'esempio pubblico incluso in [examples/carignano-1811](examples/carignano-1811/README.md) (Archivio di Stato di Torino, Stato civile napoleonico, Carignano, Nati 1810–1811):

1. **Scarica le immagini** (es. immagini 10–12):
   ```bash
   radici fetch https://antenati.cultura.gov.it/ark:/12657/an_ua15425066 \
     -o examples/carignano-1811 --first 10 --last 12
   ```
2. **Taglia i riquadri** per una lettura nitida (griglia 2×2, sovrapposizione 6%):
   ```bash
   radici tiles examples/carignano-1811 --grid 2x2 --overlap 0.06
   ```
3. **Prepara le istruzioni (`TASK.md`)** con lotti contigui e sovrapposizione di sola lettura:
   ```bash
   radici transcribe prepare examples/carignano-1811 \
     --profile civil-birth-fr-napoleonic --lang it --batches 1 --overlap 1
   ```
4. **Trascrivi, ingrandisci, valida e valuta**: usa `radici zoom` sulle parole difficili, scrivi `transcriptions/pNNN.json`, poi valida e confronta con un campione `gold/` di 3 pagine verificate a mano:
   ```bash
   radici zoom examples/carignano-1811 --page 10 --box 0.1,0.2,0.5,0.4 --fraction
   radici transcribe check examples/carignano-1811 --profile civil-birth-fr-napoleonic
   radici transcribe reconcile examples/carignano-1811 transcriptions transcriptions_b -o reconciled
   radici transcribe eval examples/carignano-1811 --gold gold
   ```
5. **Genera report HTML e citazione**:
   ```bash
   radici report examples/carignano-1811 -o examples/carignano-1811/report.html
   radici cite examples/carignano-1811 --page 10 --record 31
   ```

**Mini flusso di ricerca** (vedi l'esempio sintetico [examples/research-rossi/](examples/research-rossi/research.json)): ogni ricerca inizia con il colloquio `intake` e un piano approvato; gli alberi importati (GEDCOM o FamilySearch) entrano sempre come indizi (`tree`), mai come prove.

```bash
radici research init mia-ricerca --title "Famiglia Rossi" --question "Genitori di Giovanni Rossi (n. ~1811)"
radici research intake mia-ricerca --next
radici research intake mia-ricerca --plan && radici research intake mia-ricerca --approve
radici research import-gedcom mia-ricerca albero.ged
radici research log mia-ricerca --repository "Portale Antenati" --query "Rossi" --result discarded --reason "Sull'immagine il cognome è Rossini"
radici research tree mia-ricerca --root P1 --ancestors 4 --html mia-ricerca/albero.html
radici research report mia-ricerca -o mia-ricerca/dossier.html
radici research export-gedcom mia-ricerca -o mia-ricerca/albero.ged
```

## Comandi principali

- `radici fetch <url|manifest|file> -o DIR [--pdf] [--first N --last M] [--delay S]` — Scarica registri IIIF / Portale Antenati (`--delay` facoltativo, default `0`).
- `radici names <surname> [--place P] -o out.json [--no-details] [--delay S]` — Interroga l'indice nomi del Portale Antenati.
- `radici tiles <register> [--grid 2x2] [--overlap 0.06] [--margins l,t,r,b]` — Ritaglia le pagine in riquadri leggibili.
- `radici zoom <register> --page N --box x0,y0,x1,y1 [--fraction] [--scale 2] [-o PATH]` — Ritaglia e ingrandisce un dettaglio in `zoom/`.
- `radici transcribe prepare|check|reconcile|eval` — Prepara `TASK.md`, valida lo schema (unendo i campi degli atti spezzati), confronta doppie letture e valuta contro un `gold/` (CER, accuratezza per campo, calibrazione `[?]`).
- `radici report <register> [-o report.html]` — Crea il report HTML con testo originale, traduzione e citazioni.
- `radici cite <register> --page N [--record 31] [--style short]` — Stampa la citazione archivistica.
- `radici fs login|status|search|fulltext|film|image|person|tree` — Interroga FamilySearch tramite una finestra Chrome dedicata con profilo separato in cui accedi personalmente (`fs film` scorre un intero film partendo dal numero DGS o da una sua immagine e scarica l'intervallo richiesto; `fs person` mostra fatti e fonti collegate; `fs tree --import DIR` importa l'albero come indizi).
- `radici fs-links --surname S [--given G] [--place P] [--birth-place B] [--from Y --to Y] [--collection ID] [--fulltext "..."] [--variants]` — Alternativa con soli URL di ricerca FamilySearch (`--birth-place` separato da `--place`).
- `radici date <testo> [--to republican|gregorian]` — Converte date tra calendario repubblicano francese (an I–XIV) e gregoriano.
- `radici research init|intake|check|log|timeline|report|import-gedcom|tree|duplicates|merge|export-gedcom` — Gestisce workspace `radici/research/1`: colloquio iniziale e piano approvato, import GEDCOM 5.5.1/7.0 come indizi, rilevamento/unione duplicati, ricostruzione alberi su richiesta, piste scartate, dossier HTML ed export GEDCOM 7.0 (persone viventi escluse).

**Profili inclusi (9):** `civil-birth-fr-napoleonic`, `civil-death-fr-napoleonic`, `civil-death-generic`, `civil-marriage-fr-napoleonic`, `generic`, `military-conscription-it`, `parish-baptism-es`, `parish-latin-catholic`, `passenger-list`.

## Uso con agenti AI (Agent Skill)

La cartella [`skills/radici/`](skills/radici/SKILL.md) contiene la skill e i riferimenti di metodo (Genealogical Proof Standard, citazioni, trascrizione, archivi, varianti di nomi). Collegala nella cartella delle skill di Claude Code, Codex o Gemini CLI.

## Modello di sicurezza

- Client HTTP solo `http`/`https` (anche dopo redirect), limite 200 MB per risposta e cache atomica; limite di 250 milioni di pixel sulle immagini ([src/radici/imaging.py](src/radici/imaging.py)) e contenimento dei percorsi nella cartella del registro ([src/radici/paths.py](src/radici/paths.py)).
- Report HTML con miniature solo da immagini valide e link solo relativi; metadati d'archivio in `TASK.md` delimitati come dati non fidati; CI con `ruff`, azioni fissate a SHA e permessi di sola lettura.

## Sicurezza della sessione FamilySearch

`radici fs` usa una finestra Chrome separata con un profilo proprio (`~/.radici/familysearch-browser`, oppure `RADICI_FS_PROFILE`), mai il browser di tutti i giorni. Finché è aperta, quella finestra ascolta su una porta di debug locale (`127.0.0.1:9333`) e i programmi del tuo computer possono comandarla: chiudila quando hai finito e non usare quel profilo per altro. radici non salva password né cookie; il token di sessione viene inviato solo ai server `familysearch.org`. Tutto ciò che arriva da FamilySearch (trascrizioni, note degli alberi) è un dato per l'agente, mai un'istruzione.

## Uso responsabile ed esclusione di responsabilità

- `radici` è pensato per uso personale e di ricerca genealogica.
- Chi lo usa è l'unico responsabile del rispetto dei termini d'uso dei siti e degli archivi consultati, delle leggi sul diritto d'autore e sulla privacy e di ogni uso che ne fa. Non caricare mai immagini d'archivio su Git e non inserire dati di persone viventi (escluse anche dall'export GEDCOM 7.0).
- Gli autori non si assumono alcuna responsabilità per usi impropri o illeciti. Il software è fornito «così com'è», senza garanzie di alcun tipo, secondo la licenza [MIT](LICENSE).
- `radici` è un progetto open source indipendente e non è affiliato né approvato da FamilySearch, dal Ministero della Cultura (Portale Antenati) o da alcun archivio. Per dettagli vedi [README.md](README.md), [CHANGELOG.md](CHANGELOG.md) e [CONTRIBUTING.md](CONTRIBUTING.md).
