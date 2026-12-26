# Roll & Kontakt 0.5

Lokal forskningsapp för att jämföra RNA i hudprover. Välj två prov, sök efter en gen och undersök skillnaderna mellan personer. Inga konton, abonnemang eller fjärrtjänster behövs för att använda appen.

**Windows** — packa upp hela repot och dubbelklicka på **Starta.cmd**. På andra system öppnar du **index.html** med mappen **app** bredvid. F1 eller ? visar manualen. Tryck / för att söka. CSV-exporten följer ditt urval.

Appen visar sparade, aggregerade forskningsdata. Den är inte validerad för diagnos, prognos eller behandlingsval. Läs [rapporten](RAPPORT_v05.md) och [underlaget för v0.4](RAPPORT_v04.md).

## Välj underlag

| Vill du jämföra | Välj i appen |
|---|---|
| Tumör och normal hud hos samma person | Skivepitelcancer · Keratinocyter eller Alla celltyper. Behåll Samma person markerat. |
| Två tumörprov eller två normalprov | Cancer / cancer eller Frisk / frisk. Välj två olika prover. |
| Basalcellscancer och normal hud från olika donatorer | Basalcellscancer · Hårfollikel |
| Tumör och intilliggande vävnad hos samma person | Basalcellscancer eller Skivepitelcancer · Vävnad |

Enstaka geners uttryck i hel vävnad och andelen celler med två RNA-signaler har olika enheter. Varje jämförelse stannar inom en studie, en mätmetod och ett urval.

## Projektstruktur

- [app](app/) innehåller gränssnitt och byggskript. data.js är en genererad kopia av utvalda tabeller.
- [motor](motor/) innehåller analys och datainläsning för v0.4–0.5.
- [resultat_v04](resultat_v04/) innehåller sparade resultat, även tilläggen för v0.5, för att befintliga sökvägar ska fungera.
- [tests](tests/) kontrollerar datakopplingar och användargränssnitt.
- Skripten v0.1–0.3 och den äldre [anteckningsboken](roll_kontakt_v03.ipynb) ligger kvar i roten för befintliga länkar och GitHub-kontroller. Verktygen i tools behövs inte för appen.

## Bygg från tabellerna

Kör från projektroten. Dessa två kommandon använder bara Python 3 och standardbiblioteket.

~~~sh
python app/build.py
python -m unittest discover -s tests -v
~~~

Gränssnittstestet körs med Node, Playwright och Edge genom `node tests/ui.cjs`. BROWSER_CHANNEL kan ange en annan installerad Chromium-kanal. GitHubs äldre arbetsflöde testar enbart äldre skript och anteckningsboken.

## Återskapa analyserna

Detta är frivilligt och laddar ned stora öppna forskningsfiler. Kör från roten med numpy, scipy och h5py. Atlasläsningen använder också fsspec och aiohttp. Kör i en separat kopia om du vill behålla de sparade resultaten oförändrade. Uppdaterade källdata kan kräva ny granskning.

~~~sh
python motor/roll_kontakt_v04.py
python motor/kontroller_v04.py
python motor/extern_v04.py
python motor/extern_smartseq_v04.py
python motor/normalhud_v04.py --atlas
python motor/matchade_v05.py
python motor/vavnad_v05.py
python motor/panel_v05.py
python app/build.py
~~~

MIT gäller koden. Källdatans egna användningsvillkor gäller. Lägg aldrig privata journaler eller identifierbara patientuppgifter i repot.
