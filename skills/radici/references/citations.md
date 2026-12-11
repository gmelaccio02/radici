# Archival Citations (Evidence Explained Style)

Every genealogical assertion must point back to a specific archival record so another researcher can relocate and inspect the exact item. Follow Elizabeth Shown Mills's **Evidence Explained** framework.

## 1. Three Citation Formats

Evidence Explained uses three distinct forms of every citation, each with a specific role:

| Format | Purpose | Punctuation & Structure |
| --- | --- | --- |
| **First Reference Note** | Complete footnote/endnote the first time a source is cited in a proof argument or dossier. | Clauses separated by commas; layers separated by semicolons; begins with jurisdiction/creator in natural order; ends with period. |
| **Subsequent Note** | Shortened footnote/endnote after the First Reference Note has already appeared. | Abbreviated creator/jurisdiction, short record series, exact item/page/name—just enough to distinguish it uniquely from all other cited sources. |
| **Source List Entry** | Alphabetical bibliography entry describing the overall volume, collection, or database (not an individual record or person). | Major elements separated by **periods**; begins with inverted/lead filing element (Jurisdiction, Archive, or Creator); omits individual person/act numbers. |

Use `radici cite` to generate consistent citations directly from `register.json`:

```bash
radici cite <register> --page 10 --record 31
radici cite <register> --page 10 --record 31 --style short
```

## 2. Citation Layers: Original vs. Digital Image vs. Derivative Index

Always describe **what you actually examined first**, then identify the underlying source in a separate layer separated by a semicolon:

1. **Single layer — Original record examined directly** (in an archive reading room):
   `Jurisdiction/Creator, Record Series, Volume, Folio/Record No., Subject & Date; Repository, City.`
2. **Two layers — Digital image of an original record** (online scan or microfilm):
   `<Layer 1: Original record details>; digital image, <Layer 2: Website/Provider (persistent URL : accessed Date), film/image number>.`
   *Note:* Start with the original record when you actually read an exact photographic image of it; the digital portal is the publication/provider layer.
3. **Derivative layer with `"citing"` — Database, index, or abstract** (no original image examined):
   `<Layer 1: Database/Index title, entry details, Provider (URL : accessed Date)>; citing <Layer 2: Underlying original archive, book, or film as reported by the database>.`
   *Critical rule:* When you only consulted a derivative index (e.g., CEMLA, a FamilySearch indexed extract, or `radici names`), **cite the index first** and use `"citing …"` for the original source it claims to abstract. Never pretend you saw the original image; add an explicit note that the original image must still be verified.

## 3. Examples by Record Type (Invented Names)

### 1. Italian Civil Registration (Digital Image — Portale Antenati)

- **First Reference Note:**
  > Archivio di Stato di Torino, *Stato civile napoleonico*, Comune di Rivoli, Nati 1811, act no. 42, Lorenzo Giuseppe Rossi, 19 March 1811; digital image, Ministero della Cultura, *Portale Antenati* (https://antenati.cultura.gov.it/ark:/12657/an_ua00000000 : accessed 8 December 2026), image 18 of 74 (p. 17, left).
- **Subsequent Note:**
  > AS Torino, Stato civile napoleonico, Rivoli, Nati 1811, act no. 42 (Lorenzo Giuseppe Rossi), image 18, *Portale Antenati*.
- **Source List Entry:**
  > Italy. Torino. Archivio di Stato di Torino. *Stato civile napoleonico*, Comune di Rivoli, Nati 1811. Digital images. Ministero della Cultura. *Portale Antenati*. https://antenati.cultura.gov.it : 2026.

### 2. Catholic Parish Register (Digital Image — FamilySearch)

- **First Reference Note:**
  > Parroquia de Nuestra Señora de la Merced (Buenos Aires, Argentina), *Libros de Bautismos*, Book 18, fol. 114v, entry no. 412, Juan Bautista Moretti, baptized 12 May 1874; digital image, *FamilySearch* (https://www.familysearch.org/ark:/61903/3:1:EXAMPLE : accessed 8 December 2026), FHL microfilm 1,098,421, image 245 of 610.
- **Subsequent Note:**
  > Parroquia N. S. de la Merced (Buenos Aires), Bautismos Book 18, fol. 114v, no. 412 (Juan Bautista Moretti, 1874), *FamilySearch* image 245.
- **Source List Entry:**
  > Parroquia de Nuestra Señora de la Merced (Buenos Aires, Argentina). *Libros de Bautismos*, 1872–1875. Digital images. *FamilySearch*. https://www.familysearch.org : 2026.

### 3. National or Provincial Census (Digital Image)

- **First Reference Note:**
  > Argentina, *Segundo Censo Nacional, 1895*, Province of Santa Fe, Department of Rosario, Section 4, p. 17, line 22, household of Bautista Moretti (age 32, born Italy); digital image, *FamilySearch* (https://www.familysearch.org/ark:/61903/3:1:EXAMPLE : accessed 8 December 2026), FHL microfilm 675,123, image 412; citing Archivo General de la Nación, Buenos Aires.
- **Subsequent Note:**
  > 1895 Argentina National Census, Santa Fe, Rosario, Sec. 4, p. 17, line 22 (Bautista Moretti household), *FamilySearch* image 412.
- **Source List Entry:**
  > Argentina. *Segundo Censo Nacional, 1895*, Province of Santa Fe, Department of Rosario. Digital images. *FamilySearch*. https://www.familysearch.org : 2026.

### 4. Ship Passenger Arrival List (Derivative Index vs. Original Manifest Image)

**A. Derivative index layer (CEMLA or FamilySearch index — image not yet examined):**

- **First Reference Note:**
  > Centro de Estudios Migratorios Latinoamericanos (CEMLA), "Base de Datos de Inmigrantes," database entry for G. B. Moretti (age 25, Italian, farmer, arrived 18 November 1888 on S.S. *Umberto I* from Genoa) : accessed 8 December 2026; citing Dirección General de Inmigración, *Libros de entradas de pasajeros de ultramar* (Port of Buenos Aires), 1888, p. 204. *Index entry only; original arrival ledger image not yet examined.*
- **Subsequent Note:**
  > CEMLA, "Base de Datos de Inmigrantes," entry for G. B. Moretti, S.S. *Umberto I*, 18 Nov 1888 (index only).
- **Source List Entry:**
  > Centro de Estudios Migratorios Latinoamericanos (CEMLA). "Base de Datos de Inmigrantes." Database. Buenos Aires. Accessed 2026.

**B. Derivative index layer (FamilySearch index — image not yet examined):**

- **First Reference Note:**
  > "New York Passenger Arrival Lists (Ellis Island), 1892–1924," database index, *FamilySearch* (https://www.familysearch.org : accessed 8 December 2026), entry for Carlo Bianchi, arrived 14 April 1909 on S.S. *Principe di Piemonte*; citing NARA microfilm publication T715, roll 1244, line 18. *Index entry only; verify both pages of original manifest image.*
- **Subsequent Note:**
  > "New York Passenger Arrival Lists," *FamilySearch* index, Carlo Bianchi, 14 Apr 1909 (index only).
- **Source List Entry:**
  > *FamilySearch*. "New York Passenger Arrival Lists (Ellis Island), 1892–1924." Database index. https://www.familysearch.org : 2026.

**C. Original manifest image examined (2-layer):**

- **First Reference Note:**
  > Passenger Lists of Vessels Arriving at New York, New York, 1897–1957, S.S. *Principe di Piemonte* (departed Genoa 31 March 1909, arrived New York 14 April 1909), List 12, p. 114 (two-page spread), line 18, Carlo Bianchi (age 24, born Saluzzo, Italy); digital image, NARA microfilm publication T715, roll 1244, *FamilySearch* (https://www.familysearch.org/ark:/61903/3:1:EXAMPLE : accessed 8 December 2026), images 512–513.
- **Subsequent Note:**
  > New York Passenger Lists, S.S. *Principe di Piemonte*, 14 Apr 1909, List 12, line 18 (Carlo Bianchi), images 512–513.
- **Source List Entry:**
  > United States. National Archives and Records Administration. *Passenger and Crew Lists of Vessels Arriving at New York, New York, 1897–1957*. Microfilm publication T715. Digital images. *FamilySearch*. https://www.familysearch.org : 2026.

### 5. Notarial Act (`Atto notarile` — Original Archive Consultation)

- **First Reference Note:**
  > Archivio di Stato di Torino, *Insinuazione di Torino*, Notary Giovanni Pietro Conti, register 1842, vol. 3, fols. 84r–86v, deed no. 119, marriage contract and dowry (*contratto dotale*) between Pietro Bianchi and Teresa Ferretti, 24 February 1842; Archivio di Stato di Torino, Turin, Italy.
- **Subsequent Note:**
  > AS Torino, Insinuazione di Torino, Not. G. P. Conti, 1842, vol. 3, fols. 84r–86v, no. 119 (Bianchi–Ferretti dowry).
- **Source List Entry:**
  > Italy. Torino. Archivio di Stato di Torino. *Insinuazione di Torino*, Notary Giovanni Pietro Conti, register 1842, vol. 3. Original manuscript volume.

### 6. Military Conscription List (`Lista di leva` — Original or Digital Image)

- **First Reference Note:**
  > Archivio di Stato di Cuneo, *Ufficio di Leva di Saluzzo*, *Liste di leva*, Classe 1868, Mandamento di Racconigi, Comune di Cavallermaggiore, entry no. 54 (extraction no. 118), Antonio Lombardi (born 7 October 1868, son of Michele and Rosa Conti; marked *renitente — emigrato in Argentina*); digital image, Archivio di Stato di Cuneo online portal (accessed 8 December 2026), image 29.
- **Subsequent Note:**
  > AS Cuneo, Ufficio di Leva di Saluzzo, Liste di leva, Classe 1868, Cavallermaggiore, no. 54 (Antonio Lombardi).
- **Source List Entry:**
  > Italy. Cuneo. Archivio di Stato di Cuneo. *Ufficio di Leva di Saluzzo*, *Liste di leva*, Classe 1868, Mandamento di Racconigi.

## 4. Citation Hygiene Checklist

- **Never collapse layers:** Keep the original archival reference clearly separated from the digital provider or derivative database.
- **Image number vs. folio/page number:** Always distinguish the 1-based scan position (`image 10 of 68`) from the handwritten/printed folio (`fol. 114v`, `p. 9, right`). In digitised printed lists and PDFs, "page N" in your notes means **position N in the file**, not the printed page number—state which one you cite.
- **Cite finding aids honestly:** When a volunteer transcription, blog or index led you to an act, cite it as a derivative (`"citing …"`) and record whether the act was **verified on the original** (e.g. *"verified on original image 42, 2026-12-01"*) or not yet.
- **Flag index-only leads:** Any assertion based solely on an index or database without examining the scan must carry an explicit caveat (*"index entry only; original image not yet examined"*) and be classified as a **derivative source** in `sources.json`.
- **Prefer persistent identifiers:** Preserve ARK permalinks (`ark:/...`), FHL/DGS microfilm numbers, and NARA roll/publication numbers over ephemeral viewer URLs.
- **Record the access date:** Online portals periodically re-index, split image groups, or change viewer endpoints.
