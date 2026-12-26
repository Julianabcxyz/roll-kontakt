# Arbetsrapport · Roll & Kontakt 0.5

## Vad som är nytt

Appen har elva urval från nio datakällor. Den körs lokalt och beräknar andelar och skillnader från sparade antal när du byter prov. Sökning, sortering, diagram, hjälpruta och CSV-export fungerar utan nätverk. Externa källänkar öppnas först när du väljer dem.

## Matchning och täckning

| Underlag | Kontrollerat material | Mått |
|---|---|---|
| [GSE144236](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE144236), Ji m.fl. | 10 personer med skivepitelcancer. 26 299 celler från tumörprov och 21 865 från normal hud. | 39 genpar |
| Samma studie, utvalda keratinocyter | 7 av de 10 har användbara celler på båda sidor. 4 883 respektive 13 476 celler. | 39 genpar |
| [GSE125285](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE125285) | 25 par vid basalcellscancer och 10 vid skivepitelcancer. Vävnad intill tumören är en separat kontrolltyp. | 30 enskilda gener, log₂(CPM + 1) |
| [Ganier m.fl.](https://doi.org/10.1073/pnas.2313326120) | 8 BCC-prov och 13 normalprov. Oparade. | 41 genpar |
| [GSE141526](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE141526) | 4 BCC-prov och 2 intilliggande prov. Ingen matchning antas från namnet. | 41 genpar |
| [GSE193269](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE193269) | 3 normalprov från hårbotten. | 41 genpar |
| [GSE254918](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE254918) | 3 BCC-prov och 5 normalprov i appen. Preliminärt, se nedan. | 39 genpar |
| Normal hud från [2021](https://doi.org/10.1038/s41419-021-03724-6), [2018](https://doi.org/10.1016/j.celrep.2018.09.006) och [2026](https://doi.org/10.1038/s41467-026-69587-7) | 3, 6 respektive 6 donatorer i separata urval. | 41 genpar per studie |

GSE144236 har en rättad metadatafil, patient_metadata_new.txt.gz. Motorn jämförde alla 48 164 cell-ID:n med matrisen och kontrollerade dessutom patient och vävnad för varje kolumn. Keratinocyturvalet använder Tumor_KC_* och TSK från tumörprov samt Normal_KC_* från normal hud. P3, P4 och P8 saknar detta urval. BEX3 saknas under det exakta namnet och två par utgår. Saknade gener räknas aldrig som noll.

För GSE125285 verifierades 70 provnamn mot patientkod, diagnos och vävnad. V01–V35 är lokala studieetiketter. Resultatet säger inget om huruvida två gener finns i samma cell. Endast aggregerade värden för panelen har inkluderats. Källfiler ligger utanför Git.

## Så läses resultatet

Två RNA-värden över noll i samma cell räknas som en träff. Skillnaden i procentenheter är andelen i A minus andelen i B. I en parad vy väger varje person lika i medianen, oavsett cellantal. Diagrammets skala anpassas till vald gen eller valt par. Etiketten frisk avser källans klassning av hudprovet, inte en bedömning av hela personen.

Som kontroll ger startvyn för P1 och EPCAM + CDH3 63 av 1 064 respektive 10 av 751, alltså 5,92 % och 1,33 %. Differensen är +4,59 procentenheter. Medianen i de sju parade keratinocytproverna är +5,51 procentenheter. Med alla celltyper i de tio paren blir medianen +2,22. Urvalen överlappar och sammansättningen skiljer sig. Detta är beskrivande mått utan klinisk validering.

## Begränsningar och nästa arbete

1. Stäm av Smart-seq-filtret mot originalförfattarnas cellista. Hela studien ger 5 047 celler i vår omräkning mot artikelns 4 824. Vyn är preliminär.
2. För matchad basalcellscancer behövs fortfarande en verifierad koppling på encellsnivå till normal hud. GSE221390 granskades men den gemensamma matrisens streckkoder räckte inte för att fastställa parning. Den ingår inte i jämförelserna.
3. Dokumentera och förhandsbestäm urvalet före nästa oberoende studie. Ta hänsyn till provplats, celltyp, mätmetod, osäkerhet och flera samtidiga jämförelser. Antal personer är centralt för slutsatser om människor.
4. Utöka GitHubs arbetsflöde till testerna i tests när behörigheten medger det. Dagens arbetsflöde täcker äldre kod.

Detta är en avgränsad genomgång av öppna källor, ingen fullständig inventering av världens patientdata. Appen använder ingen betaltjänst eller provperiod.
