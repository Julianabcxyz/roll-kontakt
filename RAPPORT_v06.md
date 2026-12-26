# Roll & Kontakt 0.6 · Arbetsrapport

## Så använder du den nya vyn

Öppna **Starta.cmd**. På en bred skärm tar 3D-vyn ungefär 60 % av diagramytan. Uttrycksmatrisen och punktdiagrammet delar på resterande 40 % till höger. Genlistan ligger under diagrammen. **Störst skillnad** sorterar efter skillnadens storlek oavsett tecken.

Menyraden följer äldre laboratorieprogram för Windows. **Arkiv** innehåller datakällor och export. Under **Analys** finns sökning och uppgifter om urvalet. Under **Visa** kan du förstora kartan eller matrisen. Tryck **Esc** för att se alla diagram igen. **Hjälp** öppnar manualen. Du kan använda programmet utan internet. För att öppna en extern källänk behöver du internet.

Startvyn visar normal hud (A) och tumör (B) från P1 i GSE144236. Välj en annan person i listan för prov A eller klicka på en rad i **Matchade prover**. När **Samma person** är markerat följer prov B med. I urval med enbart normal hud startar appen med två olika normalprov.

I GSE125285 och GSE141526 är A vävnad intill tumören. Den kan vara påverkad av tumören. GSE125285 har matchade vävnadsprov, medan GSE141526 visas utan parning. Normal hud följer studiens klassning av provet.

- Dra i **Cellkarta** för att rotera. Klicka på en färg för att framhäva en grupp. Klicka igen för att se alla.
- Välj **Prov** för att färga cellerna från A och B. Övriga celler ligger kvar i grått som jämförelse. **Genpar** markerar celler med båda RNA-signalerna över noll i hela kartan.
- I **Prov A × B** ligger A på den vågräta axeln och B på den lodräta. Ovanför diagonalen är B högre och A − B negativt. Under diagonalen är A högre. På linjen är värdena lika. Klicka på en punkt för att välja raden i genlistan. En tillgänglig cellkarta växlar då till **Genpar**.
- Punktdiagrammet använder kvadratrotsskala på båda axlarna för procentandelar så att små värden går lättare att urskilja. Avläsningen är i procent. För hel vävnad är skalan linjär i log₂(CPM + 1) och varje punkt motsvarar en gen.
- **Uttrycksmatris** visar prover på rader och de sökta generna eller genparen i kolumner. Välj en ruta med musen eller piltangenterna och Enter. Vid parning väljer rutan både person och gen eller genpar. Prova att välja P2 och se hur A och B ändras samtidigt. I oparade lägen ändras bara den valda genen eller genparet.

## Hur många celler syns på kartan?

| Urval | Punkter i kartan | Celler i tabellunderlaget | Gräns per prov |
|---|---:|---:|---:|
| GSE144236 · Keratinocyter från 7 personer | 4 148 | 18 359 | 320 |
| GSE144236 · Alla celltyper från 10 personer | 4 789 | 48 164 | 240 |
| Ganier m.fl. · Hårfollikel, oparade prover | 2 567 | 2 567 | Alla |

I de två första kartorna valdes celler slumpmässigt utan återläggning inom varje prov. Gränsen gör att de största proverna tar mindre plats. Prover från samma person kan innehålla olika många celler. Kartorna från GSE144236 överlappar, så deras cellantal ska inte läggas ihop.

Tabellen använder hela det valda provet. För EPCAM + CDH3 hos P1 registrerades båda RNA-signalerna i 10 av 751 celler från normal hud (1,33 %) och i 63 av 1 064 från tumörprovet (5,92 %). **A − B blir −4,59 procentenheter**. B är högre hos alla sju personer i keratinocyturvalet. Medianen av de sju skillnaderna är −5,51 procentenheter. På kartan syns bara 320 celler per prov för P1.

CSV-exporten följer urvalet och sorteringen. `A_minus_B` är skillnaden i procentenheter för cellandelar och i log₂(CPM + 1) för hel vävnad. I [version 0.5](RAPPORT_v05.md) kom tumörprovet först. För samma kontroll- och tumörprov byter därför skillnaden tecken. Jämför `Typ_A`, `Typ_B` och provkoderna innan du sammanför exporter.

Övriga åtta urval använder en 3D-punkt per gen eller genpar. Axlarna visar A, B och medianen för proverna i matrisen. De vyerna innehåller inga enskilda cellpunkter.

## Hur skapades grupperna?

[Byggskriptet](motor/projection_v06.py) verifierar källfiler och antal mot provtabellerna. Det normaliserar varje cells RNA-värden till 10 000 räknade signaler och använder log(1 + värdet). För varje karta används de 1 200 gener som varierar mest i urvalet. PCA sammanfattar mätningarna i 25 komponenter. Därefter skapas två separata resultat från samma komponenter.

1. t-SNE beräknar tre koordinater per cell. Kartan visar likheter i RNA-mönster. Avstånden är inga anatomiska mått. En rotation ändrar bara kameran.
2. K-means delar in cellerna i sju grupper. Sju är ett förvalt antal för att utforska datan. K1–K7 är lokala för varje karta och har ingen fastställd biologisk betydelse. Skillnader mellan personer, mätmetoder och celltyper kan påverka grupperna.

Slumpfröet är 144236. Körningen använde scikit-learn 1.9.0, NumPy 2.5.0, SciPy 1.18.0 och h5py 3.16.0. Appen läser sparade koordinater, gruppnummer och en markering för vilka gener i panelen som hade värden över noll per cell. Råfiler och enskilda cellers streckkoder ingår inte i repot. Allt visas lokalt utan konto, betalning eller provperiod.

## Kontroller och nästa steg

Sex datatester kontrollerar bland annat provpar, antal, genpanelens täckning och kopplingen mellan celler och kluster. Gränssnittstestet körs i Edge med nätverket avstängt och omfattar 25 kombinationer av urval och jämförelseläge. Det kontrollerar även provordning, tecken i CSV-exporten, synliga matrisrutor, byte av provpar, menyer, sökning och kortkommandon. Layouten testas även på en smal mobilskärm.

De elva urvalen från nio källor är samma underlag som i [0.5](RAPPORT_v05.md). Där finns källänkar och kända begränsningar. Projektet täcker en del av tillgänglig hudcancerforskning. Appen kan användas för att undersöka data. Den kan inte ställa diagnos eller avgöra om en behandling fungerar.

Nästa steg är att mäta hur mycket klustren ändras när en person i taget lämnas utanför. Kontrollera också varför Smart-seq-urvalet skiljer sig från artikelns cellantal innan det används för starkare slutsatser.
