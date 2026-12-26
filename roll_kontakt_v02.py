# =====================================================================
#  ROLL & KONTEXT – Version 0.2 ("riktig cancer")
#
#  Skillnad mot v0.1:
#   * Datan är nu RIKTIG cancer: basalcellscancer i hud jämfört med
#     frisk hud, hämtad direkt från CZ CELLxGENE Discover.
#   * Vi jämför bara celler av SAMMA celltyp (hårfollikel-keratinocyter),
#     så att skillnader inte bara beror på att olika celltyper blandas.
#   * AND-gates ("polis-logik"), UMAP-karta och Optimal Transport med
#     pilar fungerar som i v0.1.
#
#  Vad det här skriptet gör:
#   1. Installerar biblioteken som behövs.
#   2. Laddar ner öppet cancerdata från CELLxGENE (en fil, en länk).
#   3. Ritar en 2D-karta (UMAP): frisk vävnad = blå, cancerceller = röda.
#   4. Letar 5 AND-gates: två gener som är på i cancerceller men nästan
#      aldrig i friska celler (bara celler med BÅDA träffas).
#   5. Räknar med Optimal Transport (POT) ut den billigaste vägen som
#      knuffar cancercellerna mot ett friskt tillstånd, och ritar pilar.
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
def hitta_and_gates(adata, min_sjuk=0.25, max_frisk=0.10, max_bada_frisk=0.01, topp=5):
    """Returnerar en tabell med de bästa genparen (AND-gates)."""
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
    kandidater = kandidater[np.argsort(andel_sjuk[kandidater])[::-1]][:80]

    # Räkna hur många celler som har BÅDA generna på (A och B samtidigt).
    B_s = pa_sjuk[:, kandidater].astype(np.float32)
    B_f = pa_frisk[:, kandidater].astype(np.float32)
    co_sjuk = (B_s.T @ B_s).toarray()      # antal cancerceller med båda
    co_frisk = (B_f.T @ B_f).toarray()     # antal friska celler med båda

    andel_bada_sjuk = co_sjuk / n_sjuk
    andel_bada_frisk = co_frisk / n_frisk

    namn = adata.var["symbol"].to_numpy()[kandidater]
    rader = []
    for i in range(len(kandidater)):
        for j in range(i + 1, len(kandidater)):
            # Båda på i en rimlig andel cancerceller, och nästan aldrig i frisk.
            if andel_bada_sjuk[i, j] >= 0.05 and andel_bada_frisk[i, j] <= max_bada_frisk:
                rader.append({
                    "gen_A": namn[i],
                    "gen_B": namn[j],
                    "sjuka_celler_bada_%": round(100 * andel_bada_sjuk[i, j], 1),
                    "friska_celler_bada_%": round(100 * andel_bada_frisk[i, j], 2),
                    "sjuka_celler_A_%": round(100 * andel_sjuk[kandidater[i]], 1),
                    "sjuka_celler_B_%": round(100 * andel_sjuk[kandidater[j]], 1),
                    "friska_celler_A_%": round(100 * andel_frisk[kandidater[i]], 1),
                    "friska_celler_B_%": round(100 * andel_frisk[kandidater[j]], 1),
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
    print(f"Antal kandidatgener: {len(kandidater)}. Antal godkända genpar: {len(tabell)}.\n")
    return pd.DataFrame(valda).reset_index(drop=True)


and_gates = hitta_and_gates(adata)
print("TOPP 5 AND-GATES (genpar som är på i cancerceller men nästan aldrig i friska):")
if and_gates.empty:
    print("  Inga genpar hittades.")
else:
    print(and_gates[["gen_A", "gen_B", "sjuka_celler_bada_%", "friska_celler_bada_%"]]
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
ax.set_title("Roll & Kontakt v0.2 – hudceller (UMAP)\nBlå = frisk, röd = basalcellscancer", fontsize=13)
ax.set_xlabel("UMAP-riktning 1")
ax.set_ylabel("UMAP-riktning 2")
ax.legend(loc="best", frameon=True, markerscale=2.5, fontsize=10)
ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout()
plt.savefig("roll_kontakt_v02_karta.png", dpi=150)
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
plt.savefig("roll_kontakt_v02_forflyttning.png", dpi=150)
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
    plt.savefig("roll_kontakt_v02_and_gates.png", dpi=150)
    plt.show()

print("\n" + "=" * 64)
print("SAMMANFATTNING – Roll & Kontakt v0.2 (basalcellscancer)")
print("=" * 64)
print(f"Celler analyserade: {adata.n_obs} "
      f"({int((status == FRISK).sum())} friska, {int((status == SJUK).sum())} cancerceller)")
print(f"AND-gates (genpar som nästan bara är tända i cancerceller): {len(and_gates)} st")
if not and_gates.empty:
    for _, rad in and_gates.iterrows():
        print(f"   {rad['gen_A']} + {rad['gen_B']}: "
              f"{rad['sjuka_celler_bada_%']:.1f}% av cancercellerna / "
              f"{rad['friska_celler_bada_%']:.2f}% av friska cellerna")
print(f"Optimal Transport: Wasserstein-avstånd W2 = {W2:.2f}")
print("Filer sparade: roll_kontakt_v02_karta.png, roll_kontakt_v02_forflyttning.png, ...")
print("=" * 64)
