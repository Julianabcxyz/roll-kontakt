import unittest
from app.build import HERE, build, payload, read


class TestData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.studies = build()

    def test_saved_data(self):
        self.assertEqual((HERE/'data.js').read_text(encoding='utf8'), payload())
        self.assertEqual(len(self.studies), 11)
        self.assertEqual(len({s['source'] for s in self.studies.values()}), 9)

    def test_paired(self):
        for key, n in [('KC', 7), ('alla', 10), ('BCC', 25), ('SCC', 10)]:
            g = self.studies[key]['groups']
            self.assertEqual(g['T'].keys(), g['N'].keys())
            self.assertEqual(len(g['T']), n)
            self.assertTrue(self.studies[key]['paired'])
            for side in g.values():
                for r in side.values():
                    self.assertEqual(len(r['v']), 30 if key in ['BCC','SCC'] else 39)
        self.assertFalse(self.studies['bcc']['paired'])
        self.assertIsNone(self.studies['BCC']['groups']['T']['V01']['n'])

    def test_counts(self):
        for key, expected in [('KC', [4883,13476]), ('alla', [26299,21865]), ('bcc', [2235,332])]:
            g = self.studies[key]['groups']
            self.assertEqual([sum(r['n'] for r in g[k].values()) for k in 'TN'], expected)
        p = self.studies['KC']['groups']
        self.assertEqual([p[k]['P1']['v']['EPCAM + CDH3'] for k in 'TN'], [63,10])
        for pair in read('alla_par'):
            name = pair['Gen_A']+' + '+pair['Gen_B']
            for side, column in [('T','BCC_antal'),('N','Normal_antal')]:
                self.assertEqual(sum(r['v'][name] for r in self.studies['bcc']['groups'][side].values()), int(pair[column]))

    def test_external_panel(self):
        for key in ['GSE141526','GSE193269','GSE254918','normalhud_med_atlas']:
            for r in read(key if key.startswith('normal') else 'extern_'+key):
                g = self.studies[r.get('Studie',key)]['groups']
                sample = g['T' if r.get('Grupp')=='BCC' else 'N'][r.get('Prov') or r['Donator']]
                self.assertEqual(sample['n'], int(r['Celler']))
                self.assertEqual(sample['v'][r['Gen_A']+' + '+r['Gen_B']], int(r['Bada']))
