# Roll & Kontakt

Öppen källkod för en biologisk fysikmotor: vi simulerar hur sjuka celler kan
föras tillbaka till ett friskt tillstånd – innan någon rör ett provrör.

Allt körs gratis i Google Colab eller Kaggle. Ingen data laddas ner manuellt.
Ingen betalprogramvara används.

| Version | Data | Vad den visar |
|---|---|---|
| v0.1 | Bukspottkörtel, frisk + typ 2-diabetes (E-MTAB-5061, EBI) | Att hela kedjan fungerar: data → AND-gates → UMAP → Optimal Transport |
| **v0.2** | **Hud, frisk vävnad + basalcellscancer (CZ CELLxGENE)** | **Samma kedja på riktig cancer, med rättvis jämförelse** |

## Version 0.2 – riktig cancer (kör den här)

**Fil:** `roll_kontakt_v02.py`

1. Öppna en ny notebook i [Google Colab](https://colab.research.google.com/).
2. Kopiera hela innehållet i `roll_kontakt_v02.py`.
3. Klistra in i en cell (eller dela upp vid varje `# CELL`-rad).
4. Klicka Kör. Tar ca 2 minuter på gratis-CPU, plus ca 1 minut första gången
   när biblioteken installeras.

### Datan

CZ CELLxGENE Discover, dataset `14363b6e-3428-45b0-8704-10fd5d6316df`
(”Epithelial bcc and normal_scRNAseq”, PNAS 2023, doi:10.1073/pnas.2313326120).
9841 celler från hud: 7101 friska och 2740 cancerceller (basalcellscancer).

Skriptet gör en **rättvis jämförelse** i tre steg:

1. **Samma celltyp:** hårfollikel-keratinocyter (den celltyp som finns i båda
   grupperna med flest cancerceller).
2. **Samma kroppsdel och samma kön:** bara friska celler från ansiktshud
   (kind, panna, tinning, öra, näsa) och från män, precis som tumörcellerna.
   Kvar: 332 friska celler och 2235 cancerceller. Då kan inte kön eller
   kroppsdel förklara skillnaden.
3. **Donatorkoll:** varje genpar måste fungera i *alla* cancordonatorer
   (minst 20 celler per donator, minst 10 % av cellerna med båda generna på)
   och i *ingen* frisk donator (högst 5 %).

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

- 2567 celler: 332 friska, 2235 cancerceller.
- 127 kandidatgener, 41 godkända genpar efter donatorkollen.
- 5 AND-gates:

  | Genpar | Cancerceller | Friska celler | Sämsta cancordonator | Värsta friskdonator |
  |---|---|---|---|---|
  | CHCHD7 + EPCAM | 38,6 % | 0,90 % | 10,0 % | 3,8 % |
  | PDGFA + LGALS8 | 29,2 % | 0,60 % | 12,0 % | 1,9 % |
  | GJB6 + MAGI1 | 26,8 % | 0,30 % | 10,0 % | 3,3 % |
  | TFAP2B + GALNT11 | 25,9 % | 0,00 % | 10,0 % | 0,0 % |
  | LRIG3 + BGN | 24,0 % | 0,90 % | 10,0 % | 4,0 % |

- Wasserstein-avstånd (hur långt det är mellan cancertillstånd och friskt
  tillstånd): 20,96.
- Tre bilder sparas: `roll_kontakt_v02_karta.png`,
  `roll_kontakt_v02_forflyttning.png`, `roll_kontakt_v02_and_gates.png`.

Bra att veta: EPCAM, PDGFA och TFAP2B är kända gener i hud och cancer, så det
är rimliga fynd att undersöka vidare.

### Ärligt förbehåll (läs detta)

- **Ingen donator har både cancerceller och friska celler.** Cancercellerna
  kommer från andra personer än de friska cellerna. Därför kan personen
  (arv, ålder, behandling) fortfarande spela in. Donatorkollen minskar risken
  men tar inte bort den.
- Fynden är **kandidater att undersöka**, inte färdiga läkemedelsmål.
- Generna mäts som RNA (cellens budskap), inte som protein på cellytan. Ett
  läkemedel kan bara nå proteiner som sitter på utsidan. Nästa steg är att
  kolla kandidaterna i Human Protein Atlas.
- Ingen gen är bokstavligt 0 % i friska celler. Därför kräver koden ”högst
  1 % av friska celler har båda generna på”.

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
3. Jämför med en slumpsimulering (kontroll) för att se hur mycket bättre
   Optimal Transport är än att flytta cellerna på måfå.
4. Testa en färdigtränad modell (Geneformer/scGPT) för att föreslå vilka
   gener som styr pilarna.

## Licens

MIT – öppen källkod. Se `LICENSE`.
