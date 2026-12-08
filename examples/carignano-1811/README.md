# Example: Carignano Births, 1810–1811

A public historical register example demonstrating the `radici` folder structure and JSON schemas.

- **Archive:** Archivio di Stato di Torino — *Stato civile napoleonico*, Carignano, *Nati* 1810–1811
- **Source:** [Portale Antenati (`ark:/12657/an_ua15425066`)](https://antenati.cultura.gov.it/ark:/12657/an_ua15425066)
- **Language of records:** French (Napoleonic administration, *département du Pô*), with Italian translations
- **Scope:** Public 1811 civil register (68 images total; sample transcriptions cover images 10–12, records #29–#40)

> **Important warning:** The sample transcriptions in `transcriptions/` were produced by an AI model (`claude (AI reading, not human-verified)`) and have **not** been verified by a human researcher. Always inspect the original archival images before relying on any name, date, or relationship.

## What is included

- `register.json` — Register metadata (`radici/register/1`) for all 68 IIIF canvases. Downloaded image files are intentionally omitted (never committed to git).
- `transcriptions/p010.json` — Image 10: records #29, #30, #31, #32, and start of #33.
- `transcriptions/p011.json` — Image 11: continuation of #33, record #34 (foundling), #35 (split across sides), #36, and start of #37.
- `transcriptions/p012.json` — Image 12: continuation of #37, records #38, #39, and #40.

## Re-download the images and try the workflow

Download images 10–12 directly from Portale Antenati into this folder (images are git-ignored):

```bash
radici fetch https://antenati.cultura.gov.it/ark:/12657/an_ua15425066 \
  -o examples/carignano-1811 --first 10 --last 12
```

Generate reading tiles:

```bash
radici tiles examples/carignano-1811 --grid 2x2 --overlap 0.06
```

Validate the sample transcriptions against `transcription.schema.json`:

```bash
radici transcribe check examples/carignano-1811 --profile civil-birth-fr-napoleonic
```

Generate an HTML report and a citation for record #31 on image 10:

```bash
radici report examples/carignano-1811 -o examples/carignano-1811/report.html
radici cite examples/carignano-1811 --page 10 --record 31
```
