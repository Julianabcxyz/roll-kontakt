# Roll & Kontakt 0.7 alpha

**Ändras resultatet om en person tas bort?** Jämför RNA i två hudprover från samma person. Se hur skillnaden varierar i hela gruppen och exportera uträkningen. Appen körs lokalt utan konto, abonnemang eller nätanslutning.

[Hämta RollKontakt.exe för Windows](https://github.com/Julianabcxyz/roll-kontakt/releases/download/v0.7.0-alpha/RollKontakt.exe) · [Rapport och räkneexempel](RAPPORT_v07.md) · [Versionssida](https://github.com/Julianabcxyz/roll-kontakt/releases/tag/v0.7.0-alpha)

Windows-appen använder Windows Forms och .NET Framework 4.8. Data och diagram följer med i en enda fil. Programmet är osignerat och Windows kan därför visa en varning. Den som föredrar att granska koden kan bygga själv enligt instruktionerna nedan.

![Windows-appen med cellkarta, matris, provjämförelse och genlista](docs/windows.png)

## Prova på en minut

1. Dubbelklicka på **RollKontakt.exe**. Låt **Samma person** vara markerat i första studien.
2. Tryck **Ctrl+R**. För **EPCAM + CDH3** är andelen celler med båda RNA-signalerna högre i tumörprovet hos alla sju personer.
3. Stäng analysfönstret. Tryck **/**, sök efter **BGN** och dubbelklicka på **BGN + DMD**. Läs sista kolumnen. Om P2 utelämnas byter gruppens median tecken.
4. Tryck **F1** för svensk hjälp. **Ctrl+O** öppnar en lokal fil med parade antal. Prova med [EPCAM-CDH3.csv](docs/EPCAM-CDH3.csv) eller [BGN-DMD.csv](docs/BGN-DMD.csv). Hämta råfilen från GitHub. [Se format och begränsningar](RAPPORT_v07.md#egna-filer).

**Webbversion 0.6** finns kvar för andra system. Öppna **index.html** med mappen **app** bredvid. Känslighetsanalys och filimport finns i Windows-versionen.

## Läs diagrammen

På datorn har den ljusa arbetsytan en roterbar 3D-vy till vänster och två diagram till höger. Välj en punkt i **Prov A × B** för att markera motsvarande rad i genlistan. Finns en cellkarta växlar den till **Genpar** och markerar celler med båda RNA-signalerna. I övriga urval visar 3D-vyn en punkt per gen eller genpar baserat på provvärden.

**Startvyn jämför normal hud (A) med tumör (B) från samma person.** För EPCAM + CDH3 hos P1 är andelarna 1,33 % och 5,92 %. Skillnaden A − B är −4,59 procentenheter. Vid jämförelser av olika provtyper har CSV-exporten därför omvänt tecken mot version 0.5 för samma provpar. Kontrollera kolumnerna `Typ_A` och `Typ_B` när du jämför filer.

Appen visar bearbetade data från öppna forskningsstudier. Den är inte validerad för diagnos, prognos eller behandlingsval. Läs [arbetsrapporten för 0.7](RAPPORT_v07.md), [arbetsrapporten för 0.6](RAPPORT_v06.md), [datakällorna för 0.5](RAPPORT_v05.md) och [underlaget för 0.4](RAPPORT_v04.md).

## Välj underlag

| Vill du jämföra | Välj i appen |
|---|---|
| Normal hud och tumör hos samma person | Skivepitelcancer · Keratinocyter eller Alla celltyper. Behåll **Samma person** markerat. |
| Två tumörprov eller två normalprov | **Tumör / tumör** eller **Normal hud / normal hud**. Välj två olika prover. |
| Normal hud och basalcellscancer från olika donatorer | Basalcellscancer · Hårfollikel |
| Intilliggande vävnad och tumör hos samma person | Basalcellscancer eller Skivepitelcancer · Vävnad. Välj **Intilliggande / tumör**. |

Enstaka geners uttryck i hel vävnad och andelen celler med två RNA-signaler har olika enheter. Varje jämförelse stannar inom en studie, en mätmetod och ett urval.

## Projektstruktur

- [desktop](desktop/) innehåller Windows-programmet, analysen i [Alpha.cs](desktop/Alpha.cs) och byggskriptet.
- [app](app/) innehåller webbgränssnitt och byggskript. `data.js` innehåller provtabeller och `projection-data.js` innehåller tre färdigberäknade kartor.
- [motor](motor/) innehåller analys och datainläsning för v0.4–0.6.
- [resultat_v04](resultat_v04/) innehåller sparade resultat, även tilläggen för v0.5, för att befintliga sökvägar ska fungera.
- [tests](tests/) kontrollerar datakopplingar och användargränssnitt.
- Skripten v0.1–0.3 och den äldre [anteckningsboken](roll_kontakt_v03.ipynb) ligger kvar i roten för befintliga länkar och GitHub-kontroller. Verktygen i tools behövs inte för appen.

## Bygg Windows-appen

Packa upp källkoden och kör **Starta.cmd**. Den startar befintlig EXE eller bygger en om filen saknas. För en ny version efter kod- eller dataändringar, stäng programmet och kör följande i PowerShell från projektroten. Bygget använder den lokala C#-kompilatorn i .NET Framework. Använd powershell.exe i stället för pwsh om du använder Windows PowerShell 5.1.

~~~powershell
pwsh -NoProfile -File ./desktop/build.ps1
pwsh -NoProfile -File ./tests/desktop.ps1 -Ui
~~~

Gränssnittstestet kräver ett Windows-skrivbord. Utelämna flaggan `-Ui` för att bara testa beräkningar och data i Windows-versionen.

## Bygg från tabellerna

Kör från projektroten. Dessa två kommandon använder bara Python 3 och standardbiblioteket.

~~~sh
python app/build.py
python -m unittest discover -s tests -v
~~~

Webbversionens gränssnittstest körs med Node, Playwright och Edge genom `node tests/ui.cjs`. BROWSER_CHANNEL kan ange en annan installerad Chromium-kanal. GitHubs äldre arbetsflöde testar enbart äldre skript och anteckningsboken.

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
