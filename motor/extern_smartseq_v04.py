"""GSE254918. Separat jämförelse av redan valda par med en annan mätmetod.
Kvalitetsgränser från Forsthuber m.fl., doi:10.1038/s41467-024-53908-9.
"""
import csv
import gzip
import tarfile
import numpy as np
import json
from roll_kontakt_v04 import DATA, UT, hamta, skriv

SMART = 'https://ftp.ncbi.nlm.nih.gov/geo/series/GSE254nnn/GSE254918/suppl/GSE254918_RAW.tar'
SMART_SHA = '8805c0efc9ef00325beafbfe357c6d9e14c1669f27dfdde0e2d2fa3a8f00b1bc'


def smart_kontroll(data=DATA, ut=UT):
    with (ut/'membranpar.csv').open(encoding='utf-8-sig') as f:
        par = [(p['Gen_A'],p['Gen_B']) for p in csv.DictReader(f)]
    if not par:
        print('Inga par att jämföra.')
        return []
    sok = {g for p in par for g in p}
    fil = data/'GSE254918_RAW.tar'
    info = hamta(SMART, fil, SMART_SHA, grans=50_000_000)
    rader, totalt = [], 0
    with tarfile.open(fil, 'r:') as arkiv:
        for medlem in arkiv.getmembers():
            prov = medlem.name.split('_')[1]
            with gzip.GzipFile(fileobj=arkiv.extractfile(medlem)) as f:
                n = len(next(f).split(b'\t'))
                antal = np.zeros(n, dtype=np.int32)
                summa = np.zeros(n, dtype=float)
                gener = {}
                for rad in f:
                    namn, text = rad.split(b'\t', 1)
                    g = namn.decode().strip('"')
                    tal = np.fromstring(text, sep='\t')
                    if len(tal) != n or not np.isfinite(tal).all() or np.any(tal < 0):
                        raise ValueError('Fel i matrisen för ' + prov)
                    summa += tal
                    antal += (tal > 0)
                    if g in sok:
                        if g in gener:
                            raise ValueError('Tvetydig gensymbol ' + g)
                        gener[g] = tal > 0
            val = (antal >= 400) & (summa >= 150_000) & (summa <= 8_000_000)
            kvar = int(val.sum())
            totalt += kvar
            if not prov.startswith(('Healthy','BCC')):
                continue  # Övriga prover används bara för att kontrollera totalt cellantal.
            if sok != gener.keys() or not kvar:
                raise ValueError('Ofullständig information i ' + prov)
            grupp = 'BCC' if prov.startswith('BCC') else 'normal'
            for a,b in par:
                t = int((val & gener[a] & gener[b]).sum())
                rader.append([prov,grupp,a,b,n,kvar,t,round(100*t/kvar,3)])
    info.update(efter_filter=totalt, artikel_efter_filter=4824)
    print(f'GSE254918 efter filtrering i hela studien: {totalt} celler. Artikeln anger 4 824.')
    if totalt != 4824:
        print('OBS! Filterresultatet avviker från artikeln. Kontrollera innan tolkning.')
    skriv(ut/'extern_GSE254918.csv','Prov Grupp Gen_A Gen_B Fore_filter Celler Bada Andel_pct',rader)
    (ut/'smartseq_kalla.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')
    print('Se extern_GSE254918.csv. Proverna togs och sorterades på olika sätt.')
    return rader


if __name__ == '__main__':
    smart_kontroll()

