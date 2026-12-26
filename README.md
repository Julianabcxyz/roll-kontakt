# Roll & Kontakt

Öppen källkod för en biologisk fysikmotor: vi simulerar hur sjuka celler kan
föras tillbaka till ett friskt tillstånd – innan någon rör ett provrör.

Allt körs gratis i Google Colab eller Kaggle. Ingen data laddas ner manuellt.
Ingen betalprogramvara används.

## Versioner

| Version | Data | Vad den visar |
|---|---|---|
| v0.1 | Bukspottkörtel, frisk + typ 2-diabetes (E-MTAB-5061, EBI) | Att hela kedjan fungerar: data → AND-gates → UMAP → Optimal Transport |
| **v0.2** | **Hud, frisk vävnad + basalcellscancer (CZ CELLxGENE)** | **Samma kedja på riktig cancer, och bara celler av samma celltyp** |

## Version 0.2 – riktig cancer (kör den här)

**Fil:** `roll_kontakt_v02.py`

1. Öppna en ny notebook i [Google Colab](https://colab.research.google.com/).
2. Kopiera hela innehållet i `roll_kontakt_v02.py`.
3. Klistra in i en cell (eller dela upp vid varje `# CELL`-rad).
4. Klicka Kör. Tar ca 1,5–2 minuter på gratis-CPU.

### Datan

CZ CELLxGENE Discover, dataset `14363b6e-3428-45b0-8704-10fd5d6316df`
(”Epithelial bcc and normal_scRNAseq”, PNAS 2023, doi:10.1073/pnas.2313326120).
9841 celler från hud: 7101 friska och 2740 cancerceller (basalcellscancer).

Skriptet väljer automatiskt den celltyp som finns i båda grupperna med flest
cancerceller: **hårfollikel-keratinocyter** (4793 friska, 2235 cancerceller).
Då jämförs samma sorts celler med varandra, inte äpplen med päron.

### Vad skriptet gör

1. Laddar ner h5ad-filen från CELLxGENE (~93 MB) och tar räkningarna ur `.raw`.
2. Städar, normaliserar och log-transformerar.
3. Letar **AND-gates** (”polis-logik”): två gener som är på i cancerceller men
   nästan aldrig i friska celler. Ett läkemedel ska bara träffa celler som har
   både ”rånarluva och pistol”.
4. Gör en 2D-karta (UMAP) med friska celler i blått och cancerceller i rött.
5. Räknar med **Optimal Transport** (POT) ut den billigaste vägen som knuffar
   cancerceller tillbaka mot friskt tillstånd, och ritar vägen som pilar.

### Resultat från en testkörning

- 7028 celler: 4793 friska, 2235 cancerceller.
- 5 AND-gates (andel celler med BÅDA generna på):

  | Genpar | Cancerceller | Friska celler |
  |---|---|---|
  | SPON2 + EDIL3 | 55,3 % | 0,38 % |
  | IGKC + PTCH1 | 43,6 % | 0,15 % |
  | CD24 + LMO3 | 33,4 % | 0,04 % |
  | VCAN + PTCH2 | 30,6 % | 0,52 % |
  | TAGLN + MYLK | 30,5 % | 0,96 % |

- Wasserstein-avstånd (hur långt det är mellan cancertillstånd och friskt
  tillstånd): 18,56.
- Tre bilder sparas: `roll_kontakt_v02_karta.png`,
  `roll_kontakt_v02_forflyttning.png`, `roll_kontakt_v02_and_gates.png`.

Bra att veta: PTCH1 och PTCH2 är kända gener i Hedgehog-signalvägen, som är
kopplad till basalcellscancer. Att de dyker upp är ett gott tecken.

Ingen gen är bokstavligt 0 % i friska celler. Därför kräver koden ”högst 1 %
av friska celler har båda generna på” och rangordnar efter störst skillnad.

## Version 0.1 – beviset

**Fil:** `roll_kontakt_v01.py`. Samma upplägg, men med bukspottkörteldata
(E-MTAB-5061, EBI) från friska personer och personer med typ 2-diabetes.
2911 celler, 5 AND-gates, Wasserstein-avstånd 15,66.

## Verktygen vi använder (och varför)

| Verktyg | Vad det gör hos oss |
|---|---|
| Scanpy / scverse | Läser celler, städar, normaliserar, bygger UMAP |
| POT (Python Optimal Transport) | Räknar ut pilarna: billigaste vägen från sjuk till frisk |
| CZ CELLxGENE Discover | Öppen data: friska celler och cancerceller i samma fil |
| Google Colab / Kaggle | Gratis datorer (CPU nu, GPU när modellerna blir tyngre) |

Nästa lager (inte inbyggt än): färdigtränade modeller som Geneformer/scGPT
(Hugging Face), proteiner på cellytan (Human Protein Atlas) och fler
cancertyper (GDC/TCGA).

## Så hålls GitHub uppdaterat

- **Stora ändringar** (ny version, ny funktion, nytt dataset): sparas direkt
  här i repot med ett tydligt meddelande och skickas till GitHub.
- **Små ändringar**: `tools/autopush.py` körs varje timme av Schemaläggaren i
  Windows. Den sparar och skickar bara om något faktiskt har ändrats – annars
  gör den inget. Loggen hamnar i `.autopush.log`. Om en timme misslyckas
  (t.ex. offline) ligger ändringen kvar och skickas nästa timme.
- Dessutom körs en automatisk kontroll på GitHub varje timme
  (`.github/workflows/hourly-check.yml`) som kollar att skripten är giltig
  Python och att inga `TODO` finns kvar.

### Sätta upp tim-pushen på en ny dator

Kör i projektmappen (kräver att GitHub CLI är inloggat, `gh auth login`):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\setup_hourly.ps1
```

Uppgiften heter `RollKontakt autopush`. Så tar du bort den igen:

```powershell
schtasks.exe /Delete /TN "RollKontakt autopush" /F
```

Tim-pushen körs bara när datorn är på och du är inloggad. Timmar då datorn är
av stängs inte igen – nästa gång den kör skickas allt som ligger kvar. Om samma
fil har ändrats på både datorn och GitHub samtidigt kan den inte lösa det
själv: då står `FEL` i `.autopush.log` och en människa får lösa konflikten.

## Nästa steg (v0.3)

1. Fler cancertyper (t.ex. bröstcancer och tjocktarmscancer) med samma kod.
2. Kolla AND-gates mot Human Protein Atlas: sitter proteinerna på cellytan?
   Bara ytprotein kan nås av ett läkemedel.
3. Förfina OT: mät hur långt varje celltyp flyttas och jämför med en
   slumpsimulering (kontroll).
4. Testa en färdigtränad modell (Geneformer/scGPT) för att föreslå vilka
   gener som styr pilarna.

## Licens

MIT – öppen källkod. Se `LICENSE`.
