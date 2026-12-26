"""GSE125285. H├Ñll v├ñvnadens log2(CPM+1) ├Ñtskilt fr├Ñn cellandelar."""
import csv
import gzip
import math
import re
from collections import Counter
from roll_kontakt_v04 import DATA, UT, hamta, skriv

URL = 'https://ftp.ncbi.nlm.nih.gov/geo/series/GSE125nnn/GSE125285/suppl/GSE125285_S35_log2GE.txt.gz'
META = 'https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE125285&targ=gsm&form=text&view=brief'


def build():
    hamta(URL, DATA / 'bulk.gz', '6b4e2b80edbdc03a2c5b9d06a94beaf55933bbda2fa12ab4745e44ef17c29d80')
    hamta(META, DATA / 'bulk.txt', 'a9ef2883bd068a22fe245a39f22f7add2ad072d95258676ceb1bda144a3ca823')
    patients = {}
    for sample in (DATA / 'bulk.txt').read_text(encoding='utf8').split('^SAMPLE = ')[1:]:
        fields = dict(re.findall(r'!Sample_characteristics_ch1 = (.*?): (.*)', sample))
        patient = fields['patient id']
        cancer = {'Basal cell carcinoma (BCC)': 'BCC', 'Squamous cell carcinoma (SCC)': 'SCC'}[fields['disease state']]
        side = {'Normal adjacent tissue': 'N', 'Tumor': 'T'}[fields['tissue']]
        title = patient + '-' + side
        if '!Sample_title = ' + title + '\n' not in sample:
            raise ValueError('Provnamnet st├ñmmer inte med patient och v├ñvnad')
        pair = patients.setdefault((cancer, patient), {})
        if side in pair:
            raise ValueError('Dubblett')
        pair[side] = title + '1'
    if Counter(c for c, _ in patients) != {'BCC': 25, 'SCC': 10} or len({p for _, p in patients}) != 35:
        raise ValueError('Ov├ñntad f├Ârdelning')
    with (UT / 'alla_par.csv').open(encoding='utf-8-sig') as f:
        genes = {r[k] for r in csv.DictReader(f) for k in ['Gen_A', 'Gen_B']}
    out, seen = [], set()
    with gzip.open(DATA / 'bulk.gz', 'rt') as f:
        rows = csv.reader(f, delimiter='\t')
        cols = next(rows)[1:]
        if len(cols) != 70 or set(cols) != {s for pair in patients.values() for s in pair.values()}:
            raise ValueError('Fel kolumner')
        for symbol, *values in rows:
            gene = symbol.strip('/')
            if gene not in genes:
                continue
            if gene in seen or len(values) != 70 or not all(math.isfinite(float(v)) and float(v) >= 0 for v in values):
                raise ValueError(gene)
            seen.add(gene)
            for i, ((cancer, _), pair) in enumerate(sorted(patients.items()), 1):
                out.append([cancer, f'V{i:02}', gene, values[cols.index(pair['T'])], values[cols.index(pair['N'])]])
    print(len(out), 'rader. Saknas', genes - seen)
    skriv(UT / 'GSE125285.csv', 'Cancer Prov Gen Tumor Intill', out)


if __name__ == '__main__':
    build()
