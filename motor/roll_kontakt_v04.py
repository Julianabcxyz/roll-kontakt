"""Roll & Kontakt v0.4 | Kopiera hela filen till en Colab-cell eller kör med Python.

Öppen RNA-analys av vävnadsprover. HPA anger var protein har observerats i
andra celler. Ingen av analyserna mäter ytprotein i de här hudproverna.
Källor och licenser finns i RAPPORT_v04.md. MIT för koden.
"""
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from datetime import datetime, timezone
import csv
import hashlib
from http.client import HTTPException
import io
import json
import platform
import tempfile
import time
import zipfile

import h5py
import numpy as np
import scipy
from scipy.sparse import csr_matrix


DATA = Path('rk_data')
UT = Path('resultat_v04')
HUD = 'https://datasets.cellxgene.cziscience.com/0f8c8bcc-5554-4a92-bce4-de26b7285b63.h5ad'
HUD_SHA = '9e1ae6f56546d72fe57405f6f946b1c71dc61119756d5a5327df41a2310daf76'
HPA = 'https://www.proteinatlas.org/download/tsv/subcellular_location.tsv.zip'
HPA_26 = 'c126d09a3cb2963502095c358efab7b86ae3fc03675b443ad673c4c5a7d9bf52'
PM = 'plasma membrane'
NIVAER = ('Enhanced', 'Supported', 'Approved', 'Uncertain')
BCC = 'basal cell carcinoma'
NORMAL = 'normal'
TYP = 'hair follicular keratinocyte'
MIN_DONATOR = 20


def hamta(url, fil, kontroll=None, grans=120_000_000):
    """Cacha bara verifierade filer. En avbruten hämtning ersätter aldrig en hel fil."""
    fil.parent.mkdir(parents=True, exist_ok=True)
    if kontroll and fil.exists() and sha(fil) == kontroll:
        return {'sha256': kontroll, 'url': url}
    for forsok in range(3):
        tillfallig = None
        try:
            req = Request(url, headers={'User-Agent': 'Roll-Kontakt/0.4'})
            with urlopen(req, timeout=75) as svar, tempfile.NamedTemporaryFile(
                    dir=fil.parent, delete=False) as ut:
                tillfallig = Path(ut.name)
                while bit := svar.read(1024 * 1024):
                    if ut.tell() + len(bit) > grans:
                        raise ValueError('Oväntat stor fil från ' + url)
                    ut.write(bit)
                info = {'url': svar.url}
                if svar.headers.get('x-uniprot-release'):
                    info['version'] = svar.headers['x-uniprot-release']
                if svar.headers.get('Link'):
                    raise ValueError('Fler resultatsidor än väntat. Kontrollera datakällan.')
            info['sha256'] = sha(tillfallig)
            if kontroll and info['sha256'] != kontroll:
                raise OSError('Filens kontrollsumma avviker från referensen.')
            tillfallig.replace(fil)
            return info
        except (OSError, EOFError, HTTPException) as fel:
            if forsok == 2:
                raise OSError(f'Kunde inte hämta {fil.name}. Kontrollera internet. {fel}') from fel
            time.sleep(2 ** forsok)
        finally:
            if tillfallig is not None:
                tillfallig.unlink(missing_ok=True)


def sha(fil):
    h = hashlib.sha256()
    with fil.open('rb') as f:
        for bit in iter(lambda: f.read(1024 * 1024), b''):
            h.update(bit)
    return h.hexdigest()


def las_kolumn(grupp):
    if isinstance(grupp, h5py.Dataset):
        return grupp.asstr()[:]
    koder = grupp['codes'][:]
    if (koder < 0).any():
        raise ValueError('Saknad etikett i ' + grupp.name)
    return grupp['categories'].asstr()[:][koder]


def las_hud(fil):
    """Samma låsta H5AD som v0.3. Läs bara råvärden och de etiketter som behövs."""
    with h5py.File(fil) as f:
        obs = {n: las_kolumn(f['obs'][n]) for n in
               ('cell_type', 'disease', 'donor_id', 'sex', 'tissue', '05_subcelltypes')}
        ids = las_kolumn(f['raw/var/_index'])
        namn = las_kolumn(f['raw/var/feature_name'])
        g = f['raw/X']
        if g.attrs['encoding-type'] != 'csr_matrix' or len(set(ids)) != len(ids):
            raise ValueError('Oväntat matrisformat eller dubbla gen-id.')
        x = csr_matrix((g['data'][:], g['indices'][:], g['indptr'][:]), shape=g.attrs['shape'])
    # Normalisering och log1p i v0.3 bevarar testet RNA > 0 för icke-negativa tal.
    if not np.isfinite(x.data).all() or (x.data < 0).any():
        raise ValueError('Förväntade icke-negativa RNA-räkningar.')
    x.sum_duplicates()
    x.eliminate_zeros()
    return x, obs, ids, namn


def urval(obs, x):
    # Vinnande celltyp i v0.3 är låst. Byt aldrig tyst till alla celltyper.
    typ = obs['cell_type'] == TYP
    bcc = typ & (obs['disease'] == BCC)
    if set(obs['sex'][bcc]) != {'male'}:
        raise ValueError('Tumörgruppens kön avviker från referensen.')
    frisk = (typ & (obs['disease'] == NORMAL) & (obs['sex'] == 'male') &
             np.isin(obs['tissue'], np.unique(obs['tissue'][bcc])))
    return (bcc | frisk) & (x.getnnz(axis=1) >= 200)


def par_sok(pa, bcc, donator):
    """Återskapa hela v0.3-tabellen före topp fem. Alla gränser jämförs med heltal."""
    n, m = int(bcc.sum()), int((~bcc).sum())
    if min(n, m) == 0:
        raise ValueError('Båda grupperna måste ha celler.')
    s = np.asarray(pa[bcc].sum(axis=0)).ravel()
    f = np.asarray(pa[~bcc].sum(axis=0)).ravel()
    k = np.flatnonzero((s + f >= 3) & (4 * s >= n) & (10 * f <= m))
    # Vid lika antal används ursprunglig kolumnordning. Ingen delad plats 80 i denna fil.
    val = k[np.argsort(-s[k], kind='stable')[:80]]
    mat = pa[:, val].toarray().astype(np.int32)

    def bada(mask):
        a = mat[mask]
        return a.T @ a

    tum, normal = bada(bcc), bada(~bcc)
    ok = np.triu((20 * tum >= n) & (100 * normal <= m), 1)
    info = {'celler_BCC': n, 'celler_normal': m, 'gener_efter_filter': int((s+f >= 3).sum()),
            'kandidatgener': len(k), 'testade_gener': len(val), 'fore_donatorkoll': int(ok.sum())}
    for grupp, mask in [('BCC', bcc), ('normal', ~bcc)]:
        alla, antal = np.unique(donator[mask], return_counts=True)
        stora = alla[antal >= MIN_DONATOR]
        if not len(stora):
            raise ValueError('Ingen donator med minst 20 celler i ' + grupp)
        info['donatorer_' + grupp] = len(alla)
        info['kontrollerade_' + grupp] = len(stora)
        for d in stora:
            rad = mask & (donator == d)
            co = bada(rad)
            ok &= (10 * co >= rad.sum()) if grupp == 'BCC' else (20 * co <= rad.sum())
    par = [(int(val[i]), int(val[j]), int(tum[i,j]), int(normal[i,j])) for i,j in zip(*np.where(ok))]
    info['efter_donatorkoll'] = len(par)
    return sorted(par, key=lambda p: (p[3]*n - p[2]*m, p[0], p[1])), info


def platser(text):
    return {s.strip().casefold() for s in text.split(';') if s.strip()}


def las_hpa(fil):
    with zipfile.ZipFile(fil) as z:
        namn = 'subcellular_location.tsv'
        if z.getinfo(namn).file_size > 50_000_000:
            raise ValueError('Oväntat stor HPA-tabell.')
        data = z.read(namn)
    rader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')), delimiter='\t')
    krav = {'Gene', 'Gene name', 'Main location', 'Additional location', *NIVAER}
    if not krav.issubset(rader.fieldnames or []):
        raise ValueError('HPA har ändrat kolumner. Granska filen före analys.')
    atlas = {}
    for rad in rader:
        id_ = rad['Gene']
        if not id_ or id_ in atlas:
            raise ValueError('Tomt eller dubbelt Ensembl-id i HPA.')
        atlas[id_] = rad
    if not atlas or not any(pm_status(r)[0] == 'Ja' for r in atlas.values()):
        raise ValueError('Kontrollera HPA-filen. Inga plasmamembran finns i hela tabellen.')
    return atlas, hashlib.sha256(data).hexdigest()


def pm_status(rad):
    if rad is None:
        return 'Saknas', ''
    if not any(PM in platser(rad[k]) for k in ('Main location', 'Additional location')):
        return 'Ej angiven', ''
    # HPA:s övergripande Reliability kan gälla en helt annan plats.
    grad = [k for k in NIVAER if PM in platser(rad[k])]
    return 'Ja', '/'.join(grad) or 'Okänd'


def uniprot(gen_ids, mapp):
    """Extra kontroll av offentlig proteinannotering. Tom anteckning är inte ett nej."""
    if not gen_ids:
        return {}, {}
    fraga = '(organism_id:9606) AND (reviewed:true) AND (' + ' OR '.join(
        'xref:ensembl-' + g for g in sorted(gen_ids)) + ')'
    url = 'https://rest.uniprot.org/uniprotkb/search?' + urlencode({
        'query': fraga, 'format': 'json', 'size': 100,
        'fields': 'accession,gene_primary,xref_ensembl,ft_topo_dom,ft_transmem'})
    fil = mapp / 'uniprot_v04.json'
    info = hamta(url, fil, grans=5_000_000)
    svar = json.loads(fil.read_text(encoding='utf8'))
    poster = {}
    for rad in svar['results']:
        if 'reviewed (Swiss-Prot)' not in rad['entryType'] or 'unreviewed' in rad['entryType']:
            continue
        ids = {p['value'].split('.')[0] for x in rad['uniProtKBCrossReferences']
               if x['database'] == 'Ensembl' for p in x.get('properties', []) if p['key'] == 'GeneId'}
        typer = rad.get('features', [])
        tm = any(x['type'] == 'Transmembrane' for x in typer)
        ute = any(x['type'] == 'Topological domain' and x.get('description') == 'Extracellular'
                  for x in typer)
        for g in ids & gen_ids:
            poster.setdefault(g, []).append((rad['primaryAccession'], tm and ute))
    return {g: v[0] for g, v in poster.items() if len(v) == 1}, info


def skriv(fil, rubrik, rader):
    with fil.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(rubrik.split())
        w.writerows(rader)


def ihc_kontroll(dubbel, ids, namn, data):
    """Separata proteinfärgningar i normal vävnad. Ingen observation av dubbelfärgning."""
    if not dubbel:
        return [], {}
    fil = data/'normal_ihc_data.tsv.zip'
    info = hamta('https://www.proteinatlas.org/download/tsv/normal_ihc_data.tsv.zip', fil,
                 grans=30_000_000)
    sok = {ids[i] for a,b,_,_ in dubbel for i in (a,b)}
    lokaler = {g:{} for g in sok}
    with zipfile.ZipFile(fil) as z:
        ark = 'normal_ihc_data.tsv'
        if z.getinfo(ark).file_size > 200_000_000:
            raise ValueError('Oväntat stor fil för normal vävnad.')
        with io.TextIOWrapper(z.open(ark),encoding='utf-8-sig') as f:
            reader = csv.DictReader(f,delimiter='\t')
            krav = {'Gene','Tissue','IHC tissue name','Cell type','Level','Reliability'}
            if not krav.issubset(reader.fieldnames or []):
                raise ValueError('Ändrade kolumner för HPA:s vävnadsdata.')
            for r in reader:
                if r['Gene'] not in sok:
                    continue
                grupp = (r['Tissue'], r['IHC tissue name'], r['Cell type'])
                tab = lokaler[r['Gene']]
                if grupp in tab:
                    raise ValueError('Tvetydig HPA-rad för vävnad.')
                tab[grupp] = (r['Level'],r['Reliability'])
    rader = []
    for a,b,_,_ in dubbel:
        t1,t2 = lokaler[ids[a]], lokaler[ids[b]]
        for k in sorted(t1.keys() | t2.keys()):
            v1 = t1.get(k,('Saknas',''))
            v2 = t2.get(k,('Saknas',''))
            positiva = {'High','Medium','Low'}
            kod = 'Okänt' if k not in t1 or k not in t2 else 'Ej båda'
            if v1[0] in positiva and v2[0] in positiva:
                kod = 'Ja'
            rader.append([namn[a],namn[b],*k,*v1,*v2,kod])
    return rader,info


def kor(data=DATA, ut=UT):
    print('Roll & Kontakt v0.4 | Hämtar huddata och Human Protein Atlas ...', flush=True)
    hudfil, hpafil = data/'cellxgene_hud_bcc.h5ad', data/'hpa_v04.zip'
    logg = {'tid_UTC': datetime.now(timezone.utc).isoformat(), 'version': '0.4',
            'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
            'h5py': h5py.__version__, 'v03_git': '31a7256997dfa91f3424870ddff0c9979a5eeb8c'}
    logg['hud'] = hamta(HUD, hudfil, HUD_SHA)
    logg['HPA'] = hamta(HPA, hpafil, grans=10_000_000)
    hpa, kod = las_hpa(hpafil)
    logg['HPA'].update(tsv_sha256=kod, antal_gener=len(hpa), samma_som_26_0=kod == HPA_26)
    if kod != HPA_26:
        print('OBS! Ny HPA-fil jämfört med rapporten. Resultaten kan ha ändrats.')
    x, obs, ids, namn = las_hud(hudfil)
    val = urval(obs, x)
    pa = x[val] > 0
    bcc = obs['disease'][val] == BCC
    donator = obs['donor_id'][val]
    par, info = par_sok(pa, bcc, donator)
    logg['urval'] = info
    print(f"{info['celler_BCC']} celler från BCC-prover och {info['celler_normal']} från normal hud.")
    print(f"{info['fore_donatorkoll']} RNA-par före donatorkontroll, {len(par)} efter.")
    print(f"Minst 20 celler hos {info['kontrollerade_BCC']}/{info['donatorer_BCC']} BCC-donatorer "
          f"och {info['kontrollerade_normal']}/{info['donatorer_normal']} normaldonatorer.")
    gener = sorted({i for a,b,_,_ in par for i in (a,b)}, key=lambda i: namn[i])
    pm = {i: pm_status(hpa.get(ids[i])) for i in gener}
    dubbel = [p for p in par if pm[p[0]][0] == pm[p[1]][0] == 'Ja']
    dubbel_ids = {ids[i] for a,b,_,_ in dubbel for i in (a,b)}
    try:
        extra, logg['UniProt'] = uniprot(dubbel_ids, data)
    except (OSError, ValueError, KeyError, TypeError) as fel:
        print('UniProt kunde inte kontrolleras. HPA redovisas separat.', fel)
        extra, logg['UniProt'] = {}, {'fel': str(fel)}
    logg['antal_gener'] = len(gener)
    logg['saknas_i_HPA'] = [namn[i] for i in gener if pm[i][0] == 'Saknas']
    logg['antal_PM_gener'] = sum(pm[i][0] == 'Ja' for i in gener)
    logg['antal_PM_par'] = len(dubbel)
    ut.mkdir(parents=True, exist_ok=True)
    genrader = []
    for i in gener:
        g = ids[i]
        rad = hpa.get(g, {})
        acc, flagga = extra.get(g, ('', None))
        text = ('Ja' if flagga else 'Ej belagt') if acc else ('Okänt' if g in dubbel_ids else 'Ej granskat')
        genrader.append([namn[i], g, rad.get('Gene name',''), *pm[i], rad.get('Main location',''),
                         rad.get('Additional location',''), acc, text])
    skriv(ut/'gener.csv', 'Gen Ensembl HPA_namn Plasma_membrane HPA_grad Huvudplats Annan_plats UniProt TM_och_utsida', genrader)
    print(f"{len(gener) - len(logg['saknas_i_HPA'])}/{len(gener)} gener finns i HPA:s platstabell. "
          f"{len(dubbel)} par har Plasma membrane för båda.")
    print('\nGen A     Gen B      BCC RNA     Normal RNA   HPA A      HPA B      TM+utsida för båda')
    print('-' * 85)
    rader, pm_rader, per_donator = [], [], []
    for a,b,nt,nf in par:
        p1, p2 = 100*nt/info['celler_BCC'], 100*nf/info['celler_normal']
        bada = np.asarray(pa[:,a].multiply(pa[:,b]).toarray()).ravel()
        andelar = [[], []]
        for grupp, mask, plats in [('BCC', bcc, 0), ('normal', ~bcc, 1)]:
            for don in np.unique(donator[mask]):
                ix = mask & (donator == don)
                n, antal = int(ix.sum()), int(bada[ix].sum())
                if n >= MIN_DONATOR:
                    andelar[plats].append(100*antal/n)
                per_donator.append([namn[a],namn[b],grupp,don,n,antal,round(100*antal/n,3),
                                    'Ja' if n >= MIN_DONATOR else 'Nej'])
        status = 'Saknas' if 'Saknas' in (pm[a][0], pm[b][0]) else 'Ej båda'
        topologi = 'Ej granskat'
        if pm[a][0] == pm[b][0] == 'Ja':
            status = 'Ja'
            if not {ids[a],ids[b]} <= extra.keys():
                topologi = 'Okänt'
            else:
                topologi = 'Ja' if extra[ids[a]][1] and extra[ids[b]][1] else 'Ej belagt'
            print(f'{namn[a]:9} {namn[b]:9} {p1:7.2f} %     {p2:5.2f} %     '
                  f'{pm[a][1]:10} {pm[b][1]:10} {topologi}')
        rad = [namn[a],namn[b],ids[a],ids[b],nt,nf,round(p1,3),round(p2,3),
               round(min(andelar[0]),3),round(max(andelar[1]),3),*pm[a],*pm[b],status,topologi]
        rader.append(rad)
        if status == 'Ja':
            pm_rader.append(rad)
    if not pm_rader:
        print('Inga par med båda annoterade i HPA.')
    rubrik = ('Gen_A Gen_B Ensembl_A Ensembl_B BCC_antal Normal_antal BCC_pct Normal_pct '
              'Min_BCC_donator_pct Max_normal_donator_pct PM_A Grad_A PM_B Grad_B Bada_PM TM_och_utsida_bada')
    skriv(ut/'alla_par.csv', rubrik, rader)
    skriv(ut/'membranpar.csv', rubrik, pm_rader)
    skriv(ut/'donatorer.csv', 'Gen_A Gen_B Grupp Donator Celler Bada Andel_pct I_donatorkontroll', per_donator)
    try:
        ihc, logg['IHC'] = ihc_kontroll(dubbel, ids, namn, data)
        if ihc:
            print('\nNormal vävnad i HPA, separata färgningar av proteiner i samma celltyp:')
            for a,b,_,_ in dubbel:
                match = [r for r in ihc if r[:2] == [namn[a],namn[b]] and r[-1] != 'Okänt']
                antal = sum(r[-1] == 'Ja' for r in match)
                print(f'{namn[a]} + {namn[b]}: {antal} av {len(match)} jämförbara kategorier.')
            print('Samma kategori betyder inte att båda har setts på samma cell.')
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, csv.Error) as fel:
        print('Vävnadsdata kunde inte kontrolleras.',fel)
        ihc, logg['IHC'] = [], {'fel':str(fel)}
    skriv(ut/'normal_vavnad.csv','Gen_A Gen_B Vavnad IHC_namn Celltyp Niva_A Grad_A Niva_B Grad_B Bada_rapporterade',ihc)
    (ut/'korning.json').write_text(json.dumps(logg, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print('''
RNA = andel celler där båda generna kunde avläsas. BCC är en vävnadsetikett.
HPA A/B = stöd för platsen i andra celler. Saknade uppgifter är inga negativa bevis.
TM+utsida = UniProt anger både en membranpassage och en del på utsidan.
Ingen mätning här visar båda proteinerna på utsidan av samma hudcell.
v0.5: kontrollera samma RNA-par i nya, jämförbara hudprover per donator.
Se RAPPORT_v04.md för resultaten från fler studier av normal hud.''')
    print('Tabeller och källor finns i', ut.resolve())
    return logg


if __name__ == '__main__':
    kor()

