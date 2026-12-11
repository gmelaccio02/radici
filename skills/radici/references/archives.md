# World Archives Reference

Overview of key archival institutions and digital portals used in genealogy workflows, detailing holdings, access modes, how `radici` interacts with each, and practical caveats.

## Italy — Portale Antenati (Ministero della Cultura)

- **URL:** `https://antenati.cultura.gov.it`
- **Holdings:** Digitized civil registration held by Italian State Archives (*Stato civile napoleonico*, *Stato civile della restaurazione*, *Stato civile italiano*), broadly covering ~1802/1806–1940s depending on the province, plus partial alphabetical name indexes and some *allegati* (marriage supporting dossiers).
- **Access & `radici` integration:**
  - `radici names <surname> [--place P] -o out.json` queries the public name index.
  - `radici fetch <ark-url> -o DIR` resolves the public IIIF manifest and downloads register images (`--delay` optional, default `0`).
- **Caveats:** Name-index coverage is uneven and contains frequent clerical/transcription typos. Many registers are unindexed—browse by *Archivio di Stato* -> *Comune* -> year and use chronological binary search inside a volume. Expect tight bindings, microfilm targets, and occasional out-of-order scans.
- **Index anatomy:** Annual indexes are usually bound at the **end** (sometimes the start) of each year's volume; some years have a **separate register** titled "…, indice" listed next to the acts; **decennial indexes** (*indici decennali*) cover ten years. Entries may be sorted by surname, by given name, or chronologically within each initial letter; Bourbon-era (Two Sicilies) indexes often add the parents' names. Before declaring an index missing, open the first and last images of every volume of the year and the complete register list for that year.
- **Coverage first:** Check which years and series each *Archivio di Stato* has actually published (some stop around 1910, some publish births only to an earlier year); record the coverage in the log before concluding a negative.
- **Two Sicilies marriages (1809–1865):** The civil register records the *solenne promessa di matrimonio* (solemn promise); the church celebration is added later as a **marginal note** with its date. Cite both dates.
- ***Allegati* / *processetti*:** Marriage supplements (birth extracts of the spouses, death acts of deceased parents, publication of banns) are filed in separate volumes; they often bridge a generation.
- **Downloads vs. viewer:** Cloudflare may block direct image downloads from sandboxes or scripts; the portal's own browser viewer still works—read there and cite the image number it shows.

## Italy — Archivi di Stato & Archivio Centrale dello Stato (ACS)

- **Institutions:** Provincial *Archivi di Stato* (one per historical province) and the *Archivio Centrale dello Stato* (Rome).
- **Holdings:**
  - **Provincial *Archivi di Stato*:** Military conscription rolls (*liste di leva*, *ruoli/fogli matricolari*), notarial protocols (*atti notarili* / *insinuazione*), historical land cadastres (*catasti*), court and police/passport files (*questura*, *prefettura*), pre-unification civil registers, and *stati civili* tribunal copies.
  - **Archivio Centrale dello Stato (ACS, Rome):** Central ministries of the Kingdom and Republic of Italy—notably the *Casellario Politico Centrale* (files on monitored citizens and emigrants), central military and officer personnel records, Ministry of Interior/Public Works archives, and national citizenship/administrative dossiers.
- **Access:** Selected provincial archives publish online portals (especially *liste di leva* and *catasti*); otherwise accessible via formal email/PEC archival requests or on-site consultation.
- **Caveats:** Essential when civil registration is missing, burned, or pre-1866. *Liste di leva* and *fogli matricolari* are prime decisive documents for emigrants because they state exact birth dates, both parents' names, and often emigration or *renitenza* notes. Always identify the historical *provincia* and *circondario* at the date of the event.

## Italy — BeWeB & Italian Diocesan / Parish Archives

- **Institution & Portal:** *BeWeB — Beni Ecclesiastici in Web* (`https://www.beweb.chiesacattolica.it`, Conferenza Episcopale Italiana), *Archivi Diocesani*, and local *Archivi Parrocchiali*.
- **Holdings:**
  - **BeWeB:** National catalog of Italian Catholic ecclesiastical cultural heritage—lists dioceses, parishes (including suppressed or renamed parishes), archival inventories, and historical parish boundaries.
  - **Diocesan & Parish Archives:** Original sacramental registers (*baptismi, matrimonia, mortuorum*, *status animarum*) from the late 16th century onward, marriage process files (*processetti matrimoniali*), and consanguinity dispensations.
- **Access:** BeWeB is free online for locating the right parish/diocese and checking archival inventories; actual sacramental registers are rarely digitized publicly on BeWeB and must be consulted via diocesan portals (where available), FamilySearch (for microfilmed dioceses), or written/in-person requests to the diocesan or parish archive.
- **Caveats:** Essential where the Restoration suspended civil registration—Piedmont (Kingdom of Sardinia), Lombardy-Venetia and the Papal States—from **1814/1815 to 1865** (to **1871** in Veneto, Mantua and Rome); Tuscany (1817–1865), Parma and the Two Sicilies kept civil status, so check those first and all pre-1802/1806 research. Parish boundaries do not always match modern municipal borders—verify parish jurisdiction on BeWeB before writing an archive.

## Global — FamilySearch

- **URL:** `https://www.familysearch.org`
- **Holdings:** One of the largest global collections of microfilmed and digitized civil registers, Catholic and Protestant parish books, national censuses, immigration lists, notarial protocols, AI-assisted **Full-Text Search** over unindexed manuscripts, and the collaborative **Family Tree**.
- **Access & `radici` integration:**
  - `radici fs` queries FamilySearch through the user's own logged-in dedicated Chrome profile (`radici fs login`, `radici fs status`):
    - Indexed records: `radici fs search --surname ... [--given ...] [--birth-place ...] [--any-place ...] [--from Y --to Y]`
    - Unindexed full-text search: `radici fs fulltext "<text>" [--place ...] [--from Y --to Y]`
    - Film browsing and image download: `radici fs film <DGS number | image ARK> [--from-image N --to-image M] [--download DIR]` lists every image of a digital film (and where a given image sits), `--collection` browses a collection's waypoints instead; `radici fs image <ark_or_url> -o page.jpg` saves one page at full resolution. When a full-text hit is on a film, read the neighbouring pages too: entries continue across pages and indexes sit at the start or end of each volume.
    - Family Tree inspection and import as leads: `radici fs person <PID>`, `radici fs tree <PID> [--generations N] [--descendants N] [--import DIR]`
  - `radici fs-links` remains available as a URL-only alternative when not using a browser session.
- **Caveats:**
  - **Family Tree entries are leads (`provenance: tree`), never proof.** Always verify relationships and dates against original record images before upgrading an assertion to `document`.
  - Many collections are **Catalog-only** (unindexed images browsable by locality and film/DGS number—never stop at indexed search!).
  - **Italian tribunal copies after 1866** (e.g. *Tribunale* collections for several Tuscan and Emilian provinces) are often **browse-only**: a name search returning nothing does not mean the area is not covered—check the collection's browsable images before concluding.
  - Some films are restricted to FamilySearch Centers or affiliate libraries due to archive contracts.
  - Full-Text Search is invaluable for unindexed notarial deeds and arrival books, but handwritten OCR misses distorted spellings and collections often have multi-year gaps—always log which films and years were actually covered.

## France — Archives départementales

- **Institutions:** Departmental archive portals of France (100+ *départements*, also discoverable via the national aggregator *FranceArchives*).
- **Holdings:** Civil registration (*état civil*, 1792 onward), 10-year alphabetical indices (*tables décennales*), pre-1792 parish registers (*registres paroissiaux*), population censuses (*recensements*), military conscription rolls (*registres matricules*, generally 1867 onward), and notarial minutes (*minutes notariales*).
- **Access:** Free public web viewers maintained by each department; several departments expose standard IIIF manifests compatible with `radici fetch`.
- **Caveats:** Viewer software, persistent link formats, and reuse/download rules vary by department—verify each portal's terms before downloading. Remember that French civil registers use the **French Republican calendar** through 10 nivôse an XIV (31 December 1805); convert dates with `radici date`.

## Spain — PARES (Portal de Archivos Españoles)

- **URL:** `https://pares.mcu.es`
- **Holdings:** Spanish state historical archives—including *Archivo General de Indias* (Seville), *Archivo Histórico Nacional* (Madrid), *Archivo General de Simancas*, and *Archivo de la Corona de Aragón*. Strong for colonial migration licenses (*Catálogo de Pasajeros a Indias*), judicial files, military/nobility records, and state administration.
- **Access:** Free public web search and digitized document viewer.
- **Caveats:** Everyday parish baptisms, marriages, and burials are generally **not** in PARES—they reside in local *Archivos Diocesanos* or parish offices (some accessible manually via FamilySearch or regional diocesan portals). Spanish civil registration (*Registro Civil*) began nationwide in **1871**.

## Central & Eastern Europe — Matricula Online

- **URL:** `https://data.matricula-online.eu`
- **Holdings:** Digitized Catholic (and some Protestant) parish registers (*Kirchenbücher / Matriken*: baptisms, marriages, burials, indexes) covering major dioceses across **Germany**, **Austria**, **Poland**, **Luxembourg**, **Serbia (Banat/Vojvodina)**, **Bosnia and Herzegovina**, and neighboring Central European regions.
- **Access:** Free public browser access without login; browse by country -> diocese -> parish -> register volume.
- **Caveats:** Registers are **not name-indexed**—you must identify the exact historical parish first and browse chronologically or use the parish's own handwritten index volumes (*Namensregister / Index*). Script is frequently German *Kurrent* / *Sütterlin* or ecclesiastical Latin; historical place names may differ from modern German/Polish/Serbian names.

## United States — Ellis Island / The Statue of Liberty–Ellis Island Foundation

- **Institution:** The Statue of Liberty–Ellis Island Foundation (Port of New York passenger search; also cross-referenced via NARA and FamilySearch).
- **Holdings:** Passenger arrival records for the Port of New York from **1892 to 1924** (with broader New York coverage extending to 1957 via NARA series), indexing millions of European immigrants. Earlier New York arrivals: port records 1820–1855, **Castle Garden** 1855–1890, Barge Office 1890–1892.
- **Access:** Free registration required on the Foundation's portal to search names and inspect manifest scans; the same underlying NARA microfilms (T715 / M237) are also browsable via FamilySearch and NARA.
- **Caveats:**
  - **Always inspect both pages** of two-page manifests (from 1906–1907 onward, exact birthplace and destination contact are on page 2!).
  - Transcription errors on foreign surnames are pervasive—search by phonetic variants, given name + arrival year + origin, or ship/date browsing.
  - Check crossed-out rows (non-sailors) and detention/Special Inquiry sheets at the end of the manifest.
  - Indexes may record the **wrong sex** or garbled ages; married women frequently travel under their **maiden surname**.
  - Many Italians landed at **Boston, Philadelphia** or other ports, not New York—search all ports before concluding.

## United States — NARA (National Archives and Records Administration)

- **URL:** `https://www.archives.gov`
- **Holdings:** Federal historical records of the United States: decennial federal censuses (1790–1950, with the 72-year privacy rule; note 1890 mostly destroyed by fire), passenger arrival lists for all US ports (New York, Boston, Philadelphia, Baltimore, New Orleans, San Francisco, etc.), federal court naturalization records (Declarations of Intention & Petitions for Naturalization—prime decisive documents for exact European village and arrival ship), WWI/WWII Selective Service draft cards, passport applications (pre-1925), and military/pension files.
- **Access:** Online catalog and digitized holdings via the NARA website, plus partner repositories (FamilySearch, etc.) and archival reproduction requests.
- **Caveats:** Pre-1906 naturalization records were often filed in state, county, or municipal courts (not federal courts) and rarely give the exact village of birth; post-September 1906 federal naturalizations are far more detailed. Always cite NARA microfilm publication, roll, and frame/page numbers.
- **Useful bridges:** The census "year of immigration" is approximate—use it to bound the arrival search, not as a date. Post-1906 **petitions for naturalization** often give ship and date for the spouse and children too. **County marriage certificates** usually name both sets of parents. The **SS-5** (Social Security application) can be requested under FOIA and names parents and birthplace. **WWII draft registration cards (1940–42)** give exact birth date and town for men born roughly 1877–1924.

## Brazil — Arquivo Nacional & Brazilian Registers

- **Institutions:** *Arquivo Nacional* (Rio de Janeiro — *SIAN* / *Base de Dados de Entrada de Estrangeiros*), *Arquivo Público do Estado de São Paulo* / *Museu da Imigração* (*Hospedaria dos Imigrantes*), state archives, *Cartórios de Registro Civil*, and diocesan archives.
- **Holdings:**
  - **Arquivo Nacional:** Port of Rio de Janeiro passenger arrival books (*listas de passageiros*), naturalization processes (*processos de naturalização*), and imperial/republican administrative funds.
  - **São Paulo (*Hospedaria dos Imigrantes* / *Museu da Imigração*):** Detailed immigrant registration books (*Livros de Registro de Imigrantes*) for arrivals via the Port of Santos, often listing full family groups, ship, arrival date, nationality/province, and destination coffee estate (*fazenda*).
  - **Civil & Parish Registers:** Nationwide *Registro Civil* became compulsory on **1 January 1889** (Decree 9,886 of 1888, still under the Empire); earlier vital events are in Catholic parish books (*batismos, casamentos, óbitos*).
- **Access:** Arquivo Nacional SIAN (free registration), Museu da Imigração digital archive, FamilySearch manual browsing for civil/parish books, or direct *cartório* requests.
- **Caveats:** Italian and Spanish surnames undergo Lusification (`gn` -> `nh`, `zz` -> `ç`/`z`, final `-i` -> `-e`), and Portuguese/Brazilian double surnames follow **Mother's surname + Father's surname** (reverse of Spanish order!). Many 19th-century *cartório* civil registrations were filed years after birth (*registro tardio*).

## Argentina — CEMLA & Centro de Estudios Migratorios

- **Institution:** *Centro de Estudios Migratorios Latinoamericanos* (CEMLA, Buenos Aires) and related migration research centers.
- **Holdings:** Database index of ship passenger arrivals at the Port of Buenos Aires, primarily covering **1882–1960s** (extracted from *Dirección General de Inmigración* arrival books), complementing unindexed digitized port arrival volumes browsable manually via FamilySearch and the *Archivo General de la Nación*.
- **Access:** Online search portal (free query interface; paid/requested certificates or archive verification for full details).
- **Caveats:**
  - **Derivative index only:** Always cite with a `"citing"` layer and verify against the original passenger book image whenever available.
  - **Major coverage gaps:** Entire years, months, or damaged volumes are missing from the index and surviving ledgers—never treat absence from CEMLA as proof someone did not enter Buenos Aires.
  - **Sparse fields & spelling drift:** Older lists frequently omit exact village of origin, age, or family relationships, and heavily distort European surnames.

## Latin America — Archivo General de la Nación (Argentina, Uruguay, Peru) & Regional Registers

- **Institutions:**
  - **Archivo General de la Nación (Argentina, Buenos Aires):** Original 1869 and 1895 national census schedules, immigration/port administration funds, colonial and 19th-century notarial/judicial series.
  - **Archivo General de la Nación (Uruguay, Montevideo):** Historical population censuses (*padrones*), immigration and port records, judicial and notarial archives (*escribanías*).
  - **Archivo General de la Nación (Peru, Lima):** *Protocolos notariales* (16th–20th c.), colonial and republican administrative, judicial, and migration funds.
  - Complemented by local *Registro Civil* (Uruguay 1879, Buenos Aires city 1886, Argentine provinces late 1880s–1890s, Peru late 19th–early 20th c.) and Catholic diocesan/parish books.
- **Access:** National archive reading rooms, institutional catalogs/reproduction services, and manual browsing of microfilmed/digitized series via FamilySearch.
- **Caveats:** European surnames are routinely Hispanicized; census ages drift by 5–10 years; provincial and parish boundaries changed as frontier towns were founded. Late civil or church marriages legitimizing children are frequently the decisive document naming the exact European village and parents.

## Consular Archives (Italy & Diaspora Countries)

- **Institutions:** *Archivio Storico Diplomatico del Ministero degli Affari Esteri e della Cooperazione Internazionale* (Rome), Italian diplomatic/consular posts abroad (*Consolati d'Italia*), and foreign consulates' historical archives.
- **Holdings:** Consular civil status registers (*registri di stato civile consolare*—births, marriages, deaths registered by citizens abroad and transcribed back to the Italian home *comune*), consular registration rolls (*registri dei nazionali* / *matricole consolari*), passport issuances, military conscription medical visits abroad, repatriation dossiers, and estate/succession files (*successioni*).
- **Access:** Historical records transferred to the *Archivio Storico Diplomatico* (Rome) or held locally by consulates; consulted via formal research inquiries or on-site consultation (and indirectly via *Parte II* transcriptions in the ancestor's Italian home *comune* civil registers!).
- **Caveats:** Coverage varies sharply by post and period (some consular archives suffered war loss or weedings). Always check the Italian home *comune*'s *Parte II* civil registers first—acts registered at an Italian consulate in Buenos Aires, New York, or São Paulo were legally transmitted back to the home *comune* for transcription.

## Germany — Arolsen Archives

- **URL:** `https://collections.arolsen-archives.org`
- **Holdings:** Documents on victims of Nazi persecution, forced labourers, and prisoners of war, including Italian Military Internees (IMI): registration cards, camp lists, and post-war tracing files.
- **Access:** Free online search; the user must accept the terms of use—ask for the user's consent before accepting them on their behalf.
- **Caveats:** Cards are mostly in German; Italian names appear in German or phonetic forms (e.g. *Vinzenz* for Vincenzo); search variants and birth date rather than exact spelling.

## Italy — WWII Internees (IMI) and Returnee Sources

- **Teca digitale ACS** (Archivio Centrale dello Stato): 1945 lists of returnees (*reduci*) by province, **image-only** printed lists—no name search. Read with OCR or page by page (see [transcription.md](transcription.md) on printed lists) and record which pages were covered.
- **ANRP — LeBI and Albo IMI Caduti:** Online databases of Italian military internees and of internees who died in captivity; derivative—verify against original cards (e.g. Arolsen) where possible.
- **Archivio di Stato di Bolzano:** Lists of the repatriation assistance centre (*Centro assistenza rimpatriati*) through which many returnees passed in 1945.
- **Caveats:** The same person can appear more than once (different centres or lists); treat duplicates as one person only after matching birth date and place.

## Finding Aids — Surname Distribution and Volunteer Transcriptions

- **Surname-distribution sites** (e.g. *Cognomix*): map where a surname is concentrated today to **prioritise which *comuni*** to search first; never evidence of origin.
- **Volunteer transcription sites and blogs** (local act abstracts, index transcriptions): excellent **finding aids** for act numbers and years, but derivative—cite them with `"citing"` and verify each act on the original image before upgrading to `document`.

## Global — Geneanet and Online Family Trees

- **URL:** `https://www.geneanet.org` (plus FamilySearch Family Tree, WikiTree, and similar community platforms).
- **Holdings:** User-contributed family trees, volunteer index extractions, cemetery transcriptions, and regional archival abstracts (especially strong for France, Belgium, Italy, Spain, and European diaspora lines).
- **Access:** Manual browser consultation.
- **Caveats:** **Treat online family trees strictly as research clues, never as proof.** Unsourced trees routinely propagate merged homonyms, conflated generations, and copy-pasted errors. Extract the actionable clue (locality, approximate year, sibling or spouse name, cited archive) and verify it directly against the original register image.
