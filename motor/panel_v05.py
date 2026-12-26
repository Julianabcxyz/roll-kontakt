"""Kör samma filter som v0.4 på en bredare panel i en separat arbetsmapp."""
import csv
import gzip
import tarfile
import tempfile
from pathlib import Path
from roll_kontakt_v04 import UT, DATA, hamta, skriv
from extern_v04 import GEO, GEO_SHA, PROV, SCALP, SCALP_SHA, NORMAL_HF, las_studie
from extern_smartseq_v04 import SMART, SMART_SHA, smart_kontroll
from normalhud_v04 import normalhud


def panel():
    with (UT/'alla_par.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)

        def prepare(pairs):
            skriv(out/'membranpar.csv', ' '.join(rows[0]), [list(r.values()) for r in pairs])

        for url, sha, samples, field in [(GEO, GEO_SHA, PROV, 'genes'), (SCALP, SCALP_SHA, NORMAL_HF, 'features'), (SMART, SMART_SHA, None, None)]:
            series = url.split('/')[-3]
            archive = DATA/(series+'_RAW.tar')
            hamta(url, archive, sha, grans=400_000_000)
            common = None
            with tarfile.open(archive, 'r:') as t:
                for m in t:
                    if samples and not m.name.endswith('_'+field+'.tsv.gz'):
                        continue
                    with gzip.GzipFile(fileobj=t.extractfile(m)) as f:
                        if not samples:
                            next(f)
                        names = {line.split(b'\t', 1)[0].split(b'.')[0].decode().strip('"') for line in f}
                    common = names if common is None else common & names
            prefix = 'Ensembl_' if samples else 'Gen_'
            pairs = [r for r in rows if r[prefix+'A'] in common and r[prefix+'B'] in common]
            print(series, len(pairs), 'par', flush=True)
            prepare(pairs)
            if samples:
                las_studie(url, sha, samples, field, DATA, out)
            else:
                smart_kontroll(ut=out)
            (UT/('panel_'+series+'.csv')).write_bytes((out/('extern_'+series+'.csv')).read_bytes())
        prepare(rows)
        normalhud(ut=out, med_atlas=True)
        (UT/'panel_normalhud.csv').write_bytes((out/'normalhud_med_atlas.csv').read_bytes())


if __name__ == '__main__':
    panel()
