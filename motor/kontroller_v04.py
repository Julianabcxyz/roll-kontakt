"""Beskrivande kontroller för Roll & Kontakt. Kör efter roll_kontakt_v04.py.
Inga hypotesprov. Genparen är valda i samma huddata som granskas här.
"""
import csv
from itertools import combinations, product
import numpy as np
from roll_kontakt_v04 import (DATA, UT, HUD_SHA, BCC, NORMAL, TYP, sha, las_hud,
                              urval, par_sok, skriv)


def las_par(ut):
    with (ut/'membranpar.csv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def byt_etiketter(pa, sjuk, don, plats, ut, stora=False):
    """Beskriv alla byten mellan hela donatorer från samma del av ansiktet.

    Vid stora=True behålls enbart donatorer med minst 20 celler. Bytena
    bevarar antal donatorer per plats och grupp men kan ändra antalet celler.
    """
    d, n = np.unique(don, return_counts=True)
    kvar = np.isin(don, d[n >= 20]) if stora else np.ones(len(don), dtype=bool)
    pa, sjuk, don, plats = pa[kvar], sjuk[kvar], don[kvar], plats[kvar]
    for person in np.unique(don):
        if len(set(plats[don == person])) != 1 or len(set(sjuk[don == person])) != 1:
            raise ValueError('Denna kontroll kräver en plats och en grupp per donator.')
    val = []
    for p in np.unique(plats):
        grupp = np.unique(don[plats == p])
        antal = len(set(don[(plats == p) & sjuk]))
        val.append(list(combinations(grupp, antal)))
    rader = []
    for nr, kombination in enumerate(product(*val), 1):
        if nr % 500 == 0:
            print(f'Kontrollerat {nr} fördelningar ...', flush=True)
        pos = sorted(d for block in kombination for d in block)
        mask = np.isin(don, pos)
        _, info = par_sok(pa, mask, don)
        rader.append([int(np.array_equal(mask, sjuk)), int(mask.sum()), int((~mask).sum()),
                      info['fore_donatorkoll'], info['efter_donatorkoll'], '|'.join(pos)])
    verklig, = [r for r in rader if r[0]]
    antal = sum(r[4] >= verklig[4] for r in rader)
    fil = 'donatorbyten_stora.csv' if stora else 'donatorbyten.csv'
    skriv(ut/fil,'Observerad BCC_celler Normal_celler Par_fore Par_efter BCC_donatorer',rader)
    print('Större prover.' if stora else 'Alla prover.', f'{verklig[4]} par med riktiga etiketter. '
          f'{antal}/{len(rader)} fördelningar gav minst lika många, inklusive den riktiga.')
    print('Detta gäller antalet RNA-par i gruppen. Det är inget bevis för ett enskilt par.')
    return rader


def kontroll(data=DATA, ut=UT):
    fil = data/'cellxgene_hud_bcc.h5ad'
    if sha(fil) != HUD_SHA:
        raise ValueError('Kör först roll_kontakt_v04.py med rätt hudfil.')
    x, obs, ids, namn = las_hud(fil)
    val = urval(obs, x)
    norm = obs['disease'] == NORMAL
    bcc = obs['disease'] == BCC
    pa = x > 0
    don = obs['donor_id']
    celler = x.getnnz(axis=1)
    utanfor = norm & ~val & (celler >= 200)
    if set(don[val & bcc]) & set(don[val & norm]):
        raise ValueError('Nya överlappande donatorer. Kontrollera analysen.')
    par = las_par(ut)
    index = {g:i for i,g in enumerate(ids)}
    nycklar = [(index[p['Ensembl_A']],index[p['Ensembl_B']]) for p in par]
    ref = [frozenset(k) for k in nycklar]
    tabell, detalj, fordelning, grans = [], [], [], []
    for villkor, mask in [('BCC', val & bcc), ('normal', val & norm)]:
        for d in np.unique(don[mask]):
            m = mask & (don == d)
            detalj.append([villkor, d, int(m.sum()), round(100*m.sum()/mask.sum(),3),
                           float(np.median(celler[m])), float(np.median(np.asarray(x[m].sum(axis=1)).ravel()))])
        for sub in np.unique(obs['05_subcelltypes'][val]):
            m = mask & (obs['05_subcelltypes'] == sub)
            fordelning.append([villkor,sub,int(m.sum()),round(100*m.sum()/mask.sum(),3),len(set(don[m]))])
    skriv(ut/'provstorlek.csv', 'Grupp Donator Celler Gruppandel_pct Median_gener Median_RNA', detalj)
    skriv(ut/'undertyper.csv', 'Grupp Undertyp Celler Gruppandel_pct Donatorer', fordelning)
    # Hela v0.3-sökningen upprepas, inklusive de 80 valda generna, men cellurvalet är låst.
    for d in np.unique(don[val]):
        m = val & (don != d)
        funna, info = par_sok(pa[m],bcc[m],don[m])
        ny = {frozenset((a,b)) for a,b,_,_ in funna}
        tabell.append([d,'BCC' if any(bcc[don==d]) else 'normal',int(sum(val & (don==d))),
                       info['efter_donatorkoll'], *[int(r in ny) for r in ref]])
    skriv(ut/'utelamna_ett_prov.csv', 'Utelamnat Grupp Borttagna_celler Antal_par ' +
          ' '.join(p['Gen_A']+'+'+p['Gen_B'] for p in par), tabell)
    print('Hela urvalet räknades om en gång per utelämnat prov.')
    for j,(i,k) in enumerate(nycklar):
        bada = pa[:,i].multiply(pa[:,k]).toarray().ravel()
        antal = sum(r[4+j] for r in tabell)
        print(f'{namn[i]} + {namn[k]} klarade urvalet i {antal}/{len(tabell)} omkörningar.')
        # De extra grupperna överlappar varandra. Detta är inga nya oberoende studier.
        grupper = [('ursprung','BCC',val & bcc),('ursprung','normal',val & norm),
                   ('annan_normal','samtliga',utanfor),
                   ('annan_normal','samma breda celltyp',utanfor & (obs['cell_type']==TYP)),
                   ('annan_normal','nya donatorer',utanfor & ~np.isin(don, don[val]))]
        for kol in ('tissue','cell_type','donor_id'):
            grupper += [('annan_normal_'+kol,g,utanfor & (obs[kol]==g)) for g in np.unique(obs[kol][utanfor])]
        for sub in np.unique(obs['05_subcelltypes'][val]):
            for grupp,ix in [('BCC',bcc),('normal',norm)]:
                grupper.append(('undertyp_'+grupp,sub,val & ix & (obs['05_subcelltypes']==sub)))
        for typ,g,m in grupper:
            n = int(m.sum())
            if not n:
                continue
            t = int(bada[m].sum())
            grans.append([namn[i],namn[k],typ,g,len(set(don[m])),n,t,round(100*t/n,3)])
            if typ == 'annan_normal' and g == 'samtliga':
                print(f'  Övrig normal hud i samma fil: {t}/{n} celler ({100*t/n:.2f} %).')
    skriv(ut/'andra_grupper.csv','Gen_A Gen_B Jamforelse Delgrupp Donatorer Celler Bada Andel_pct',grans)
    print('Skillnader i celltyp, mätmetod och prover kan påverka andelarna.')
    print('Omkörningarna överlappar och får inte tolkas som oberoende bekräftelser.')
    byt_etiketter(pa[val], bcc[val], don[val], obs['tissue'][val], ut, stora=True)
    byt_etiketter(pa[val], bcc[val], don[val], obs['tissue'][val], ut)
    return tabell,grans


if __name__ == '__main__':
    kontroll()

