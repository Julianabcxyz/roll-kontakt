# Roll & Kontakt 0.7 alpha för Windows

**Hur mycket kan en enda person ändra slutsatsen?** Det är frågan som den första Windows-versionen hjälper en forskare att undersöka. Den kan vara värd att ställa innan forskargruppen går vidare med ett resultat från en liten studie.

## Prova med riktiga forskningsdata

Öppna **RollKontakt.exe**, behåll första studien och tryck **Ctrl+R**. A är normal hud enligt studien och B är ett tumörprov från samma person. I det här exemplet räknar vi hur stor andel av cellerna som har mätbart RNA från båda generna i ett genpar.

![Kontroll av sju provpar med andelar, skillnader och medianen när varje person utelämnas](docs/provpar.png)

För **P1** finns båda signalerna för **EPCAM + CDH3** i 10 av 751 celler i A och 63 av 1 064 i B. Det blir 1,33 % respektive 5,92 %. Skillnaden A − B blir −4,59 procentenheter. Minustecknet betyder att andelen är högre i tumörprovet.

Motorn upprepar jämförelsen för alla sju personer. Den sorterar de sju skillnaderna och tar värdet i mitten, medianen. Varje person väger lika. Sedan räknar motorn om medianen sju gånger. Varje gång utelämnas en ny person och de sex andra är med. För ett jämnt antal värden används genomsnittet av de två i mitten.

| Genpar och testfil | Median för alla sju | Lägsta och högsta median när en utelämnas | Vad ser vi? |
|---|---:|---:|---|
| [EPCAM + CDH3](docs/EPCAM-CDH3.csv) | −5,51 | −6,02 till −5,29 | B ligger högre hos alla sju. Gruppens riktning håller i varje omräkning. |
| [BGN + DMD](docs/BGN-DMD.csv) | +0,32 | −0,12 till +0,65 | Om exempelvis P2 utelämnas blir medianen −0,12. Då går resultatet åt andra hållet. |

Siffrorna är procentenheter avrundade till två decimaler efter beräkningen. Stäng kontrollfönstret, tryck **/**, skriv **BGN** och dubbelklicka på **BGN + DMD**. Läs kolumnen längst till höger. En ändrad riktning är en anledning att undersöka variationen. Behåll alla personer i huvudresultatet.

Beräkningarna ovan är våra egna från [de sparade antalen](resultat_v04/GSE144236.csv) för keratinocyter, en typ av hudcell, i [GSE144236](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE144236). Sju av tio personer har detta cellurval på båda sidor. De 18 359 cellerna kommer från de sju personerna. Kartan visar ett urval på 4 148 celler. Alla 18 359 ingår i tabellunderlaget.

## Varför skulle en forskare välja oss?

[10x Genomics Loupe Browser](https://www.10xgenomics.com/products/chromium-analysis) låter forskare utforska celler och genuttryck utan programmering. [Cellucid](https://docs.cellucid.com/en/stable/user_guide/web_app/h_analysis/06_analysis_mode_differential_expression_de.html) har också stöd för att para prover från samma givare och göra statistiska analyser. En van analytiker kan själv räkna ut medianerna i R eller ett kalkylblad.

Vår första målgrupp är den som får en liten tabell av en kollega och ska förklara resultatet på ett forskningsmöte. Vår hypotes är att en lokal fil, en rad per person och en synlig omräkning per rad gör kontrollen snabbare och lättare att granska. Det är ännu okänt om tidsvinsten räcker för att byta arbetssätt.

[Squair med flera, Nature Communications 2021](https://doi.org/10.1038/s41467-021-25960-2) visar hur det kan uppstå falska fynd om analysen förbiser variation mellan biologiska prover. Artikeln motiverar att vi särskiljer personer och celler. Den utvärderar inte Roll & Kontakt eller vår valda medianberäkning.

## Vad som ingår

- Ett Windows-program byggt i C# med Windows Forms och .NET Framework 4.8. Det fungerar lokalt utan Edge, WebView, webbserver, konto eller provperiod. Det är osignerat. Windows kan visa en varning. [Bygginstruktionerna](README.md#bygg-windows-appen) finns i repot.
- Elva urval från nio befintliga datakällor. Välj normalprov mot tumörprov, två tumörprov eller två normalprov där underlaget tillåter det. Intilliggande vävnad har en egen beteckning eftersom den kan vara påverkad. Vissa urval överlappar. Summera aldrig deras cellantal som om de vore oberoende.
- Tre roterbara cellkartor. I övriga urval visar 3D-vyn värden för gener eller genpar. Välj en punkt, en matrisruta eller en rad för att följa samma mått. **F1** visar manualen.
- Fyra urval med parade prover. I GSE144236 finns 7 par för keratinocyter och 10 par för alla celltyper. I GSE125285 finns 25 respektive 10 par med tumör och intilliggande vävnad. Där jämförs en gen i hel vävnad åt gången i log₂(CPM + 1). Vi håller mätmetoderna åtskilda.
- **Ctrl+S** sparar sökresultatet för de valda proven. **Exportera CSV** i kontrollfönstret sparar i stället varje persons värden och skillnad, medianen och varje omräkning. Källan och måttet följer med för inbyggda studier.

## Egna filer

Välj **Arkiv → Spara CSV-mall** för tre påhittade exempelrader. Byt ut alla rader mot sammanräknade antal för ett och samma mått. Spara i UTF-8 och öppna med **Ctrl+O**. Exempelfilerna i tabellen ovan är också klara att öppna.

~~~text
ID;Antal_A;Celler_A;Antal_B;Celler_B
P1;4;100;9;100
P2;5;100;8;100
P3;3;100;7;100
~~~

- Använd exakt den rubrikraden och 3–2 000 rader med unika koder som P1 och P2. Filstorleken får vara högst 1 MiB. Använd aldrig namn, personnummer eller identifierbara patientuppgifter.
- **Antal** är antalet celler som uppfyller villkoret. **Celler** är det totala antalet undersökta celler i samma prov. Programmet kontrollerar bland annat att antalen är heltal och att varje prov har minst en cell. Kontrollera själv att person, provtyp, metod och definition av en träff stämmer.
- Importen öppnar ett separat kontrollfönster. Den läser ett mått per fil och kan inte skapa en cellkarta från sammanräknade antal. Egen import får beteckningen **Eget mått** i exporten. Spara därför originalfilen och dokumentera mått, studie och betydelsen av A och B separat. Spara exporten under ett nytt namn.

## Hur vi testar om verktyget behövs

1. Låt fem forskare som jämför parade prover beskriva hur de senast gjorde en sådan kontroll. Om ingen gör den i praktiken behöver vi förstå varför innan vi bygger vidare.
2. Ge dem två jämförbara uppgifter med offentliga data. Variera vilken uppgift och vilket verktyg de börjar med. Jämför tid och feltolkningar i deras vanliga arbetssätt och i Windows-appen. Räkna också tiden det tar att förbereda filen.
3. Föreslaget första mål är att minst fyra av fem utan hjälp kan identifiera ett teckenbyte, ange vem som påverkar resultatet och exportera rätt tabell på fem minuter. Undersök om minst två självmant använder appen igen inom två veckor. Detta är mål för ett användartest. Ingen sådan utvärdering är gjord ännu.
4. Om importen tar mest tid, prioritera stöd för befintliga tabeller och flera namngivna mått. Om resultaten misstolkas, förbättra förklaringen och testa igen. Låt en oberoende statistiker kontrollräkna metoden och pröva på en separat studie innan vi drar mer långtgående slutsatser.

## Tekniska kontroller och gränser

[Windows-testerna](tests/desktop.ps1) kontrollerar bland annat 25 kombinationer av urval och jämförelseläge, kartor, import, export, negativa testfall och omräkningar. Gränssnittstestet provar flera fönsterstorlekar. [Ett separat Python-test](tests/test_examples.py) läser källtabellen, jämför varje antal i de två exempelfilerna och räknar om värdena med bråktal. [Källkoden till motorn](desktop/Alpha.cs) är öppen.

**Endast för forskning.** Att en riktning håller när en person tas bort säger inget säkert om nya personer. Intervallet är inget konfidensintervall. Analysen beräknar inga p-värden, korrigerar inte för skillnader i mätkvalitet och fastställer ingen orsak. RNA-signaler kan inte ensamma visa att proteiner sitter på en cellyta. Programmet simulerar inga behandlingar och är inte validerat för diagnos, prognos eller behandlingsval.
