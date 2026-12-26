# Roll & Kontakt

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Appen är till för den som vill undersöka RNA i publicerade hudprover. Både den som läser sitt första diagram och den som arbetar med flera prover behöver kunna se underlag, jämförelseriktning och enhet.

## Product Purpose

Jämför två prover inom samma studie, urval och mätmetod. Följ samma gen eller genpar mellan prover, uttrycksmatris, punktdiagram och 3D-vy.

## Operating Context

Svenskt gränssnitt. Windows-versionen 0.7 alpha öppnas lokalt med RollKontakt.exe eller Starta.cmd. Webbversionen 0.6 öppnas separat med index.html. Inga konton, avgifter, provperioder, externa typsnitt eller tjänster behövs. Den som öppnar en källänk väljer själv att lämna appen.

## Capabilities and Constraints

Vid jämförelser mellan provtyper är A normal hud eller intilliggande vävnad enligt källan. B är tumörprov. Behåll också jämförelser mellan två prover av samma typ. Visa kopplingen till samma person bara där underlaget stöder den. Skillnaden är alltid A minus B, även i exporter. Andelar beräknas på hela provet. En karta kan visa ett urval av celler. Windows-versionen visar också hur medianen ändras när en person i taget utelämnas ur parade jämförelser. Den läser lokala CSV-filer med sammanräknade antal för ett mått i taget. Appen saknar klinisk validering.

## Evidence on Hand

Provtabellerna i resultat_v04, app/data.js, de bearbetade kartorna i app/projection-data.js och versionsrapporterna dokumenterar vad som ingår. Visa inte enskilda celler för urval som bara har provtabeller.
