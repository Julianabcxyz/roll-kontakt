"""Build optional, fixed local 3D t-SNE views. Run from the repository root.

Use published samples only. Input order, barcodes and cell identifiers are not
exported. The RNA panel is a binary overlay, never an embedding input filter.
"""
import os

for env in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[env] = '3'

import csv
import gzip
import json
from pathlib import Path
import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from roll_kontakt_v04 import BCC, DATA, HUD_SHA, UT, las_hud, sha, urval
from matchade_v05 import FILES

SEED = 144236
CAP = {'KC': 320, 'alla': 240, 'bcc': None}
FEATURES = 1200
OUTPUT = Path('app/projection-data.js')


def table(name):
    with (UT / name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def subset(key, labels, patient, tissue):
    """Random, without replacement, with a cap in each sample."""
    random = np.random.default_rng(SEED)
    indices = {}
    for side in ('T', 'N'):
        for pid in sorted(set(patient[labels & (tissue == side)])):
            full = np.flatnonzero(labels & (patient == pid) & (tissue == side))
            n = min(CAP[key] or len(full), len(full))
            indices[side, str(pid)] = (full, random.choice(full, n, replace=False))
    return indices


def panel(key, indices, detected):
    """Verify every original sample/feature count before downsampling."""
    bcc = key == 'bcc'
    rows = [r for r in table('donatorer.csv' if bcc else 'GSE144236.csv')
            if bcc or r['Urval'] == key]
    genes = sorted({r[k] for r in rows for k in ['Gen_A', 'Gen_B']})
    if not 0 < len(genes) <= 30:
        raise ValueError('Gene mask exceeds supported format')
    checked = set()
    for row in rows:
        group = 'T' if row['Grupp'] in ('Tumor', 'BCC') else 'N'
        pair = (group, row['Donator' if bcc else 'Prov'])
        idx = indices[pair][0]
        count = (detected[row['Gen_A']][idx] & detected[row['Gen_B']][idx]).sum()
        if len(idx) != int(row['Celler']) or count != int(row['Bada']):
            raise ValueError((key, pair, row['Gen_A'], row['Gen_B']))
        checked.add(pair)
    if checked != set(indices):
        raise ValueError('Sample list differs from source')
    mask = sum(detected[name].astype(np.int32) << i for i, name in enumerate(genes))
    return genes, mask


def embed(key, indices, expression, detected):
    genes, mask = panel(key, indices, detected)
    n = sum(len(display) for _, display in indices.values())
    if len(expression) != n or not np.isfinite(expression).all():
        raise ValueError('Invalid expression matrix')
    print(key, n, 'cells. Computing PCA', flush=True)
    components = PCA(n_components=25, svd_solver='randomized', random_state=SEED).fit_transform(expression)
    # Exploratory labels only. Fit in PCA space, independently of the display
    # coordinates, sample identities, tissue labels and selected gene pair.
    labels = KMeans(n_clusters=7, n_init=10, random_state=SEED).fit_predict(components)
    if set(labels) != set(range(7)):
        raise ValueError('Expected seven nonempty clusters')
    points = TSNE(n_components=3, init='pca', random_state=SEED, perplexity=30,
                  max_iter=650, learning_rate='auto', angle=.65, n_jobs=2,
                  method='barnes_hut', verbose=1).fit_transform(components)
    if not np.isfinite(points).all() or np.linalg.matrix_rank(points) < 3:
        raise ValueError('Invalid coordinates')
    groups = {'T': {}, 'N': {}}
    clusters = {'T': {}, 'N': {}}
    offset = 0
    for (side, pid), (_, display) in indices.items():
        flat = []
        clusters[side][pid] = labels[offset:offset + len(display)].tolist()
        for i in display:
            flat.extend(round(float(c), 3) for c in points[offset])
            flat.append(int(mask[i]))
            offset += 1
        groups[side][pid] = flat
    return dict(method='t-SNE 3D', genes=genes, groups=groups, clusters=clusters, count=n,
                total=sum(len(complete) for complete, _ in indices.values()), cap=CAP[key])


def cscc():
    import heapq
    for name, expected in FILES.items():
        if sha(DATA / (name + '.gz')) != expected:
            raise ValueError('Unexpected file: ' + name)
    with gzip.open(DATA/'patient_metadata_new.gz', 'rt') as f:
        reader = csv.reader(f, delimiter='\t')
        next(reader)
        meta = {r[0]: r[3:7] for r in reader}
    with gzip.open(DATA/'cSCC_counts.gz') as f:
        ids = next(f).decode().strip().replace('"', '').split('\t')
        if len(ids) != len(meta) or set(ids) != meta.keys() or len(ids) != 48164:
            raise ValueError('Cell IDs differ')
        patient, tissue, cell, subtype = np.array([meta[i] for i in ids]).T
        for expected in ([i[1:] for i in patient], ['1' if t == 'Tumor' else '0' for t in tissue]):
            if next(f).decode().strip().split('\t')[1:] != expected:
                raise ValueError('Patient or tissue mismatch')
        groups = np.where(tissue == 'Tumor', 'T', 'N')
        kc = (cell == 'Epithelial') & (((tissue == 'Tumor') &
              (np.char.startswith(subtype, 'Tumor_KC_') | (subtype == 'TSK'))) |
              ((tissue == 'Normal') & np.char.startswith(subtype, 'Normal_KC_')))
        views = {'KC': subset('KC', kc, patient, groups),
                 'alla': subset('alla', np.ones_like(kc), patient, groups)}
        selected = {key: np.concatenate([v[1] for v in view.values()]) for key, view in views.items()}
        needed = {r[k] for r in table('GSE144236.csv') for k in ('Gen_A','Gen_B')}
        detected = {}
        # Two passes over the local file avoid materialising 48k × 20k counts.
        size = np.zeros(len(ids), dtype=np.float64)
        for line in f:
            symbol, data = line.split(b'\t', 1)
            name = symbol.strip(b'"').decode()
            x = np.fromstring(data, sep='\t', dtype=np.int32)
            if x.size != size.size or x.min() < 0:
                raise ValueError('Invalid RNA counts')
            if name in needed:
                if name in detected:
                    raise ValueError('Ambiguous gene ' + name)
                detected[name] = x > 0
            size += x
        if size.min() <= 0:
            raise ValueError('Empty library')
    print('Read counts. Ranking variable genes', flush=True)
    queues = {key: [] for key in views}
    scale = (10000 / size).astype(np.float32)
    with gzip.open(DATA/'cSCC_counts.gz') as f:
        for _ in range(3):
            next(f)
        for i, line in enumerate(f):
            x = np.fromstring(line.split(b'\t', 1)[1], sep='\t', dtype=np.int32)
            for key, cells in selected.items():
                values = np.log1p(x[cells].astype(np.float32) * scale[cells])
                if len(queues[key]) < FEATURES:
                    heapq.heappush(queues[key], (values.var(), i, values))
                else:
                    heapq.heappushpop(queues[key], (values.var(), i, values))
    for key, view in views.items():
        matrix = np.column_stack([v for _, _, v in sorted(queues[key], reverse=True)])
        yield key, embed(key, view, matrix, detected)


def bcc():
    path = DATA / 'cellxgene_hud_bcc.h5ad'
    if sha(path) != HUD_SHA:
        raise ValueError('BCC checksum differs')
    x, obs, ids, _ = las_hud(path)
    select = urval(obs, x)
    indices = subset('bcc', select, obs['donor_id'], np.where(obs['disease'] == BCC, 'T', 'N'))
    ids = list(ids)
    detected = {r['Gen_'+k]: x[:, ids.index(r['Ensembl_'+k])].toarray().ravel() > 0
                for r in table('alla_par.csv') for k in ('A', 'B')}
    cells = np.concatenate([v[1] for v in indices.values()])
    x = x[cells].astype(np.float32)
    x = x.multiply(10000 / np.asarray(x.sum(axis=1))).tocsr()
    x.data = np.log1p(x.data)
    variance = np.asarray(x.power(2).mean(axis=0)).ravel() - np.asarray(x.mean(axis=0)).ravel()**2
    matrix = x[:, np.argsort(variance)[-FEATURES:][::-1]].toarray()
    return embed('bcc', indices, matrix, detected)


def save(maps):
    serialized = json.dumps(maps, separators=(',', ':'), allow_nan=False)
    temporary = OUTPUT.with_suffix('.js.tmp')
    temporary.write_text('const cellMaps = ' + serialized + ';\n', encoding='utf8', newline='\n')
    temporary.replace(OUTPUT)
    print('Saved', list(maps), flush=True)


if __name__ == '__main__':
    maps = {}
    for key, projection in cscc():
        maps[key] = projection
    maps['bcc'] = bcc()
    save(maps)
