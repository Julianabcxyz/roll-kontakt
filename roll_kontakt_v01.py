# =====================================================================
#  ROLL & KONTEXT – Version 0.1 (Proof of Concept / "beviset")
#
#  Vad det här skriptet gör:
#   1. Installerar biblioteken som behövs.
#   2. Laddar ner ett öppet single-cell-dataset (friska + sjuka celler).
#   3. Ritar en 2D-karta (UMAP) där friska och sjuka celler har olika färg.
#   4. Letar "AND-gates" ("polis-logik"): två gener som är PÅ i sjuka
#      celler men AV i friska. Bara celler med BÅDA markörerna träffas.
#   5. Använder Optimal Transport (POT) för att räkna ut den kortaste
#      matematiska vägen som "knuffar" sjuka celler tillbaka till friskt
#      tillstånd, och ritar vägen som pilar.
#
#  Datakälla (helt gratis och öppen):
#   E-MTAB-5061, Segerstolpe et al. 2016 (Cell Metabolism).
#   Enkla celler från bukspottkörteln (öarna) från friska personer och
#   personer med typ 2-diabetes. Samma studie, samma metod = rättvist.
#   (Cancer är målet. Här använder vi diabetes som "bevis" eftersom
#    datasetet är litet, öppet och innehåller både friskt och sjukt.)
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
import gzip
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
from scipy import sparse
from scipy.spatial.distance import cdist

warnings.filterwarnings("ignore")
sc.settings.verbosity = 1                    # mindre prat i utskriften

# ---- Var datan sparas (i Colab: /content/rk_data) ----
DATA_DIR = "rk_data"
os.makedirs(DATA_DIR, exist_ok=True)

# ---- Länkar till den öppna datan (EBI Single Cell Expression Atlas) ----
BAS_URL = "https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/sc_experiments/E-MTAB-5061"
FILER = {
    "counts.mtx.gz":      f"{BAS_URL}/E-MTAB-5061.aggregated_filtered_counts.mtx.gz",
    "genes.tsv":          f"{BAS_URL}/E-MTAB-5061.aggregated_filtered_counts.decorated.mtx_rows",
    "cells.tsv.gz":       f"{BAS_URL}/E-MTAB-5061.aggregated_filtered_counts.mtx_cols.gz",
    "metadata.tsv":       f"{BAS_URL}/E-MTAB-5061.cell_metadata.tsv",
}

# ---- Färger så kartan blir lätt att läsa ----
FARG_FRISK = "#2b7bba"     # blå = frisk cell
FARG_SJUK  = "#d94a3d"     # röd = sjuk cell

RANDOM_STATE = 42          # samma siffra = samma resultat varje körning
np.random.seed(RANDOM_STATE)


# =====================================================================
# CELL 3 – Hämta datan och bygg en tabell med celler x gener
# =====================================================================
def ladda_ner(url, filnamn):
    """Laddar ner en fil om den inte redan finns på disken."""
    sokvag = os.path.join(DATA_DIR, filnamn)
    if os.path.exists(sokvag) and os.path.getsize(sokvag) > 0:
        print(f"  [finns redan] {filnamn}")
        return sokvag
    print(f"  [laddar ner]  {filnamn} ...")
    begar = urllib.request.Request(url, headers={"User-Agent": "roll-kontakt/0.1"})
    with urllib.request.urlopen(begar, timeout=300) as svar, open(sokvag, "wb") as ut:
        while True:
            bit = svar.read(1024 * 1024)          # 1 MB i taget
            if not bit:
                break
            ut.write(bit)
    return sokvag


def las_mtx_gz(sokvag):
    """Läser en stor MatrixMarket-fil (.mtx.gz) snabbt med pandas.
    Returnerar en gles matris: gener (rader) x celler (kolumner)."""
    with gzip.open(sokvag, "rt") as f:
        f.readline()                                # rad 1: "%%MatrixMarket ..."
        n_gener, n_celler, _ = map(int, f.readline().split())   # rad 2: storlek

    # Filen är skriven som: gen-index, cell-index, värde
    gen_del, cell_del, val_del = [], [], []
    lasare = pd.read_csv(
        sokvag, sep=" ", header=None, skiprows=2, comment="%",
        names=["gen", "cell", "varde"],
        chunksize=4_000_000,
    )
    for bit in lasare:
        gen_del.append(bit["gen"].to_numpy(dtype=np.int32) - 1)
        cell_del.append(bit["cell"].to_numpy(dtype=np.int32) - 1)
        val_del.append(bit["varde"].to_numpy(dtype=np.float32))

    rad = np.concatenate(gen_del)                  # gen-index (0-baserat)
    col = np.concatenate(cell_del)                 # cell-index (0-baserat)
    val = np.concatenate(val_del)
    matris = sparse.coo_matrix((val, (rad, col)), shape=(n_gener, n_celler)).tocsr()
    return matris


def hamta_dataset():
    """Laddar ner allt och returnerar ett AnnData-objekt (celler x gener)."""
    print("Hämtar data från EBI (öppen forskningsdata) ...")
    t0 = time.time()
    for filnamn, url in FILER.items():
        ladda_ner(url, filnamn)
    print(f"  Nedladdning klar på {time.time() - t0:.0f} s")

    # --- 1. Räknetabellen (antal RNA-molekyler per gen och cell) ---
    print("Läser räknetabellen (kan ta ~30-60 s) ...")
    t0 = time.time()
    counts = las_mtx_gz(os.path.join(DATA_DIR, "counts.mtx.gz"))   # gener x celler
    print(f"  Klar på {time.time() - t0:.0f} s. Form: {counts.shape[0]} gener x {counts.shape[1]} celler")

    # --- 2. Cellnamn och gennamn ---
    with gzip.open(os.path.join(DATA_DIR, "cells.tsv.gz"), "rt") as f:
        cell_ids = [rad.strip() for rad in f if rad.strip()]

    gener = pd.read_csv(os.path.join(DATA_DIR, "genes.tsv"), sep="\t", header=None,
                        names=["ensembl", "symbol"])
    gener["namn"] = gener["symbol"].fillna("").astype(str).str.strip()
    gener.loc[gener["namn"] == "", "namn"] = gener.loc[gener["namn"] == "", "ensembl"]
    gen_namn = gener["namn"].tolist()

    # --- 3. Metadata (vilka celler är friska och vilka är sjuka) ---
    meta = pd.read_csv(os.path.join(DATA_DIR, "metadata.tsv"), sep="\t", index_col=0)
    meta = meta.loc[:, ~meta.columns.duplicated()]     # filen har dubbletter av vissa kolumner

    # --- 4. Bygg AnnData: celler x gener ---
    adata = ad.AnnData(X=counts.T.tocsr())
    adata.obs_names = cell_ids
    adata.var_names = gen_namn
    adata.var_names_make_unique()

    # Koppla metadata till cellerna (matcha på cell-id)
    kolumner = [k for k in ["disease", "individual", "sex", "age",
                            "inferred_cell_type_-_authors_labels"] if k in meta.columns]
    adata.obs = adata.obs.join(meta[kolumner], how="left")

    # Behåll bara celler med känd sjukdomsstatus: frisk eller typ 2-diabetes
    adata = adata[adata.obs["disease"].isin(["normal", "type II diabetes mellitus"])].copy()

    # En tydlig etikett på svenska
    adata.obs["status"] = np.where(
        adata.obs["disease"] == "normal", "Frisk", "Sjuk (typ 2-diabetes)"
    ).astype(str)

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

# 3. Normalisera: varje cell får samma totala mängd RNA (10 000), så vi kan
#    jämföra celler med varandra.
sc.pp.normalize_total(adata, target_sum=1e4)
# 4. Log-transformera: gör att dubbla mängden RNA blir en lagom liten skillnad.
sc.pp.log1p(adata)

print(f"Efter städning: {adata.n_obs} celler och {adata.n_vars} gener.")
print(adata.obs["status"].value_counts().to_string())


# =====================================================================
# CELL 5 – "Polis-logiken": hitta AND-gates (två markörer, bara i sjuka)
# =====================================================================
# Idén: ett läkemedel ska bara träffa en cell som har BÅDE "rånarluva"
# och "pistol". Vi letar därför efter genpar (A, B) där:
#   - A och B är PÅ i många sjuka celler
#   - A och B är AV i nästan alla friska celler
#   - nästan ingen frisk cell har BÅDA på samtidigt (högst 1 %)
def hitta_and_gates(adata, min_sjuk=0.15, max_frisk=0.10, max_bada_frisk=0.01, topp=5):
    """Returnerar en tabell med de bästa genparen (AND-gates).

    Krav för ett genpar (A, B):
      * A och B är var för sig på i minst 15 % av de sjuka cellerna.
      * A och B är var för sig på i högst 10 % av de friska cellerna.
      * BÅDA är samtidigt på i högst 1 % av de friska cellerna (praktiskt taget av).
    Rankning: störst skillnad mellan sjuka och friska.
    """
    sjuk = (adata.obs["status"] == "Sjuk (typ 2-diabetes)").to_numpy()
    frisk = (adata.obs["status"] == "Frisk").to_numpy()
    n_sjuk, n_frisk = int(sjuk.sum()), int(frisk.sum())

    # 1/0-matris: är genen på (minst 1 molekyl) i cellen?
    pa = (adata.X > 0).tocsr()
    pa_sjuk = pa[sjuk]
    pa_frisk = pa[frisk]

    andel_sjuk = np.asarray(pa_sjuk.mean(axis=0)).ravel()     # andel sjuka celler med genen PÅ
    andel_frisk = np.asarray(pa_frisk.mean(axis=0)).ravel()   # andel friska celler med genen PÅ

    # Kandidatgener: på i många sjuka celler, av i de flesta friska.
    kandidater = np.where((andel_frisk <= max_frisk) & (andel_sjuk >= min_sjuk))[0]
    if len(kandidater) < 2:
        print("Hittade inga kandidatgener med dessa krav.")
        return pd.DataFrame()

    # Behåll de 80 starkaste kandidaterna (snabbar upp parsökningen).
    kandidater = kandidater[np.argsort(andel_sjuk[kandidater])[::-1]][:80]

    # Räkna hur många celler som har BÅDA generna på (A och B samtidigt).
    B_s = pa_sjuk[:, kandidater].astype(np.float32)
    B_f = pa_frisk[:, kandidater].astype(np.float32)
    co_sjuk = (B_s.T @ B_s).toarray()      # antal sjuka celler med båda
    co_frisk = (B_f.T @ B_f).toarray()     # antal friska celler med båda

    andel_bada_sjuk = co_sjuk / n_sjuk
    andel_bada_frisk = co_frisk / n_frisk

    namn = adata.var_names.to_numpy()[kandidater]
    rader = []
    for i in range(len(kandidater)):
        for j in range(i + 1, len(kandidater)):
            # Båda på i en rimlig andel sjuka celler, och nästan aldrig i frisk.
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

    # Sortera på störst skillnad mellan sjuka och friska celler.
    tabell["skillnad"] = tabell["sjuka_celler_bada_%"] - tabell["friska_celler_bada_%"]
    tabell = tabell.sort_values("skillnad", ascending=False).reset_index(drop=True)

    # Välj ut topp 5 par, men undvik att samma gen återkommer (vi vill ha
    # 5 olika förslag på "rånarluva + pistol").
    valda, anvanda_gener = [], set()
    for _, rad in tabell.iterrows():
        if rad["gen_A"] in anvanda_gener or rad["gen_B"] in anvanda_gener:
            continue
        valda.append(rad)
        anvanda_gener.update([rad["gen_A"], rad["gen_B"]])
        if len(valda) == topp:
            break

    print(f"Krav: varje gen på i >= {100*min_sjuk:.0f}% av sjuka celler och <= {100*max_frisk:.0f}% av friska.")
    print(f"Båda på samtidigt i <= {100*max_bada_frisk:.0f}% av friska celler.")
    print(f"Antal kandidatgener: {len(kandidater)}. Antal godkända genpar: {len(tabell)}.\n")
    return pd.DataFrame(valda).reset_index(drop=True)


and_gates = hitta_and_gates(adata)
print("TOPP 5 AND-GATES (genpar som är på i sjuka celler men nästan aldrig i friska):")
if and_gates.empty:
    print("  Inga genpar hittades.")
else:
    print(and_gates[["gen_A", "gen_B", "sjuka_celler_bada_%", "friska_celler_bada_%"]]
          .to_string(index=False))


# =====================================================================
# CELL 6 – Bygg 2D-kartan (UMAP)
# =====================================================================
adata_plot = adata.copy()

# Välj ut de 2000 gener som varierar mest mellan cellerna (snabbare + tydligare).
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
# CELL 7 – Rita kartan: frisk = blå, sjuk = röd
# =====================================================================
fig, ax = plt.subplots(figsize=(8, 7))
for etikett, farg in [("Frisk", FARG_FRISK), ("Sjuk (typ 2-diabetes)", FARG_SJUK)]:
    m = status == etikett
    ax.scatter(umap[m, 0], umap[m, 1], s=8, alpha=0.65, c=farg,
               label=f"{etikett}  (n={int(m.sum())})", linewidths=0)
ax.set_title("Roll & Kontakt v0.1 – cellkarta (UMAP)\nBlå = frisk, röd = sjuk", fontsize=13)
ax.set_xlabel("UMAP-riktning 1")
ax.set_ylabel("UMAP-riktning 2")
ax.legend(loc="best", frameon=True, markerscale=2.5, fontsize=10)
ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout()
plt.savefig("roll_kontakt_v01_karta.png", dpi=150)
plt.show()


# =====================================================================
# CELL 8 – Optimal Transport: knuffa sjuka celler mot friskt tillstånd
# =====================================================================
# Vi räknar i "tillståndsrummet" (PCA, 30 dimensioner) – där ligger varje
# cell på en plats som beskriver vilka gener som är på.
#
# Tanken: friska och sjuka celler är två moln av punkter. Optimal Transport
# hittar det billigaste sättet att flytta hela det sjuka molnet så att det
# blir det friska molnet. Varje sjuk cell får en "pil" till den plats dit
# den billigast kan flyttas. Det är vår matematiska behandlingsriktning.
sjuk_idx = np.where(status == "Sjuk (typ 2-diabetes)")[0]
frisk_idx = np.where(status == "Frisk")[0]

MAX_CELLER = 800                      # ta max 800 per grupp (snabbt och stabilt)
rng = np.random.default_rng(RANDOM_STATE)
val_sjuk = rng.choice(sjuk_idx, size=min(MAX_CELLER, len(sjuk_idx)), replace=False)
val_frisk = rng.choice(frisk_idx, size=min(MAX_CELLER, len(frisk_idx)), replace=False)

X_sjuk = pc[val_sjuk]                 # startpunkter (sjuka celler)
X_frisk = pc[val_frisk]               # målpunkter (friska celler)

# Kostnadsmatris: hur "dyrt" är det att flytta sjuk cell i till frisk cell j?
# (kvadratiskt avstånd i tillståndsrummet)
C = cdist(X_sjuk, X_frisk, metric="sqeuclidean")

# Hur mycket "vikt" (massa) har varje cell? Lika mycket för alla.
a = np.ones(len(val_sjuk), dtype=np.float64) / len(val_sjuk)
b = np.ones(len(val_frisk), dtype=np.float64) / len(val_frisk)

# Lös transportproblemet exakt med "earth mover's distance".
print("Räknar ut den optimala förflyttningen (Earth Mover's Distance) ...")
t0 = time.time()
G = ot.emd(a, b, C)                   # G[i, j] = hur mycket av sjuk cell i som går till frisk cell j

# Transportavståndet (Wasserstein-avstånd, W2): hur långt är det mellan
# det sjuka och det friska tillståndet i genomsnitt?
W2 = float(np.sqrt((G * C).sum()))
print(f"  Klar på {time.time() - t0:.1f} s.")
print(f"  Wasserstein-avstånd (W2), sjuka -> friska: {W2:.2f} (i PCA-rummet)")

# Var hamnar varje sjuk cell? = viktat medelvärde av de friska målcellerna.
# (barycentrisk projektion)
mal_pc = (G / G.sum(axis=1, keepdims=True)) @ X_frisk

# För kartan: översätt målpositionerna till UMAP-rummet med samma vikter.
mal_umap = (G / G.sum(axis=1, keepdims=True)) @ umap[val_frisk]
start_umap = umap[val_sjuk]

# Rita kartan med pilar för ett urval av sjuka celler (annars blir det soppa).
N_PILAR = 120
pil_idx = rng.choice(len(val_sjuk), size=min(N_PILAR, len(val_sjuk)), replace=False)

fig, ax = plt.subplots(figsize=(9, 8))
ax.scatter(umap[frisk_idx, 0], umap[frisk_idx, 1], s=7, c="#c9d6e3",
           alpha=0.55, linewidths=0, label="Frisk (mål)")
ax.scatter(umap[sjuk_idx, 0], umap[sjuk_idx, 1], s=7, c="#f0b7b0",
           alpha=0.55, linewidths=0, label="Sjuk (start)")

# Pilar: från sjuk cell till dit optimal transport vill flytta den.
for i in pil_idx:
    ax.annotate("", xy=(mal_umap[i, 0], mal_umap[i, 1]),
                xytext=(start_umap[i, 0], start_umap[i, 1]),
                arrowprops=dict(arrowstyle="-|>", color="#1b3a57", lw=0.9,
                                alpha=0.55, shrinkA=0, shrinkB=0))

ax.set_title("Optimal Transport: varje pil = billigaste vägen tillbaka mot friskt tillstånd\n"
             f"(Wasserstein-avstånd W2 = {W2:.2f}, {len(pil_idx)} av {len(val_sjuk)} sjuka celler visade)",
             fontsize=12)
ax.set_xlabel("UMAP-riktning 1")
ax.set_ylabel("UMAP-riktning 2")
ax.legend(loc="best", markerscale=2.5, fontsize=10)
ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout()
plt.savefig("roll_kontakt_v01_forflyttning.png", dpi=150)
plt.show()


# =====================================================================
# CELL 9 – Diagram över de 5 AND-gates + sammanfattning
# =====================================================================
if not and_gates.empty:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    y = np.arange(len(and_gates))
    etiketter = and_gates["gen_A"] + " + " + and_gates["gen_B"]
    ax.barh(y - 0.18, and_gates["sjuka_celler_bada_%"], height=0.36, color=FARG_SJUK,
            label="Sjuka celler med BÅDA generna på")
    ax.barh(y + 0.18, and_gates["friska_celler_bada_%"], height=0.36, color=FARG_FRISK,
            label="Friska celler med BÅDA generna på")
    ax.set_yticks(y)
    ax.set_yticklabels(etiketter, fontsize=11)
    ax.invert_yaxis()
    ax.set_xlabel("Andel celler (%)")
    ax.set_title("Topp 5 AND-gates: rånarluva + pistol, nästan bara i sjuka celler", fontsize=13)
    ax.legend(loc="lower right", fontsize=9)
    plt.tight_layout()
    plt.savefig("roll_kontakt_v01_and_gates.png", dpi=150)
    plt.show()

print("\n" + "=" * 64)
print("SAMMANFATTNING – Roll & Kontakt v0.1")
print("=" * 64)
print(f"Celler analyserade: {adata.n_obs} "
      f"({int((status == 'Frisk').sum())} friska, {int((status == 'Sjuk (typ 2-diabetes)').sum())} sjuka)")
print(f"And-gates (genpar som nästan bara är tända i sjuka celler): {len(and_gates)} st")
if not and_gates.empty:
    for _, rad in and_gates.iterrows():
        print(f"   {rad['gen_A']} + {rad['gen_B']}: "
              f"{rad['sjuka_celler_bada_%']:.1f}% av sjuka cellerna / "
              f"{rad['friska_celler_bada_%']:.2f}% av friska cellerna")
print(f"Optimal Transport: Wasserstein-avstånd W2 = {W2:.2f}")
print("Filer sparade: roll_kontakt_v01_karta.png, roll_kontakt_v01_forflyttning.png, ...")
print("=" * 64)
