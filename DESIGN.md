---
name: Roll & Kontakt
description: En lokal arbetsyta för att jämföra RNA i hudprover.
colors:
  brand: '#0F4C81'
  focus: '#0F649B'
  selected: '#EAF3FC'
  normal: '#2563EB'
  tumour: '#D97706'
  adjacent: '#087B88'
  gene: '#7C3AED'
  muted-point: '#8799AC'
  surface: '#FFFFFF'
  line: '#879BB0'
  ink: '#12263C'
  text: '#334155'
  dim: '#526479'
  grid: '#DCE5EE'
  axis: '#8799AF'
  k1: '#0072B2'
  k2: '#D55E00'
  k3: '#008B6F'
  k4: '#A64F99'
  k5: '#D99B06'
  k6: '#5049A6'
  k7: '#399BC9'
  m0: '#EDF8F6'
  m1: '#B4E4DC'
  m2: '#59BDB5'
  m3: '#2788A4'
  m4: '#315493'
  m5: '#2A215B'
  base: '#DCE3EB'
  soft: '#F2F5F8'
  edge: '#B7C3CF'
  label: '#475569'
  teal: '#0D9488'
  a-text: '#1D54BF'
  b-text: '#A55005'
  canvas: '#F8FAFC'
  pane: '#E8EDF3'
  chrome: '#D5DEE8'
  active-top: '#416F9D'
  active-bottom: '#24507E'
  pressed: '#D3E5F6'
  hover: '#FFD98A'
  gold: '#E4C476'
  ochre: '#6F592B'
  tooltip: '#FFFFDF'
  blue-deep: '#173F7E'
  teal-deep: '#18455C'
  amber-deep: '#913A17'
  rail-edge: '#E2E7ED'
  adjacent-text: '#066874'
  track: '#71869B'
typography:
  caption:
    fontFamily: Tahoma, Verdana, Arial, sans-serif
    fontSize: 11px
    fontWeight: 400
    lineHeight: 1.35
  tick:
    fontFamily: Consolas, "Courier New", monospace
    fontSize: 11px
    fontWeight: 400
  body:
    fontFamily: Tahoma, Verdana, Arial, sans-serif
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.35
  title:
    fontFamily: Tahoma, Verdana, Arial, sans-serif
    fontSize: 12px
    fontWeight: 700
    lineHeight: 1.25
  readout:
    fontFamily: Consolas, "Courier New", monospace
    fontSize: 12px
    fontWeight: 400
  gene:
    fontFamily: Consolas, "Courier New", monospace
    fontSize: 12px
    fontWeight: 700
  window:
    fontFamily: Tahoma, Verdana, Arial, sans-serif
    fontSize: 13px
    fontWeight: 700
    lineHeight: 1.25
  stat:
    fontFamily: Consolas, "Courier New", monospace
    fontSize: 14px
    fontWeight: 700
    lineHeight: 1.2
  selection:
    fontFamily: Consolas, "Courier New", monospace
    fontSize: 15px
    fontWeight: 700
    lineHeight: 1.25
rounded:
  square: 0px
spacing:
  edge: 1px
  gap: 5px
  pad: 8px
components:
  button:
    textColor: '{colors.ink}'
    typography: '{typography.body}'
    rounded: '{rounded.square}'
  search:
    backgroundColor: '{colors.surface}'
    textColor: '{colors.ink}'
    rounded: '{rounded.square}'
    typography: '{typography.body}'
  menu:
    textColor: '{colors.ink}'
    typography: '{typography.body}'
    backgroundColor: '{colors.soft}'
  tab-active:
    textColor: '{colors.brand}'
    typography: '{typography.title}'
    rounded: '{rounded.square}'
    backgroundColor: '{colors.canvas}'
  plot:
    backgroundColor: '{colors.surface}'
    textColor: '{colors.ink}'
    rounded: '{rounded.square}'
  row-selected:
    backgroundColor: '{colors.brand}'
    textColor: '{colors.surface}'
    typography: '{typography.readout}'
  status:
    textColor: '{colors.text}'
    typography: '{typography.body}'
    backgroundColor: '{colors.pane}'
---

# Design System: Roll & Kontakt

## Overview

**Creative North Star: "Laboratorieprogram från tidigt 2000-tal"**

En gråblå fönsterram samlar menyer, flikar och statusrad. Vita diagramytor håller provdata i centrum. Provval, mätvärden och enheter går att följa mellan tabellen och kartan.

**Key Characteristics:**

- Raka hörn och smala, nedsänkta kanter.
- Silvergrå knappar med tydligt nedtryckt läge.
- Justerade sifferkolumner och synliga enheter.

## Colors

Marinblått markerar programmets ram och aktiva val. Normal hud är blå, intilliggande vävnad turkos och tumörprov orange. Vid två kontrollprov får B den mörkare nyansen. Vid två tumörprov får A den mörkare nyansen. Följ provvalet i alla vyer.

Matrisen går från ljus mint till mörkt indigo med ökande uttryck. Kluster har egna färger. Violett framhäver celler där båda RNA-signalerna registrerats.

## Typography

Använd Tahoma för menyer och rubriker, med Verdana och Arial som reserv. Sätt genbeteckningar och mätvärden i Consolas eller Courier New. Högerställ tal och behåll svenska decimaltecken.

Använd 11 px för axelvärden, 12 px för menyer och tabeller och 13 px för fönsterrubriker. Visa provens mätvärden i fetstil vid 14 px och vald gen vid 15 px. På smala skärmar får genens text krympa till 13 px.

## Layout

Lägg menyer och flikar överst och statusraden längst ned. Provfältet spänner över två kolumner i förhållandet 3 till 2. Kartan står till vänster. Matrisen och punktdiagrammet delar högerkolumnen. Genlista och provfördelning följer under. Vid högst 855 px staplas vyerna.

## Elevation & Depth

En tunn ljus kant mot en mörkare kant ger knapparna en fasad profil. Vänd kanterna när knappen trycks ned. Sänk in textfält, diagram och statusfält i fönsterramen.

## Shapes

Behåll raka hörn på kontroller, flikar och diagram. Skriv enheten i diagramrubriken. Cirkeln står för A och romben för B i provfördelningen.

## Components

- **Provval.** Visa aktiv jämförelse i flikraden. Visa låst prov B även när det följer A.
- **Sökning och export.** Ge sökfältet vit bakgrund och CSV-exporten samma knappform som övriga verktyg.
- **Matris och lista.** Markera samma gen med en ram i matrisen och vit text på en marinblå rad i listan.
- **Punktdiagram.** Placera A vågrätt och B lodrätt. Ange kvadratrotsskala för cellandelar och visa avläsningen i procent. För vävnad visas log₂(CPM + 1) på linjära axlar.
- **Karta.** Starta rotation på användarens begäran. Behåll kamerakontrollerna på kartan och teckenförklaringen under den.
- **Statusrad.** Håll uppgiften om forskningsbruk synlig när användaren byter prov.

## Do's and Don'ts

### Do:

- Visa A minus B med tecken och rätt enhet.
- Visa både färg och form för prov A och B.
- Ange hur många celler kartan visar av hela underlaget.

### Don't:

- Koppla aldrig ihop prov utan stöd för samma person.
- Rita aldrig enskilda celler för en studie med enbart provtabeller.
- Använd aldrig klusterfärg som diagnos.
