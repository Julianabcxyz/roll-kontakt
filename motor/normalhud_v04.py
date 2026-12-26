"""Ytterligare normal hud med samma breda CELLxGENE-etikett hos vuxna.
Dessa prover jämförs separat. Kön, kroppsdel, metod och cellundertyper kan skilja.
"""
import csv
import json
import h5py
import numpy as np
from scipy.sparse import csr_matrix
from roll_kontakt_v04 import DATA, UT, TYP, NORMAL, hamta, las_kolumn, skriv

STUDIER = [
    ('10.1038/s41419-021-03724-6', 'b796f27e-e191-4f2d-b40c-e6ac58163b4e',
     '75eae05f-4f07-4518-a434-ea0a0d7ac616', '321aca1cbf380b9431f947f547a025e2eab1a88e7a93f6f01b6cb8195fc746d0'),
    ('10.1016/j.celrep.2018.09.006', 'f512b8b6-369d-4a85-a695-116e0806857f',
     '688f626d-bb26-40dd-8465-83022a5b2c5f', '4705061000bbccf64c0ddb2d3cb186337b0a46042b39e17dd18441d0c60972fe'),
]


def valda_celler(fil, idlista):
    with h5py.File(fil) as f:
        obs = f['obs']
        typ, status, alder, donator, plats = [las_kolumn(obs[n]) for n in
            ('cell_type','disease','development_stage','donor_id','tissue')]
        # Vuxenkategorier i just dessa filer, för att hålla åldersgruppen jämförbar.
        vuxen = np.isin(alder, ['adult stage','23-year-old stage','32-year-old stage','47-year-old stage'])
        val = (typ == TYP) & (status == NORMAL) & vuxen & obs['is_primary_data'][:]
        bas = f['raw'] if 'raw' in f else f
        gener = list(las_kolumn(bas['var/_index']))
        if not all(gener.count(g)==1 for g in idlista):
            raise ValueError('Saknat eller tvetydigt gen-id i ' + str(fil))
        x = bas['X']
        if x.attrs['encoding-type'] != 'csr_matrix':
            raise ValueError('Oväntat format.')
        # Läs i block och behåll endast de eftersökta kolumnerna för att spara minne.
        pek = x['indptr'][:]
        mat = np.zeros((len(val),len(idlista)),dtype=bool)
        djup = np.zeros(len(val),dtype=np.int32)
        idx = [gener.index(g) for g in idlista]
        for start in range(0,len(val),4096):
            slut = min(len(val),start+4096)
            if not val[start:slut].any():
                continue
            block = slice(pek[start],pek[slut])
            temp = csr_matrix((x['data'][block],x['indices'][block],pek[start:slut+1]-pek[start]),
                              shape=(slut-start,len(gener)))
            temp.sum_duplicates()
            temp.eliminate_zeros()
            djup[start:slut] = temp.getnnz(axis=1)
            val[start:slut] &= djup[start:slut]>=200
            mat[start:slut] = temp[:,idx].toarray()>0
    if not val.any():
        raise ValueError('Inget jämförbart underlag i ' + str(fil))
    return mat[val], donator[val], plats[val],djup[val]


def normalhud(data=DATA, ut=UT, med_atlas=False):
    with (ut/'membranpar.csv').open(encoding='utf-8-sig') as f:
        par = list(csv.DictReader(f))
    if not par:
        print('Inga par att jämföra.')
        return []
    idlista = sorted({p[k] for p in par for k in ('Ensembl_A','Ensembl_B')})
    rader, kallor = [], []
    studier = list(STUDIER)
    if med_atlas:
        studier.append(('10.1038/s41467-026-69587-7','b0ef440b-e303-4ad2-ada8-ce13336280ba',
                        'e046218f-6a66-46f9-a91c-7f26b4ee00c2',None))
    for doi,dataset,filid,kod in studier:
        fil = data/(dataset+'.h5ad')
        url = 'https://datasets.cellxgene.cziscience.com/'+filid+'.h5ad'
        if kod:
            info = hamta(url,fil,kod,grans=500_000_000)
            mat,donator,plats,djup = valda_celler(fil,idlista)
        else:
            # Läs delar av den stora filen i stället för att lagra 2,46 GB lokalt.
            import fsspec
            fs = fsspec.filesystem('https')
            with fs.open(url,'rb',block_size=2**22,cache_type='blockcache',size=2464545875) as strom:
                mat,donator,plats,djup = valda_celler(strom,idlista)
            info = {'url':url,'filstorlek':2464545875, 'lasning':'HTTP Range, delvis läst'}
        info.update(doi=doi,dataset=dataset,median_gener=float(np.median(djup)),
                    celler=len(mat),donatorer=len(set(donator)),
                    detekterade={g:int(mat[:,i].sum()) for i,g in enumerate(idlista)})
        kallor.append(info)
        for p in par:
            a = mat[:,idlista.index(p['Ensembl_A'])]
            b = mat[:,idlista.index(p['Ensembl_B'])]
            bada = a & b
            print(doi,p['Gen_A'],p['Gen_B'],int(bada.sum()),'av',len(mat),'celler från',len(set(donator)),'donatorer')
            for d in np.unique(donator):
                ix = donator==d
                n,t = int(ix.sum()),int(bada[ix].sum())
                rader.append([doi,p['Gen_A'],p['Gen_B'],d,','.join(np.unique(plats[ix])),n,t,round(100*t/n,3),
                              int(a[ix].sum()),int(b[ix].sum()),float(np.median(djup[ix]))])
    prefix = 'normalhud_med_atlas' if med_atlas else 'normalhud'
    skriv(ut/(prefix+'.csv'),'Studie Gen_A Gen_B Donator Plats Celler Bada Andel_pct A_antal B_antal Median_gener',rader)
    (ut/(prefix+'_kallor.json')).write_text(json.dumps(kallor,indent=2)+'\n',encoding='utf8')
    return rader


if __name__ == '__main__':
    import sys
    normalhud(med_atlas='--atlas' in sys.argv)

