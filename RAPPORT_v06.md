# Roll & Kontakt 0.6 · Arbetsrapport

## Så använder du den nya vyn

Öppna **Starta.cmd**. Startvyn jämför ett tumörprov med normal hud från samma person i GSE144236. Personen har beteckningen P1 i studien. Välj en annan person i listan för prov A eller klicka på en rad i **Matchade prover**. När **Samma person** är markerat följer prov B med.

- Dra i **Cellkarta** för att rotera. Klicka på en färg för att framhäva en grupp. Klicka igen för att se alla.
- Välj **Prov** för att färga cellerna från A och B. Övriga celler ligger kvar i grått som jämförelse. **Genpar** markerar celler med båda RNA-signalerna över noll i hela kartan.
- I **Prov A × B** visar varje punkt en rad i genlistan. Under diagonalen är värdet högre i A. Klicka på punkten för att se den genen eller det genparet i de andra diagrammen.
- **Uttrycksmatris** visar prover på rader och de sökta generna eller genparen i kolumner. Välj en ruta med musen eller piltangenterna och Enter. F1 visar manualen.

## Hur många celler syns på kartan?

| Urval | Punkter i kartan | Celler i tabellunderlaget | Gräns per prov |
|---|---:|---:|---:|
| GSE144236 · Keratinocyter från 7 personer | 4 148 | 18 359 | 320 |
| GSE144236 · Alla celltyper från 10 personer | 4 789 | 48 164 | 240 |
| Ganier m.fl. · Hårfollikel, oparade prover | 2 567 | 2 567 | Alla |

I de två första kartorna valdes celler slumpmässigt utan återläggning inom varje prov. Gränsen gör att de största proverna tar mindre plats. Prover från samma person kan innehålla olika många celler. Kartorna från GSE144236 överlappar, så deras cellantal ska inte läggas ihop.

Tabellens andelar beräknas alltid på hela det valda provet. I startvyn har P1 exempelvis båda RNA-signalerna för EPCAM och CDH3 i 63 av 1 064 celler från tumörprovet och i 10 av 751 från normal hud. Det ger 5,92 % respektive 1,33 %. På kartan syns 320 celler från vardera provet. Antalet markerade punkter där kan därför ge en annan andel.

Övriga åtta urval använder en 3D-punkt per gen eller genpar. Axlarna visar A, B och medianen för proverna i matrisen. De vyerna innehåller inga enskilda cellpunkter.

## Hur skapades grupperna?

[Byggskriptet](motor/projection_v06.py) verifierar källfiler och antal mot provtabellerna. Det normaliserar varje cells RNA-värden till 10 000 räknade signaler och använder log(1 + värdet). För varje karta används de 1 200 gener som varierar mest i urvalet. PCA sammanfattar mätningarna i 25 komponenter. Därefter skapas två separata resultat från samma komponenter.

1. t-SNE beräknar tre koordinater per cell. Kartan visar likheter i RNA-mönster. Avstånden är inga anatomiska mått. En rotation ändrar bara kameran.
2. K-means delar in cellerna i sju grupper. Sju är ett förvalt antal för att utforska datan. K1–K7 är lokala för varje karta och har ingen fastställd biologisk betydelse. Skillnader mellan personer, mätmetoder och celltyper kan påverka grupperna.

Slumpfröet är 144236. Körningen använde scikit-learn 1.9.0, NumPy 2.5.0, SciPy 1.18.0 och h5py 3.16.0. Appen läser sparade koordinater, gruppnummer och en markering för vilka gener i panelen som hade värden över noll per cell. Råfiler och enskilda cellers streckkoder ingår inte i repot. Allt visas lokalt utan konto, betalning eller provperiod.

## Kontroller och nästa steg

Sex automatiska datatester godkändes. De kontrollerar bland annat provpar, antal, täckningen av genpanelen och kopplingen mellan celler och kluster. Gränssnittstestet i Edge gick igenom 25 jämförelselägen, tangentbordsstyrning, diagram, sökning, CSV, hjälp och olika skärmbredder.

De elva urvalen från nio källor är samma underlag som i [0.5](RAPPORT_v05.md). Där finns källänkar och kända begränsningar. Projektet täcker en del av tillgänglig hudcancerforskning. Appen kan användas för att undersöka data. Den kan inte ställa diagnos eller avgöra om en behandling fungerar.

Nästa steg är att mäta hur mycket klustren ändras när en person i taget lämnas utanför. Kontrollera också varför Smart-seq-urvalet skiljer sig från artikelns cellantal innan det används för starkare slutsatser.
