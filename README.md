# Roll & Kontakt

Öppen källkod för en biologisk fysikmotor: vi simulerar hur sjuka celler kan
föras tillbaka till ett friskt tillstånd – innan någon rör ett provrör.

**Version 0.1 (Proof of Concept)** är beviset att kedjan fungerar hela vägen:

1. Laddar ner öppet single-cell-data (friska + sjuka celler) direkt via kod.
2. Städar och normaliserar datan.
3. Letar **AND-gates** (”polis-logik”): två gener som är på i sjuka celler men
   nästan aldrig i friska. Ett läkemedel ska bara träffa celler som har både
   ”rånarluva och pistol”.
4. Gör en 2D-karta (UMAP) med friska celler i blått och sjuka i rött.
5. Räknar med **Optimal Transport** (POT) ut den billigaste matematiska vägen
   som knuffar sjuka celler tillbaka mot friskt tillstånd, och ritar vägen som
   pilar.

## Kör det själv (0 kr, inget att installera)

1. Öppna en ny notebook i [Google Colab](https://colab.research.google.com/).
2. Öppna `roll_kontakt_v01.py` här i repot och kopiera hela innehållet.
3. Klistra in i en cell (eller dela upp vid varje `# CELL`-rad i egna celler).
4. Klicka Kör. Allt laddas ner automatiskt. Tar under 2 minuter på gratis-CPU.

Resultatet blir tre bilder (`roll_kontakt_v01_karta.png`,
`roll_kontakt_v01_forflyttning.png`, `roll_kontakt_v01_and_gates.png`) och en
sammanfattning i utskriften.

## Datan

E-MTAB-5061 (Segerstolpe et al., *Cell Metabolism* 2016) från EBI Single Cell
Expression Atlas. Enkla celler från bukspottkörteln (öarna) från friska
personer och personer med typ 2-diabetes. Öppen forskningsdata.

> Diabetes är ”beviset” i v0.1 eftersom datasetet är öppet, litet och har både
> friska och sjuka celler i samma studie. Motorn är densamma för cancer; då
> byter vi bara dataset.

## Vad en testkörning gav

- 2911 celler: 1594 friska, 1317 sjuka.
- Nedladdning ca 35 s, inläsning ca 5 s, resten några sekunder.
- 5 AND-gates, t.ex. `RPS26P4 + MICOS10P3` (11,0 % av sjuka cellerna,
  0,00 % av friska) och `TNC + CYP4F11` (7,9 % / 0,88 %).
- Wasserstein-avstånd (hur långt det är mellan sjukt och friskt tillstånd):
  15,66.

Ingen gen var bokstavligt 0 % i friska celler, därför kräver koden ”högst 1 %
av friska celler har båda generna på” och rangordnar efter störst skillnad.

## Så hålls GitHub uppdaterat

- **Stora ändringar** (ny version, ny funktion, nytt dataset): sparas direkt
  här i repot med ett tydligt meddelande och skickas till GitHub.
- **Små ändringar**: `tools/autopush.py` körs varje timme av Schemaläggaren i
  Windows. Den sparar och skickar bara om något faktiskt har ändrats – annars
  gör den inget. Loggen hamnar i `.autopush.log`. Om en timme misslyckas
  (t.ex. offline) ligger ändringen kvar och skickas nästa timme.
- Dessutom körs en automatisk kontroll på GitHub varje timme
  (`.github/workflows/hourly-check.yml`) som kollar att skriptet fortfarande
  är giltig Python och att inga `TODO` finns kvar.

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

## Nästa steg (v0.2)

1. Byt till ett riktigt cancerdataset med frisk vävnad och tumör från samma
   patient (t.ex. från CELLxGENE).
2. Jämför bara celler av samma typ, så AND-gates inte bara speglar att olika
   celltyper blandas.
3. Ge varje AND-gate en poäng och visa topp 5 i en tabell.
4. Optimal Transport per celltyp + genomsnittlig pillängd.
5. En kommandorad: `python run.py --data cancer`.

## Licens

MIT – öppen källkod. Se `LICENSE`.
