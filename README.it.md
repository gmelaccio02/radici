# radici (guida in italiano)

Toolkit open source e Agent Skill per la ricerca genealogica con agenti AI, orientato alle prove (*evidence-first*): trova, scarica, prepara, trascrive, verifica e cita documenti storici dagli archivi di tutto il mondo.

*(Full documentation in English: [README.md](README.md))*

`radici` trasforma il tuo agente AI — Claude Code, Codex o Gemini CLI — in un assistente di ricerca genealogica scrupoloso. Tu dici chi stai cercando; l'agente pianifica la ricerca, trova e scarica i documenti originali, legge la vecchia grafia segnalando ogni dubbio, costruisce l'albero un legame alla volta e cita l'immagine esatta dietro ogni fatto. Tutto resta in semplici file sul tuo computer, così tu — o un secondo lettore — potete controllare ogni passaggio.

## Cosa fa

- **Pianifica prima di cercare.** Una breve intervista adattiva (`radici research intake`) chiede cosa sai già — nomi, date approssimative, luoghi, documenti di casa, racconti di famiglia — salta ciò che conosce già e trasforma le risposte in un piano di ricerca con i tipi di atti da consultare per primi.
- **Cerca negli archivi.**
  - *Portale Antenati*: scarica i registri e cerca nell'indice dei nomi (`radici fetch`, `radici names`), ed elenca tutti i registri di un comune e di un anno, compresi indici separati e decennali (`radici antenati registers`), anche tramite un browser dedicato quando le richieste dirette sono bloccate (`--browser`).
  - *Qualsiasi archivio IIIF nel mondo*: scarica a partire dal link del manifest (`radici fetch`).
  - *FamilySearch*, con il tuo browser e il tuo account: atti indicizzati, ricerca a testo pieno negli atti non indicizzati, film digitali, immagini a piena risoluzione, persone del Family Tree con le loro fonti, antenati e discendenti (`radici fs …`).
- **Scarica gli originali alla massima risoluzione** — la qualità più alta che l'archivio mette a disposizione — con i metadati d'archivio e i link permanenti; i download riprendono da dove si erano fermati e possono produrre anche un PDF.
- **Prepara le pagine per la lettura.** Riquadri sovrapposti ad alto contrasto (`radici tiles`), ingrandimenti dei passaggi difficili (`radici zoom`) e conversione delle date del calendario rivoluzionario francese (`radici date`).
- **Trascrive senza indovinare.** Scrive un compito circoscritto per l'agente o per un lettore umano (`radici transcribe prepare`), valida il risultato con uno schema (`check`), confronta due letture indipendenti (`reconcile`) e misura l'accuratezza su pagine verificate a mano (`eval`). Parole dubbie, passi illeggibili e zone coperte vanno segnalati, mai riempiti.
- **Costruisce l'albero dalle prove.** Uno spazio di ricerca raccoglie persone, eventi, relazioni e fonti. Importa file GEDCOM o alberi FamilySearch come indizi — mai come prove — trova e unisce i duplicati e ricostruisce su richiesta alberi di antenati o discendenti, con ogni legame segnato come provato o non provato (`radici research …`).
- **Cita e documenta.** Citazione esatta per ogni immagine (`radici cite`), cronologia per persona, report HTML e dossier di ricerca autonomi, esportazione GEDCOM 7.0 che esclude le persone viventi.

## Come funziona in pratica

Parli al tuo agente con parole normali:

> «Cerco il mio trisnonno Giovanni Rossi, nato intorno al 1811 vicino a Carignano, in Piemonte.»

1. **Intervista.** L'agente chiede cosa sai già (genitori, documenti, racconti) e propone un piano: prima i registri delle nascite di Carignano 1810–1812, poi i matrimoni.
2. **Ricerca.** Controlla l'indice dei nomi del Portale Antenati e FamilySearch e trova il registro delle nascite di Carignano del 1811.
3. **Download e preparazione.** Scarica le pagine alla massima risoluzione e le divide in riquadri leggibili.
4. **Lettura.** Trascrive l'atto — scritto in francese, come gli atti civili del Piemonte napoleonico — segnalando ogni parola dubbia; una seconda lettura indipendente viene confrontata con la prima.
5. **Registrazione.** Nascita, genitori e fonte entrano nello spazio di ricerca; i legami non ancora sostenuti da un documento restano «non provati».
6. **Risultato.** Ottieni l'albero, un dossier con ogni trascrizione accanto all'immagine originale e una citazione per ogni fatto.

## A chi serve, e cosa non è

- **Serve** a chiunque ricostruisca la storia della propria famiglia con un agente AI: da chi cerca per la prima volta i bisnonni ai genealogisti che vogliono trascrizioni verificabili. Tu parli con l'agente; l'agente usa i comandi.
- **Non è** un servizio online né una banca dati. Funziona sul tuo computer e lì conserva la ricerca; non chiama mai da solo API di modelli AI; usa il tuo account FamilySearch in un browser dedicato; e non sostituisce la lettura dell'atto originale quando un fatto conta.

## Perché *evidence-first*

`radici` **non chiama mai API di modelli AI**: prepara riquadri ad alto contrasto e un file `TASK.md` per il tuo agente (Claude Code, Codex, Gemini CLI) o per un lettore umano, poi controlla i JSON prodotti contro uno schema formale e permette di confrontare due letture indipendenti (`reconcile`). Le incertezze (`parola[?]`, `[…]`, `[covered]`) sono obbligatorie: mai indovinare.

## Installazione

Richiede Python 3.11+ e [uv](https://docs.astral.sh/uv/).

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
- `radici antenati registers --place P [--year Y] [--type T] [--browser]` — Elenca tutti i registri del Portale Antenati di un comune e anno, indici compresi.
- `radici ocr <register>` e `radici find-name <register> <cognome> [--variants]` — OCR di elenchi a stampa con tesseract e ricerca approssimata del cognome, con le pagine da verificare a vista.
- `radici research summary|find|coverage|verify|relationship|ancestors <dir> ...` — Riprendere una ricerca (provato e ipotesi), cercare nel dossier, copertura delle ricerche, atti verificati sull'originale, parentela e grado civile, antenati con numerazione Sosa.
- `radici date <testo> [--to republican|gregorian]` — Converte date tra calendario repubblicano francese (an I–XIV) e gregoriano.
- `radici research init|intake|check|log|timeline|report|import-gedcom|tree|duplicates|merge|export-gedcom` — Gestisce workspace `radici/research/1`: colloquio iniziale e piano approvato, import GEDCOM 5.5.1/7.0 come indizi, rilevamento/unione duplicati, ricostruzione alberi su richiesta, piste scartate, dossier HTML ed export GEDCOM 7.0 (persone viventi escluse).

**Profili inclusi (9):** `civil-birth-fr-napoleonic`, `civil-death-fr-napoleonic`, `civil-death-generic`, `civil-marriage-fr-napoleonic`, `generic`, `military-conscription-it`, `parish-baptism-es`, `parish-latin-catholic`, `passenger-list`.

## Uso con agenti AI (Agent Skill)

Dove non si possono installare pacchetti (per esempio una chat con sandbox), `python scripts/build_skill_zip.py` crea `dist/radici-skill.zip` con il CLI incluso, da avviare con `PYTHONPATH=<cartella-skill>/vendor python3 -m radici`. Se la verifica TLS di un archivio fallisce perché il Python non ha il certificato radice, installa l'extra facoltativo `radici[truststore]`.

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
