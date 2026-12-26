# Roll & Kontakt

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Julianabcxyz/roll-kontakt/blob/main/roll_kontakt_v03.ipynb)

Öppen källkod för en biologisk fysikmotor: vi simulerar hur sjuka celler kan
föras tillbaka till ett friskt tillstånd – innan någon rör ett provrör.

Allt körs gratis i Google Colab eller Kaggle. Ingen data laddas ner manuellt.
Ingen betalprogramvara används.

## Kör med ett klick (v0.3 – den senaste)

1. Klicka på knappen **Open In Colab** ovan.
2. Tryck **Run all**. Klart efter ca 3 minuter (varav ca 1 minut är installation
   av bibliotek första gången). 0 kr. Bilderna visas i den sista cellen.

I utskriften längst ner står **SÅ HÄR LÄSER DU RESULTATET** – en kort
läshjälp på enkel svenska.

| Version | Vad den visar |
|---|---|
| v0.1 | Att kedjan fungerar: data → AND-gates → karta → pilar (bukspottkörtel, frisk + typ 2-diabetes) |
| v0.2 | Samma kedja på riktig cancer (hud, basalcellscancer) med rättvis jämförelse |
| **v0.3** | **Samma som v0.2 + kontrolltest: är genparen och avståndet bättre än slumpen?** |

## Version 0.3 – bevisat, inte slump

**Filer:** `roll_kontakt_v03.py` (hela skriptet, CELL 1–11) och
`roll_kontakt_v03.ipynb` (anteckningsboken för ett klick).

### Kontrolltestet (nytt i v0.3)

**A. Slumptest för genparen.** Vi blandar etiketter (frisk/cancer) på cellerna
200 gånger. Då finns ingen riktig cancer, bara brus. Räknar hur många genpar
som klarar samma krav då.

**B. Avståndstest för Optimal Transport.** Vi jämför lika många celler i båda
fallen: cancer mot hälften av de friska, och den andra friska halvan mot den
första. Då syns hur stort "bruset" är.

### Resultat från en testkörning

- 2567 celler: 332 friska (ansiktshud, män), 2235 cancerceller.
- **Kontrolltest A (genparen):** 1987 godkända genpar i riktig data före
  donatorkollen (41 av dem klarar även donatorkollen, se CELL 5). Slumpen gav
  0 par i alla 200 försök. **p = 0,0050.** → Genparen är inte cellbrus.
  Testet blandar celler, inte personer. Att signalen inte beror på vilka
  personer som ingår är donatorkollens jobb.
- **Kontrolltest B (avståndet):** cancer–frisk 21,45 ± 0,64. Friska halvor mot
  friska halvor 15,24 ± 0,44 (brusgolvet). Kvot 1,41, **p < 0,001**.
  → Avståndet är större än brusgolvet, men **bara en måttlig skillnad**
  (1,41 gånger). Brusgolvet är högt för att friska halvor kan vara olika
  personer. Transporten är en lovande riktning, men inte bevisad än.
- **Topp 5 AND-gates** (samma som v0.2):

  | Genpar | Cancerceller | Friska celler | Sämsta cancordonator | Värsta friskdonator |
  |---|---|---|---|---|
  | CHCHD7 + EPCAM | 38,6 % | 0,90 % | 10,0 % | 3,8 % |
  | PDGFA + LGALS8 | 29,2 % | 0,60 % | 12,0 % | 1,9 % |
  | GJB6 + MAGI1 | 26,8 % | 0,30 % | 10,0 % | 3,3 % |
  | TFAP2B + GALNT11 | 25,9 % | 0,00 % | 10,0 % | 0,0 % |
  | LRIG3 + BGN | 24,0 % | 0,90 % | 10,0 % | 4,0 % |

- Tre bilder sparas: `roll_kontakt_v03_karta.png`,
  `roll_kontakt_v03_forflyttning.png`, `roll_kontakt_v03_and_gates.png`.

Bra att veta: EPCAM, PDGFA och TFAP2B är kända gener i hud och cancer.
PTCH1/PTCH2 är kända i Hedgehog-vägen som är kopplad till basalcellscancer.

### Ärligt förbehåll (läs detta)

- **Ingen donator har både cancerceller och friska celler.** Cancercellerna
  kommer från andra personer än de friska cellerna.
- Fynden är **kandidater att undersöka**, inte färdiga läkemedelsmål.
- Generna mäts som RNA (cellens budskap), inte som protein på cellytan.
- Ingen gen är bokstavligt 0 % i friska celler; koden kräver "högst 1 %".

### Datan

CZ CELLxGENE Discover, dataset `14363b6e-3428-45b0-8704-10fd5d6316df`
("Epithelial bcc and normal_scRNAseq", PNAS 2023, doi:10.1073/pnas.2313326120).
9841 celler från hud. Skriptet behåller samma celltyp (hårfollikel-keratinocyter),
samma kroppsdel och samma kön som tumören, och kräver att varje genpar håller i
alla cancordonatorer (≥10 %) och i ingen frisk donator (>5 %).

## Äldre versioner

- **v0.2** (`roll_kontakt_v02.py`): samma kedja på hudcancer, före kontrolltestet.
- **v0.1** (`roll_kontakt_v01.py`): bukspottkörtel, frisk + typ 2-diabetes
  (E-MTAB-5061, EBI). 2911 celler, W2 = 15,66.

## Verktygen vi använder

| Verktyg | Vad det gör hos oss |
|---|---|
| Scanpy / scverse | Läser celler, städar, normaliserar, bygger UMAP |
| POT (Python Optimal Transport) | Räknar ut pilarna: billigaste vägen från sjuk till frisk |
| CZ CELLxGENE Discover | Öppen data: friska celler och cancerceller i samma fil |
| Google Colab / Kaggle | Gratis datorer (CPU nu, GPU när modellerna blir tyngre) |

## Så hålls GitHub uppdaterat

- **Stora ändringar**: sparas och skickas direkt till GitHub.
- **Små ändringar**: `tools/autopush.py` körs varje timme av Schemaläggaren i
  Windows (bara om något ändrats; logg i `.autopush.log`). Sätts upp med
  `tools/setup_hourly.ps1`, tas bort med `schtasks.exe /Delete /TN "RollKontakt autopush" /F`.
  Körs bara när datorn är på och du är inloggad; missade timmar tas igen nästa gång.
- **Automatisk kontroll** varje timme på GitHub (`.github/workflows/hourly-check.yml`).

## Nästa steg

1. **Steg 2: upprepa på en till cancerform** (t.ex. bröstcancer) med samma kod.
2. Göra avståndstestet starkare: räkna brusgolvet mellan friska celler från
   samma donator, och göra ett slumptest på donatornivå (blanda hela
   personer i stället för celler).
3. Kolla AND-gates mot Human Protein Atlas (sitter proteinet på cellytan?).
4. Dela upp koden i en gemensam kärna (`rk_core.py`) när fler dataset tillkommer.

## Licens

MIT – öppen källkod. Se `LICENSE`.
