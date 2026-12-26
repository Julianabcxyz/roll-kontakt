# =====================================================================
#  ROLL & KONTEXT – Version 0.3 ("bevisat, inte slump")
#
#  Nytt i v0.3 (jämfört med v0.2):
#   * Ett KONTROLLTEST (CELL 10) som visar att genparen och avståndet
#     inte är slump. Utan det vet vi ingenting.
#   * En kort läshjälp i slutet (CELL 11): så tolkar du resultatet.
#
#  Skillnad mot v0.1:
#   * Datan är nu RIKTIG cancer: basalcellscancer i hud jämfört med
#     frisk hud, hämtad direkt från CZ CELLxGENE Discover.
#   * Vi jämför bara celler av SAMMA celltyp (hårfollikel-keratinocyter)
#     och friska celler från SAMMA kroppsdel och SAMMA kön som tumören.
#     Då kan inte celltyp, kroppsdel eller kön förklara skillnaden.
#   * Varje AND-gate måste fungera i ALLA cancordonatorer, inte bara i en.
#     Det skyddar mot att en enda donator lurar oss.
#   * AND-gates ("polis-logik"), UMAP-karta och Optimal Transport med
#     pilar fungerar som i v0.1.
#
#  Ärligt förbehåll: ingen donator har både cancerceller och friska celler.
#  Resultatet är kandidater att undersöka, inte färdiga läkemedelsmål.
#  Generna mäts som RNA (budskap), inte som protein på cellytan.
#
#  Vad det här skriptet gör:
#   1. Installerar biblioteken som behövs.
#   2. Laddar ner öppet cancerdata från CELLxGENE (en fil, en länk).
#   3. Ritar en 2D-karta (UMAP): frisk vävnad = blå, cancerceller = röda.
#   4. Letar 5 AND-gates: två gener som är på i cancerceller men nästan
#      aldrig i friska celler (bara celler med BÅDA träffas).
#   5. Räknar med Optimal Transport (POT) ut den billigaste vägen som
#      knuffar cancercellerna mot ett friskt tillstånd, och ritar pilar.
#   6. Kontrolltest: blandar etiketter 200 gånger och jämför avståndet
#      mot två friska halvor. Visar att resultatet inte är slump.
#
#  Datakälla (helt gratis och öppen):
#   CZ CELLxGENE Discover, dataset 14363b6e-3428-45b0-8704-10fd5d6316df
#   "Multi-scale spatial mapping of cell populations across anatomical
#    sites in healthy human skin and basal cell carcinoma" (PNAS 2023).
#   9841 celler: 7101 friska och 2740 cancerceller.
#   doi:10.1073/pnas.2313326120
#
#  Allt körs gratis i Google Colab. Ingen data laddas ner manuellt.
# =====================================================================


# =====================================================================
# CELL 1 – Installation av bibliotek (körs en gång, tar ~1 minut)
# =====================================================================
import importlib, subprocess, sys

# Om något saknas -> installera automatiskt. Annars hoppa över.
_behover = []
for _pkg, _modul in [
    ("scanpy", "scanpy"),
    ("anndata", "anndata"),
    ("POT", "ot"),
    ("scikit-learn", "sklearn"),
    ("matplotlib", "matplotlib"),
    ("umap-learn", "umap"),
]:
    try:
        importlib.import_module(_modul)
    except ImportError:
        _behover.append(_pkg)

if _behover:
    print("Installerar:", ", ".join(_behover))
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--upgrade"] + _behover, check=True)
else:
    print("Alla bibliotek finns redan. Hoppar över installation.")


# =====================================================================
# CELL 2 – Importera bibliotek och bestäm inställningar
# =====================================================================
import os
import time
import urllib.request
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import anndata as ad
import scanpy as sc
import ot                                   # POT = Python Optimal Transport
from scipy.spatial.distance import cdist

warnings.filterwarnings("ignore")
sc.settings.verbosity = 1                    # mindre prat i utskriften

# ---- Var datan sparas (i Colab: /content/rk_data) ----
DATA_DIR = "rk_data"
os.makedirs(DATA_DIR, exist_ok=True)

# ---- Länk till den öppna cancervanan (CZ CELLxGENE Discover) ----
DATASET_URL = "https://datasets.cellxgene.cziscience.com/0f8c8bcc-5554-4a92-bce4-de26b7285b63.h5ad"
DATASET_FIL = "cellxgene_hud_bcc.h5ad"

# ---- Etiketter och färger ----
FRISK = "Frisk"
SJUK = "Cancer (basalcellscancer)"
FARG_FRISK = "#2b7bba"     # blå = frisk cell
FARG_SJUK = "#d94a3d"      # röd = cancercell

RANDOM_STATE = 42          # samma siffra = samma resultat varje körning
np.random.seed(RANDOM_STATE)


# =====================================================================
# CELL 3 – Hämta datan, ta bort allt utom en celltyp, spara som AnnData
# =====================================================================
def ladda_ner(url, filnamn):
    """Laddar ner en fil om den inte redan finns på disken."""
    sokvag = os.path.join(DATA_DIR, filnamn)
    if os.path.exists(sokvag) and os.path.getsize(sokvag) > 0:
        print(f"  [finns redan] {filnamn}")
        return sokvag
    print(f"  [laddar ner]  {filnamn} (~93 MB) ...")
    t0 = time.time()
    begar = urllib.request.Request(url, headers={"User-Agent": "roll-kontakt/0.2"})
    with urllib.request.urlopen(begar, timeout=300) as svar, open(sokvag, "wb") as ut:
        while True:
            bit = svar.read(1024 * 1024)          # 1 MB i taget
            if not bit:
                break
            ut.write(bit)
    print(f"  Nedladdning klar på {time.time() - t0:.0f} s")
    return sokvag


def valj_celltyp(adata, minsta=200):
    """Väljer den celltyp som finns i både frisk och sjuk vävnad med flest
    cancerceller. Då jämför vi äpplen med äpplen (samma celltyp)."""
    tabell = pd.crosstab(adata.obs["cell_type"], adata.obs["status"])
    print("\nAntal celler per celltyp och status:")
    print(tabell.to_string())
    for kol in (FRISK, SJUK):
        if kol not in tabell.columns:
            tabell[kol] = 0
    gemensamma = tabell[(tabell[FRISK] >= minsta) & (tabell[SJUK] >= minsta)]
    if gemensamma.empty:                       # ingen celltyp har nog många av båda
        print("Ingen celltyp har nog många celler av båda sorterna – använder alla.")
        return None
    vald = gemensamma[SJUK].idxmax()
    print(f"\nVi fortsätter med celltypen: {vald} "
          f"({int(gemensamma.loc[vald, FRISK])} friska, {int(gemensamma.loc[vald, SJUK])} cancerceller)")
    return vald


def matcha_frisk_baslinje(adata):
    """Behåll alla cancerceller, men bara friska celler från samma kroppsdel
    (t.ex. ansiktshud) och samma kön som cancercellerna.
    Då kan inte kön eller kroppsdel förklara skillnaden mellan grupperna."""
    sjuk = (adata.obs["status"] == SJUK).to_numpy()
    platser = adata.obs.loc[sjuk, "tissue"].astype(str).unique()
    kon = adata.obs.loc[sjuk, "sex"].astype(str).mode()[0]
    frisk = (adata.obs["status"] == FRISK).to_numpy()
    frisk_bra = frisk & adata.obs["tissue"].astype(str).isin(platser).to_numpy() \
        & (adata.obs["sex"].astype(str) == kon).to_numpy()
    print(f"\nFriska celler matchas med tumören: samma kroppsdel ({', '.join(platser)}) "
          f"och samma kön ({kon}).")
    print(f"  Friska celler kvar: {int(frisk_bra.sum())} av {int(frisk.sum())}.")
    return adata[(sjuk | frisk_bra)].copy()


def hamta_dataset():
    """Laddar ner och förbereder ett AnnData-objekt (celler x gener)."""
    print("Hämtar data från CZ CELLxGENE Discover (öppen forskningsdata) ...")
    sokvag = ladda_ner(DATASET_URL, DATASET_FIL)

    print("Läser filen ...")
    t0 = time.time()
    rå = sc.read_h5ad(sokvag)                  # färdigstädad data från CELLxGENE
    # CELLxGENE sparar normaliserade värden i .X och RÅA räkningar i .raw.
    # Vi vill räkna själva, så vi tar räkningarna.
    adata = rå.raw.to_adata()
    print(f"  Klar på {time.time() - t0:.0f} s. {adata.n_obs} celler, {adata.n_vars} gener.")

    # Gen-namn: var_names är ENSG-nummer. Vi visar hellre riktiga gennamn.
    adata.var["symbol"] = adata.var["feature_name"].astype(str).str.strip()
    tomma = adata.var["symbol"] == ""
    adata.var.loc[tomma, "symbol"] = adata.var_names[tomma]      # saknar namn -> använd ENSG-numret
    adata.var_names = adata.var["symbol"].to_numpy()
    adata.var_names_make_unique()

    # Tydlig etikett på svenska: frisk eller cancercell?
    adata.obs["status"] = np.where(adata.obs["disease"] == "normal", FRISK, SJUK).astype(str)

    # Bara celler med känd status (frisk / basalcellscancer)
    adata = adata[adata.obs["disease"].isin(["normal", "basal cell carcinoma"])].copy()

    # Jämför bara en och samma celltyp (som finns i båda grupperna).
    vald = valj_celltyp(adata)
    if vald is not None:
        adata = adata[adata.obs["cell_type"] == vald].copy()

    # Friska celler från samma kroppsdel och samma kön som tumören.
    adata = matcha_frisk_baslinje(adata)

    print("\nDatasetet är laddat:")
    print(adata)
    print("\nAntal celler per status:")
    print(adata.obs["status"].value_counts().to_string())
    return adata


adata = hamta_dataset()


# =====================================================================
# CELL 4 – Städa datan och normalisera
# =====================================================================
# 1. Ta bort celler med för få gener (dåliga/förstörda celler).
sc.pp.filter_cells(adata, min_genes=200)
# 2. Ta bort gener som knappt syns i någon cell (brus).
sc.pp.filter_genes(adata, min_cells=3)

# 3. Normalisera: varje cell får samma totala mängd RNA (10 000).
sc.pp.normalize_total(adata, target_sum=1e4)
# 4. Log-transformera: gör skillnader lagom stora.
sc.pp.log1p(adata)

print(f"Efter städning: {adata.n_obs} celler och {adata.n_vars} gener.")
print(adata.obs["status"].value_counts().to_string())


# =====================================================================
# CELL 5 – "Polis-logiken": hitta AND-gates (två markörer, bara i cancer)
# =====================================================================
# Idén: ett läkemedel ska bara träffa en cell som har BÅDE "rånarluva"
# och "pistol". Vi letar därför efter genpar (A, B) där:
#   - A och B är PÅ i många cancerceller
#   - A och B är AV i nästan alla friska celler
#   - nästan ingen frisk cell har BÅDA på samtidigt (högst 1 %)
# Kraven för ett genpar står här på ETT ställe. Kontrolltestet i CELL 10
# använder samma siffror, så det aldrig testar andra regler än CELL 5.
MIN_SJUK = 0.25          # genen på i minst 25 % av cancercellerna
MAX_FRISK = 0.10         # genen på i högst 10 % av de friska cellerna
MAX_BADA_FRISK = 0.01    # båda generna samtidigt: högst 1 % av friska
MIN_BADA_SJUK = 0.05     # båda generna samtidigt: minst 5 % av cancer
MAX_KANDIDATER = 80      # så många kandidatgener testas som par


def hitta_and_gates(adata, min_sjuk=MIN_SJUK, max_frisk=MAX_FRISK, max_bada_frisk=MAX_BADA_FRISK,
                    minsta_donatorceller=20, krav_cancordonator=0.10,
                    max_friskdonator=0.05, topp=5):
    """Returnerar en tabell med de bästa genparen (AND-gates).

    Krav för ett genpar (A, B):
      * A och B är var för sig på i minst 25 % av cancercellerna.
      * A och B är var för sig på i högst 10 % av de friska cellerna.
      * BÅDA är samtidigt på i högst 1 % av de friska cellerna.
      * I VARJE cancordonator (med minst 20 celler) har minst 10 % av
        cellerna båda generna på.
      * Ingen frisk donator (med minst 20 celler) har båda på i mer än 5 %.
    Rankning: störst skillnad mellan cancerceller och friska celler.
    """
    sjuk = (adata.obs["status"] == SJUK).to_numpy()
    frisk = (adata.obs["status"] == FRISK).to_numpy()
    n_sjuk, n_frisk = int(sjuk.sum()), int(frisk.sum())

    # 1/0-matris: är genen på (minst 1 molekyl) i cellen?
    pa = (adata.X > 0).tocsr()
    pa_sjuk = pa[sjuk]
    pa_frisk = pa[frisk]

    andel_sjuk = np.asarray(pa_sjuk.mean(axis=0)).ravel()     # andel cancerceller med genen PÅ
    andel_frisk = np.asarray(pa_frisk.mean(axis=0)).ravel()   # andel friska celler med genen PÅ

    # Kandidatgener: på i många cancerceller, av i de flesta friska.
    kandidater = np.where((andel_frisk <= max_frisk) & (andel_sjuk >= min_sjuk))[0]
    if len(kandidater) < 2:
        print("Hittade inga kandidatgener med dessa krav.")
        return pd.DataFrame()

    # Behåll de 80 starkaste kandidaterna (snabbar upp parsökningen).
    antal_alla = len(kandidater)
    kandidater = kandidater[np.argsort(andel_sjuk[kandidater])[::-1]][:MAX_KANDIDATER]

    # Räkna hur många celler som har BÅDA generna på (A och B samtidigt).
    B_s = pa_sjuk[:, kandidater].astype(np.float32)
    B_f = pa_frisk[:, kandidater].astype(np.float32)
    co_sjuk = (B_s.T @ B_s).toarray()      # antal cancerceller med båda
    co_frisk = (B_f.T @ B_f).toarray()     # antal friska celler med båda

    andel_bada_sjuk = co_sjuk / n_sjuk
    andel_bada_frisk = co_frisk / n_frisk

    # ---- Donator-koll: varje donator är en egen person ----
    # Vi räknar bara donatorer med minst 20 celler (annars blir procenten
    # slumpmässig: 0 av 3 celler betyder ingenting).
    def donator_data(don_id, minsta):
        """Donatornummer för varje cell + vilka donatorer som har nog många celler."""
        _, kod, antal = np.unique(don_id, return_inverse=True, return_counts=True)
        return kod, antal >= minsta, antal

    def andel_per_donator(bada, kod, antal):
        """Andel celler med båda generna på, för varje donator."""
        summa = np.bincount(kod, weights=bada.astype(float), minlength=len(antal))
        return summa / np.maximum(antal, 1)

    kod_s, bra_s, antal_s = donator_data(
        adata.obs.loc[sjuk, "donor_id"].astype(str).to_numpy(), minsta_donatorceller)
    kod_f, bra_f, antal_f = donator_data(
        adata.obs.loc[frisk, "donor_id"].astype(str).to_numpy(), minsta_donatorceller)

    namn = adata.var["symbol"].to_numpy()[kandidater]
    rader = []
    for i in range(len(kandidater)):
        for j in range(i + 1, len(kandidater)):
            # Båda på i en rimlig andel cancerceller, och nästan aldrig i frisk.
            if andel_bada_sjuk[i, j] < MIN_BADA_SJUK or andel_bada_frisk[i, j] > max_bada_frisk:
                continue

            # Donator-koll: alla cancordonatorer ska ha paret, ingen frisk donator.
            bada_s = np.asarray(B_s[:, i].multiply(B_s[:, j]).todense()).ravel()
            d_s = andel_per_donator(bada_s, kod_s, antal_s)[bra_s]
            if len(d_s) == 0 or (d_s < krav_cancordonator).any():
                continue
            bada_f = np.asarray(B_f[:, i].multiply(B_f[:, j]).todense()).ravel()
            d_f = andel_per_donator(bada_f, kod_f, antal_f)[bra_f]
            if len(d_f) and (d_f > max_friskdonator).any():
                continue

            rader.append({
                "gen_A": namn[i],
                "gen_B": namn[j],
                "sjuka_celler_bada_%": round(100 * andel_bada_sjuk[i, j], 1),
                "friska_celler_bada_%": round(100 * andel_bada_frisk[i, j], 2),
                "minsta_cancordonator_%": round(100 * d_s.min(), 1),
                "hogsta_friskdonator_%": round(100 * d_f.max(), 1) if len(d_f) else 0.0,
            })

    tabell = pd.DataFrame(rader)
    if tabell.empty:
        print("Hittade inga genpar som klarar kraven.")
        return tabell

    # Sortera på störst skillnad mellan cancerceller och friska celler.
    tabell["skillnad"] = tabell["sjuka_celler_bada_%"] - tabell["friska_celler_bada_%"]
    tabell = tabell.sort_values("skillnad", ascending=False).reset_index(drop=True)

    # Välj ut topp 5 par, men undvik att samma gen återkommer.
    valda, anvanda_gener = [], set()
    for _, rad in tabell.iterrows():
        if rad["gen_A"] in anvanda_gener or rad["gen_B"] in anvanda_gener:
            continue
        valda.append(rad)
        anvanda_gener.update([rad["gen_A"], rad["gen_B"]])
        if len(valda) == topp:
            break

    print(f"Krav: varje gen på i >= {100*min_sjuk:.0f}% av cancercellerna och <= {100*max_frisk:.0f}% av friska.")
    print(f"Båda på samtidigt i <= {100*max_bada_frisk:.1f}% av friska celler.")
    print(f"Donatorkrav: alla cancordonatorer (>= {minsta_donatorceller} celler) har paret i "
          f">= {100*krav_cancordonator:.0f}% av sina celler, och ingen frisk donator har det i "
          f"> {100*max_friskdonator:.0f}%.")
    print(f"Antal kandidatgener: {antal_alla} (de {len(kandidater)} starkaste testas som par). "
          f"Antal godkända genpar: {len(tabell)}.\n")
    return pd.DataFrame(valda).reset_index(drop=True)


and_gates = hitta_and_gates(adata)
print("TOPP 5 AND-GATES (genpar som är på i cancerceller men nästan aldrig i friska):")
if and_gates.empty:
    print("  Inga genpar hittades.")
else:
    print(and_gates[["gen_A", "gen_B", "sjuka_celler_bada_%", "friska_celler_bada_%",
                     "minsta_cancordonator_%", "hogsta_friskdonator_%"]]
          .to_string(index=False, float_format=lambda x: f"{x:.2f}"))


# =====================================================================
# CELL 6 – Bygg 2D-kartan (UMAP)
# =====================================================================
adata_plot = adata.copy()

# Välj ut de 2000 gener som varierar mest mellan cellerna.
sc.pp.highly_variable_genes(adata_plot, n_top_genes=2000)
adata_plot = adata_plot[:, adata_plot.var["highly_variable"]].copy()

# Skala varje gen så alla får liknande vikt, och klipp extrema värden.
sc.pp.scale(adata_plot, max_value=10)

# Komprimera ~2000 gener till 30 "huvudriktningar" (PCA).
sc.tl.pca(adata_plot, n_comps=30, svd_solver="arpack", random_state=RANDOM_STATE)

# Bygg en granne-graf och lägg ut cellerna på en 2D-karta (UMAP).
sc.pp.neighbors(adata_plot, n_neighbors=15, random_state=RANDOM_STATE)
sc.tl.umap(adata_plot, random_state=RANDOM_STATE)

umap = adata_plot.obsm["X_umap"]
pc = adata_plot.obsm["X_pca"]
status = adata_plot.obs["status"].to_numpy()
print("2D-karta klar. Varje punkt = en cell.")


# =====================================================================
# CELL 7 – Rita kartan: frisk = blå, cancer = röd
# =====================================================================
fig, ax = plt.subplots(figsize=(8, 7))
for etikett, farg in [(FRISK, FARG_FRISK), (SJUK, FARG_SJUK)]:
    m = status == etikett
    ax.scatter(umap[m, 0], umap[m, 1], s=6, alpha=0.6, c=farg,
               label=f"{etikett}  (n={int(m.sum())})", linewidths=0)
ax.set_title("Roll & Kontakt v0.3 – hudceller (UMAP)\nBlå = frisk, röd = basalcellscancer", fontsize=13)
ax.set_xlabel("UMAP-riktning 1")
ax.set_ylabel("UMAP-riktning 2")
ax.legend(loc="best", frameon=True, markerscale=2.5, fontsize=10)
ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout()
plt.savefig("roll_kontakt_v03_karta.png", dpi=150)
plt.show()


# =====================================================================
# CELL 8 – Optimal Transport: knuffa cancerceller mot friskt tillstånd
# =====================================================================
# Vi räknar i "tillståndsrummet" (PCA, 30 dimensioner).
# Friska och sjuka celler är två moln av punkter. Optimal Transport hittar
# det billigaste sättet att flytta hela det sjuka molnet så att det blir
# det friska molnet. Varje cancercell får en "pil" dit den billigast kan
# flyttas – vår matematiska behandlingsriktning.
sjuk_idx = np.where(status == SJUK)[0]
frisk_idx = np.where(status == FRISK)[0]

MAX_CELLER = 800                      # ta max 800 per grupp (snabbt och stabilt)
rng = np.random.default_rng(RANDOM_STATE)
val_sjuk = rng.choice(sjuk_idx, size=min(MAX_CELLER, len(sjuk_idx)), replace=False)
val_frisk = rng.choice(frisk_idx, size=min(MAX_CELLER, len(frisk_idx)), replace=False)

X_sjuk = pc[val_sjuk]                 # startpunkter (cancerceller)
X_frisk = pc[val_frisk]               # målpunkter (friska celler)

# Kostnadsmatris: hur "dyrt" är det att flytta cancercell i till frisk cell j?
C = cdist(X_sjuk, X_frisk, metric="sqeuclidean")

# Hur mycket "vikt" (massa) har varje cell? Lika mycket för alla.
a = np.ones(len(val_sjuk), dtype=np.float64) / len(val_sjuk)
b = np.ones(len(val_frisk), dtype=np.float64) / len(val_frisk)

# Lös transportproblemet exakt med "earth mover's distance".
print("Räknar ut den optimala förflyttningen (Earth Mover's Distance) ...")
t0 = time.time()
G = ot.emd(a, b, C)                   # G[i, j] = hur mycket av cell i som går till cell j

# Transportavståndet (Wasserstein-avstånd, W2): hur långt är det mellan
# cancertillståndet och det friska tillståndet?
W2 = float(np.sqrt((G * C).sum()))
print(f"  Klar på {time.time() - t0:.1f} s.")
print(f"  Wasserstein-avstånd (W2), cancer -> frisk: {W2:.2f} (i PCA-rummet)")

# Var hamnar varje cancercell? = viktat medelvärde av de friska målcellerna.
mal_umap = (G / G.sum(axis=1, keepdims=True)) @ umap[val_frisk]
start_umap = umap[val_sjuk]

# Rita kartan med pilar för ett urval av cancerceller.
N_PILAR = 120
pil_idx = rng.choice(len(val_sjuk), size=min(N_PILAR, len(val_sjuk)), replace=False)

fig, ax = plt.subplots(figsize=(9, 8))
ax.scatter(umap[frisk_idx, 0], umap[frisk_idx, 1], s=5, c="#c9d6e3",
           alpha=0.5, linewidths=0, label="Frisk (mål)")
ax.scatter(umap[sjuk_idx, 0], umap[sjuk_idx, 1], s=5, c="#f0b7b0",
           alpha=0.5, linewidths=0, label="Cancer (start)")
for i in pil_idx:
    ax.annotate("", xy=(mal_umap[i, 0], mal_umap[i, 1]),
                xytext=(start_umap[i, 0], start_umap[i, 1]),
                arrowprops=dict(arrowstyle="-|>", color="#1b3a57", lw=0.8,
                                alpha=0.55, shrinkA=0, shrinkB=0))
ax.set_title("Optimal Transport: varje pil = billigaste vägen från cancer mot frisk vävnad\n"
             f"(Wasserstein-avstånd W2 = {W2:.2f}, {len(pil_idx)} av {len(val_sjuk)} cancerceller visade)",
             fontsize=12)
ax.set_xlabel("UMAP-riktning 1")
ax.set_ylabel("UMAP-riktning 2")
ax.legend(loc="best", markerscale=2.5, fontsize=10)
ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout()
plt.savefig("roll_kontakt_v03_forflyttning.png", dpi=150)
plt.show()


# =====================================================================
# CELL 9 – Diagram över de 5 AND-gates + sammanfattning
# =====================================================================
if not and_gates.empty:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    y = np.arange(len(and_gates))
    etiketter = and_gates["gen_A"] + " + " + and_gates["gen_B"]
    ax.barh(y - 0.18, and_gates["sjuka_celler_bada_%"], height=0.36, color=FARG_SJUK,
            label="Cancerceller med BÅDA generna på")
    ax.barh(y + 0.18, and_gates["friska_celler_bada_%"], height=0.36, color=FARG_FRISK,
            label="Friska celler med BÅDA generna på")
    ax.set_yticks(y)
    ax.set_yticklabels(etiketter, fontsize=11)
    ax.invert_yaxis()
    ax.set_xlabel("Andel celler (%)")
    ax.set_title("Topp 5 AND-gates: rånarluva + pistol, nästan bara i cancerceller", fontsize=13)
    ax.legend(loc="lower right", fontsize=9)
    plt.tight_layout()
    plt.savefig("roll_kontakt_v03_and_gates.png", dpi=150)
    plt.show()

print("\n" + "=" * 64)
print("SAMMANFATTNING – Roll & Kontakt v0.3 (basalcellscancer)")
print("=" * 64)
print(f"Celler analyserade: {adata.n_obs} "
      f"({int((status == FRISK).sum())} friska, {int((status == SJUK).sum())} cancerceller)")
print(f"AND-gates (genpar som nästan bara är tända i cancerceller): {len(and_gates)} st")
if not and_gates.empty:
    for _, rad in and_gates.iterrows():
        print(f"   {rad['gen_A']} + {rad['gen_B']}: "
              f"{rad['sjuka_celler_bada_%']:.1f}% av cancercellerna / "
              f"{rad['friska_celler_bada_%']:.2f}% av friska cellerna "
              f"(sämsta cancordonator {rad['minsta_cancordonator_%']:.1f}%, "
              f"värsta friskdonator {rad['hogsta_friskdonator_%']:.1f}%)")
print(f"Optimal Transport: Wasserstein-avstånd W2 = {W2:.2f}")
print("Filer sparade: roll_kontakt_v03_karta.png, roll_kontakt_v03_forflyttning.png, ...")
print("=" * 64)


# =====================================================================
# CELL 10 – KONTROLLTEST: är siffrorna bättre än slumpen?
# =====================================================================
# Två frågor:
#   A) Hittar vi genpar bara för att vi letar så många? Byt etiketter på
#      cellerna slumpmässigt många gånger. Då finns ingen riktig cancer –
#      bara brus. Räknar hur många genpar som klarar kraven då.
#   B) Är avståndet cancer–frisk större än avståndet mellan två friska
#      halvor? Jämför lika många celler i båda fallen.

def antal_godkanda_par(pa, sjuk_mask, min_sjuk=MIN_SJUK, max_frisk=MAX_FRISK,
                       max_bada_frisk=MAX_BADA_FRISK, min_bada_sjuk=MIN_BADA_SJUK,
                       max_kandidater=MAX_KANDIDATER):
    """Räknar genpar som klarar samma globala krav som i CELL 5
    (utan donatorkoll). Används för att jämföra riktig data med slump."""
    frisk_mask = ~sjuk_mask
    n_s, n_f = int(sjuk_mask.sum()), int(frisk_mask.sum())
    ps = np.asarray(pa[sjuk_mask].mean(axis=0)).ravel()
    pf = np.asarray(pa[frisk_mask].mean(axis=0)).ravel()
    kand = np.where((pf <= max_frisk) & (ps >= min_sjuk))[0]
    if len(kand) < 2:
        return 0
    kand = kand[np.argsort(ps[kand])[::-1]][:max_kandidater]
    Bs = pa[sjuk_mask][:, kand].astype(np.float32)
    Bf = pa[frisk_mask][:, kand].astype(np.float32)
    cs = (Bs.T @ Bs).toarray()
    cf = (Bf.T @ Bf).toarray()
    ovan_triangeln = np.triu(np.ones_like(cs, dtype=bool), k=1)
    godkanda = (cs >= min_bada_sjuk * n_s) & (cf <= max_bada_frisk * n_f) & ovan_triangeln
    return int(godkanda.sum())


def rakna_w2(X1, X2):
    """Wasserstein-avstånd (W2) mellan två moln av celler."""
    C = cdist(X1, X2, metric="sqeuclidean")
    a = np.ones(len(X1), dtype=np.float64) / len(X1)
    b = np.ones(len(X2), dtype=np.float64) / len(X2)
    G = ot.emd(a, b, C)
    return float(np.sqrt((G * C).sum()))


N_SLUMP = 200      # antal slumpsimuleringar för genparen
N_W2 = 30          # antal dragningar för avståndet

from scipy.stats import mannwhitneyu   # statistiskt test för avståndet

pa_alla = (adata.X > 0).tocsr()   # 1/0: genen på i cellen? (samma städade data som CELL 5)
sjuk_mask = (adata.obs["status"] == SJUK).to_numpy()

# ---- A. Slumptest för AND-gates ----
print("\nKONTROLLTEST")
print("-" * 64)
riktiga_par = antal_godkanda_par(pa_alla, sjuk_mask)
rng_k = np.random.default_rng(RANDOM_STATE)
slump_par = []
t0 = time.time()
for _ in range(N_SLUMP):
    blandad = rng_k.permutation(sjuk_mask)    # samma antal sjuka, men slumpade celler
    slump_par.append(antal_godkanda_par(pa_alla, blandad))
slump_par = np.array(slump_par)
p_varde = (1 + int(np.sum(slump_par >= riktiga_par))) / (1 + N_SLUMP)
print(f"A) Genparen: riktiga data gav {riktiga_par} godkända par.")
print(f"   Slumpen gav i snitt {slump_par.mean():.2f} par (max {slump_par.max()}) "
      f"på {N_SLUMP} försök. p = {p_varde:.4f}  ({time.time() - t0:.0f} s)")

# ---- B. Avståndstest för W2 ----
# Lika många celler i båda fallen: hälften av de friska (m st) i varje grupp.
# Brusgolvet = avståndet mellan två friska halvor (kan vara olika personer).
m = len(frisk_idx) // 2
rng_w = np.random.default_rng(RANDOM_STATE)
w2_riktig, w2_kontroll = [], []
for _ in range(N_W2):
    f_bland = rng_w.permutation(frisk_idx)
    halva1, halva2 = f_bland[:m], f_bland[m:2 * m]
    sjuk_del = rng_w.choice(sjuk_idx, size=m, replace=False)
    w2_riktig.append(rakna_w2(pc[sjuk_del], pc[halva1]))
    w2_kontroll.append(rakna_w2(pc[halva2], pc[halva1]))
w2_riktig = np.array(w2_riktig)
w2_kontroll = np.array(w2_kontroll)
kvot = w2_riktig.mean() / w2_kontroll.mean()
# p = sannolikheten att skillnaden bara är slump, om inget skiljer grupperna.
p_w2 = float(mannwhitneyu(w2_riktig, w2_kontroll, alternative="greater").pvalue)
print(f"B) Avståndet: cancer mot frisk = {w2_riktig.mean():.2f} ± {w2_riktig.std():.2f}.")
print(f"   Frisk halva mot frisk halva (brusgolvet) = {w2_kontroll.mean():.2f} ± {w2_kontroll.std():.2f}.")
p_w2_text = "p < 0.001" if p_w2 < 0.001 else f"p = {p_w2:.3f}"
print(f"   Kvot: cancer–frisk är {kvot:.2f} gånger längre än brusgolvet. {p_w2_text}")

# ---- Samlad dom ----
# Två saker redovisas var för sig: hur STOR skillnaden är (kvoten) och om
# den är större än slumpen (p). Ett litet p-värde gör inte en liten skillnad stor.
genpar_ar_riktiga = (p_varde <= 0.01) and (riktiga_par > 0)
avstand_storre_an_slump = (p_w2 <= 0.01) and (kvot > 1.0)
print("-" * 64)
print(f"DOM 1: genparen (före donatorkoll) är {'INTE slump' if genpar_ar_riktiga else 'OSÄKRA'}"
      f" (p = {p_varde:.4f}).")
print(f"DOM 2: avståndet cancer–frisk är {'STÖRRE än brusgolvet' if avstand_storre_an_slump else 'OSÄKERT'}"
      f" ({kvot:.2f} gånger, {p_w2_text}) – "
      f"{'en tydlig skillnad' if kvot >= 1.5 else 'en måttlig skillnad'}. "
      "Brusgolvet är högt för att friska halvor kan vara olika personer.")


# =====================================================================
# CELL 11 – SÅ HÄR LÄSER DU RESULTATET (kort, på enkel svenska)
# =====================================================================
print("""
SÅ HÄR LÄSER DU RESULTATET
1. Kontrolltest A (genparen): står det "p = 0.0050" har slumpen aldrig
   gett lika många genpar på 200 försök. Det är det lägsta värdet som
   går att få med 200 försök. Då är genparen ett riktigt fynd, inte tur.
2. Kontrolltest B (avståndet): kvoten visar hur många gånger längre
   avståndet cancer–frisk är än avståndet mellan två friska halvor
   (brusgolvet). Ett litet p-värde betyder att skillnaden inte är slump.
   Men titta alltid på kvoten också: är den nära 1 är skillnaden liten.
   Brusgolvet är högt för att friska halvor kan vara olika personer.
3. Topp 5 AND-gates: två gener som är på samtidigt i cancerceller men
   nästan aldrig i friska celler. "Sämsta cancordonator" = lägsta andelen
   hos någon cancerpatient. "Värsta friskdonator" = högsta andelen hos
   någon frisk person. Låg siffra där är bra.
4. Kartan: blå punkter är friska celler, röda är cancerceller. Ligger de
   i olika moln är celltyperna olika.
5. Pilarna: varje pil visar den billigaste vägen för en cancercell mot
   friskt tillstånd (Optimal Transport). De är en riktning, inte ett
   läkemedel.
6. Kom ihåg: det här är kandidater. Inget är testat i labb än.
7. 1987 eller 41? I CELL 5 står "41 godkända par" – de har klarat
   donatorkollen. I kontrolltestet står 1987 – samma krav, men UTAN
   donatorkollen. 41 av de 1987 klarar alltså även donatorkollen.
8. Kontrolltestet blandar celler, inte personer. Det visar att signalen
   inte är cellbrus. Att den inte beror på vilka personer som ingår är
   donatorkollens jobb.
""")
