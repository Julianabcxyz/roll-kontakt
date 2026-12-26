# Roll & Kontakt 0.6

Lokal forskningsapp för att jämföra RNA i hudprover. Välj två prov, sök efter en gen och undersök skillnaderna mellan personer. Inga konton, abonnemang eller fjärrtjänster behövs för att använda appen.

**Windows** — packa upp hela repot och dubbelklicka på **Starta.cmd**. På andra system öppnar du **index.html** med mappen **app** bredvid. F1 eller ? visar manualen. Tryck / för att söka. CSV-exporten följer ditt urval.

På datorn har den ljusa arbetsytan en roterbar 3D-vy till vänster och två diagram till höger. Välj en punkt i **Prov A × B** för att markera motsvarande rad i genlistan. Finns en cellkarta växlar den till **Genpar** och markerar celler med båda RNA-signalerna. I övriga urval visar 3D-vyn en punkt per gen eller genpar baserat på provvärden.

**Startvyn jämför normal hud (A) med tumör (B) från samma person.** För EPCAM + CDH3 hos P1 är andelarna 1,33 % och 5,92 %. Skillnaden A − B är −4,59 procentenheter. Vid jämförelser av olika provtyper har CSV-exporten därför omvänt tecken mot version 0.5 för samma provpar. Kontrollera kolumnerna `Typ_A` och `Typ_B` när du jämför filer.

Appen visar bearbetade data från öppna forskningsstudier. Den är inte validerad för diagnos, prognos eller behandlingsval. Läs [arbetsrapporten för 0.6](RAPPORT_v06.md), [datakällorna för 0.5](RAPPORT_v05.md) och [underlaget för 0.4](RAPPORT_v04.md).

## Välj underlag

| Vill du jämföra | Välj i appen |
|---|---|
| Normal hud och tumör hos samma person | Skivepitelcancer · Keratinocyter eller Alla celltyper. Behåll **Samma person** markerat. |
| Två tumörprov eller två normalprov | **Tumör / tumör** eller **Normal hud / normal hud**. Välj två olika prover. |
| Normal hud och basalcellscancer från olika donatorer | Basalcellscancer · Hårfollikel |
| Intilliggande vävnad och tumör hos samma person | Basalcellscancer eller Skivepitelcancer · Vävnad. Välj **Intilliggande / tumör**. |

Enstaka geners uttryck i hel vävnad och andelen celler med två RNA-signaler har olika enheter. Varje jämförelse stannar inom en studie, en mätmetod och ett urval.

## Projektstruktur

- [app](app/) innehåller gränssnitt och byggskript. `data.js` innehåller provtabeller och `projection-data.js` innehåller tre färdigberäknade kartor.
- [motor](motor/) innehåller analys och datainläsning för v0.4–0.6.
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

För att bygga om kartorna krävs också scikit-learn och lokala råfiler från v0.4 och matchade_v05. Kör `python motor/projection_v06.py` från projektroten och kör sedan testerna igen. De medföljande kartorna fungerar direkt utan Python.

MIT gäller koden. Källdatans egna användningsvillkor gäller. Lägg aldrig privata journaler eller identifierbara patientuppgifter i repot.
