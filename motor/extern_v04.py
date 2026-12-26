"""Fristående jämförelse med GSE141526 och GSE193269. Kör efter v0.4.
Alla celltyper blandade. Vävnad bredvid tumör är ingen frisk kontroll.
Läser öppna matriser utan att extrahera arkiv till disk. Ingen rå sekvensdata.
"""
import csv
import gzip
import tarfile
import json
import inspect
import numpy as np
from scipy.io import mmread
from scipy.sparse import csr_matrix
from roll_kontakt_v04 import DATA, UT, hamta, skriv

GEO = 'https://ftp.ncbi.nlm.nih.gov/geo/series/GSE141nnn/GSE141526/suppl/GSE141526_RAW.tar'
GEO_SHA = 'e19d86fa12a40dbff2e59bf2c4ab5795cc3d6311d5ac4379601fcd53df89269e'
PROV = {'GSM4205686_BCC2': 'BCC', 'GSM4205687_BCC3': 'BCC', 'GSM4205688_BCC8': 'BCC',
        'GSM4205689_BCC10': 'BCC', 'GSM4205690_ADWST10': 'intill', 'GSM4205691_ADWST11': 'intill'}


SCALP = 'https://ftp.ncbi.nlm.nih.gov/geo/series/GSE193nnn/GSE193269/suppl/GSE193269_RAW.tar'
SCALP_SHA = 'cfb2c1ac51686706dccfbbbdeb11bd7d98bcf5c8da846d61a9eff3554b2a7fa0'
NORMAL_HF = {f'GSM613843{i+3}_HF{i}': 'normal_harbotten' for i in range(1, 4)}


def las_studie(url, kontroll, prover, genfil, data, ut):
    with (ut/'membranpar.csv').open(encoding='utf-8-sig') as f:
        par = list(csv.DictReader(f))
    if not par:
        print('Inga par att jämföra.')
        return []
    serie = url.split('/')[-3]
    fil = data/(serie+'_RAW.tar')
    info = hamta(url, fil, kontroll, grans=400_000_000)
    rader = []
    print(serie, 'olika celltyper tillsammans. Inga nya par väljs ut.')
    with tarfile.open(fil, 'r:') as arkiv:
        for prov, grupp in prover.items():
            with gzip.GzipFile(fileobj=arkiv.extractfile(prov+'_'+genfil+'.tsv.gz')) as f:
                gener = [rad.decode().split('\t')[0].split('.')[0] for rad in f]
            with gzip.GzipFile(fileobj=arkiv.extractfile(prov+'_barcodes.tsv.gz')) as f:
                antal = sum(1 for _ in f)
            with gzip.GzipFile(fileobj=arkiv.extractfile(prov+'_matrix.mtx.gz')) as f:
                kwargs = {'spmatrix': True} if 'spmatrix' in inspect.signature(mmread).parameters else {}
                x = csr_matrix(mmread(f, **kwargs))
            if x.shape != (len(gener), antal) or (x.data < 0).any():
                raise ValueError('Oväntad RNA-matris i '+prov)
            x.sum_duplicates()
            x.eliminate_zeros()
            val = x.getnnz(axis=0) >= 200
            n = int(val.sum())
            if not n:
                raise ValueError('Inga celler kvar i '+prov)
            print(f'{prov} ({grupp}), {n} celler', flush=True)
            for p in par:
                a,b = p['Ensembl_A'],p['Ensembl_B']
                if gener.count(a) != 1 or gener.count(b) != 1:
                    raise ValueError('Saknat eller tvetydigt gen-id i '+prov)
                mask = x[[gener.index(a), gener.index(b)], :].toarray() > 0
                t = int((mask.all(axis=0) & val).sum())
                rader.append([prov,grupp,p['Gen_A'],p['Gen_B'],antal,n,t,round(100*t/n,3)])
            del x
    skriv(ut/f'extern_{serie}.csv','Prov Grupp Gen_A Gen_B Fore_filter Celler Bada Andel_pct',rader)
    (ut/f'{serie}_kalla.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')
    print(f'Prov för prov i extern_{serie}.csv. Annan cellblandning än i v0.3.')
    return rader


def geo_kontroll(data=DATA, ut=UT):
    return (las_studie(GEO, GEO_SHA, PROV, 'genes', data, ut),
            las_studie(SCALP, SCALP_SHA, NORMAL_HF, 'features', data, ut))


if __name__ == '__main__':
    geo_kontroll()

