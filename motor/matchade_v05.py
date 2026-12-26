"""Ji et al. GSE144236. Endast aggregerade resultat sparas."""
import csv
import gzip
import numpy as np
from roll_kontakt_v04 import DATA, UT, hamta, skriv

BASE = 'https://ftp.ncbi.nlm.nih.gov/geo/series/GSE144nnn/GSE144236/suppl/GSE144236_'
FILES = {
    'patient_metadata_new': 'b06030bd816c4ff3f393eff4937249c8627ea3304b8d14890f5b1bbc423c0dba',
    'cSCC_counts': 'e5ff21733e13d5d2c8bc7468bb0c45afc537bd1470ee0b9be07f768aa8ec227a',
}


def build():
    for name, digest in FILES.items():
        hamta(BASE + name + '.txt.gz', DATA / (name + '.gz'), digest, grans=150_000_000)
    with (UT / 'alla_par.csv').open(encoding='utf-8-sig') as f:
        pairs = [(r['Gen_A'], r['Gen_B']) for r in csv.DictReader(f)]
    genes = {g for p in pairs for g in p}
    with gzip.open(DATA / 'patient_metadata_new.gz', 'rt') as f:
        reader = csv.reader(f, delimiter='\t')
        if next(reader)[2:6] != ['patient', 'tum.norm', 'level1_celltype', 'level2_celltype']:
            raise ValueError('├ändrat metadataformat')
        meta = {r[0]: r[3:7] for r in reader}
    values = {}
    with gzip.open(DATA / 'cSCC_counts.gz', 'rt') as f:
        ids = next(f).strip().replace('"', '').split('\t')
        if len(ids) != len(meta) or set(ids) != meta.keys() or len(ids) != 48164:
            raise ValueError('Cell-ID matchar inte')
        person, tissue, cell, subtype = np.array([meta[i] for i in ids]).T
        for expected in ([i[1:] for i in person], ['1' if t == 'Tumor' else '0' for t in tissue]):
            if next(f).strip().split('\t')[1:] != expected:
                raise ValueError('Fel patient eller v├ñvnad')
        for row in f:
            name, data = row.split('\t', 1)
            name = name.strip('"')
            if name not in genes:
                continue
            x = np.fromstring(data, sep='\t')
            if name in values or len(x) != len(ids) or not np.all(np.isfinite(x) & (x >= 0)):
                raise ValueError(name)
            values[name] = x > 0
    print('Saknade gener', genes - values.keys())
    out = []
    for patient in sorted(set(person), key=lambda i: int(i[1:])):
        for group in ['Tumor', 'Normal']:
            mask = (person == patient) & (tissue == group)
            kc = np.char.startswith(subtype, group + '_KC_')
            if group == 'Tumor':
                kc |= subtype == 'TSK'
            for layer, keep in [('alla', mask), ('KC', mask & kc & (cell == 'Epithelial'))]:
                n = int(keep.sum())
                print(patient, group, layer, n)
                for a, b in pairs:
                    if n and a in values and b in values:
                        out.append([patient, group, layer, a, b, n, int((keep & values[a] & values[b]).sum())])
    skriv(UT / 'GSE144236.csv', 'Prov Grupp Urval Gen_A Gen_B Celler Bada', out)


if __name__ == '__main__':
    build()
