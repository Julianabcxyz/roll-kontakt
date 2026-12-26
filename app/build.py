"""Generate offline payload. No network or third-party dependencies."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'resultat_v04'


def read(name):
    with (DATA / (name + '.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def build():
    studies = {}

    def add(key, title, source, note, paired=False, bulk=False):
        studies[key] = dict(title=title, source=source, note=note, paired=paired, bulk=bulk, groups={})

    def insert(key, side, pid, gene, value, n):
        group = studies[key]['groups'].setdefault(side, {})
        sample = group.setdefault(pid, {'n': n, 'v': {}})
        if gene in sample['v'] or n != sample['n'] or not (0 <= value <= (n or 100)):
            raise ValueError((key, pid, gene))
        sample['v'][gene] = value

    def cell(key, side, r):
        insert(key, side, r.get('Prov') or r['Donator'], r['Gen_A']+' + '+r['Gen_B'], int(r['Bada']), int(r['Celler']))

    add('KC', 'Skivepitelcancer · Keratinocyter', 'GSE144236', 'Studieklassade tumörkeratinocyter inklusive TSK jämförs med normala keratinocyter. Tre personer saknar detta urval.', True)
    add('alla', 'Skivepitelcancer · Alla celltyper', 'GSE144236', 'Alla celler i tumörprov respektive normal hud. Även immunceller och stödjeceller ingår.', True)
    for r in read('GSE144236'):
        cell(r['Urval'], 'T' if r['Grupp']=='Tumor' else 'N', r)
    add('bcc', 'Basalcellscancer · Hårfollikel', '10.1073/pnas.2313326120', 'Hårfollikelkeratinocyter från olika donatorer. De 41 paren valdes i samma data. Även små prover visas.')
    for r in read('donatorer'):
        cell('bcc', 'T' if r['Grupp']=='BCC' else 'N', r)
    for c, name in [('BCC', 'Basalcellscancer'), ('SCC', 'Skivepitelcancer')]:
        add(c, name + ' · Vävnad', 'GSE125285', 'RNA i hel vävnad, log₂(CPM + 1). Intilliggande normal vävnad kan vara påverkad av tumören. Här mäts en gen i taget.', True, True)
        for r in read('GSE125285'):
            if c == r['Cancer']:
                for side, field in [('T','Tumor'),('N','Intill')]:
                    insert(c, side, r['Prov'], r['Gen'], float(r[field]), None)
    for geo, name, note in [('GSE141526','Basalcellscancer · Intilliggande hud','Blandade celltyper. Intilliggande vävnad räknas inte som frisk hud. Ingen säker individkoppling används.'), ('GSE254918','Basalcellscancer · Smart-seq','Preliminärt. Hela studiens filter gav 5 047 celler mot artikelns 4 824. Romerska siffror visar inte att prover är parade.'), ('GSE193269','Normal hårbotten','Blandade celltyper. Endast normalprover.')]:
        add(geo, name, geo, note)
        for r in read('panel_'+geo):
            cell(geo, 'T' if r['Grupp']=='BCC' else 'N', r)
    normal = read('panel_normalhud')
    for r in normal:
        key = r['Studie']
        if key not in studies:
            add(key, 'Normal hud · '+{'10.1038/s41419-021-03724-6':'2021','10.1038/s41467-026-69587-7':'2026'}[key] if 's414' in key else 'Normal hud · Cell Reports', key, 'Hårfollikelkeratinocyter från vuxna. Proverna kan komma från olika kroppsdelar.')
        cell(key, 'N', r)
    for study in studies.values():
        g = study['groups']
        if study['paired'] and g['T'].keys() != g['N'].keys():
            raise ValueError(study['title'])
        if len({frozenset(row['v']) for group in g.values() for row in group.values()}) != 1:
            raise ValueError('Olika gener inom en studie')
    return studies


def payload():
    return 'const studies = ' + json.dumps(build(), ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c') + ';\n'


if __name__ == '__main__':
    (HERE / 'data.js').write_text(payload(), encoding='utf8', newline='\n')
