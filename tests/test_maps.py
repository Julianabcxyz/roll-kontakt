"""Compare the bundled cell maps to the independent full-sample tables."""
import json
import math
import unittest

from app.build import HERE, build


class TestMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.studies = build()
        data = (HERE / 'projection-data.js').read_text(encoding='utf8')
        cls.maps = json.loads(data.removeprefix('const cellMaps = ').removesuffix(';\n'))

    def test_display_counts_and_clusters(self):
        expected = {'KC': (4148, 320), 'alla': (4789, 240), 'bcc': (2567, None)}
        self.assertEqual(self.maps.keys(), expected.keys())
        for key, view in self.maps.items():
            with self.subTest(key=key):
                self.assertEqual((view['count'], view['cap']), expected[key])
                self.assertEqual(view['method'], 't-SNE 3D')
                samples = self.studies[key]['groups']
                self.assertEqual(view['groups'].keys(), samples.keys())
                self.assertEqual(view['clusters'].keys(), samples.keys())
                clusters = set()
                displayed = total = 0
                for side, group in samples.items():
                    self.assertEqual(view['groups'][side].keys(), group.keys())
                    self.assertEqual(view['clusters'][side].keys(), group.keys())
                    for pid, row in group.items():
                        n = min(row['n'], view['cap'] or row['n'])
                        coords = view['groups'][side][pid]
                        labels = view['clusters'][side][pid]
                        self.assertEqual(len(coords), 4 * n)
                        self.assertTrue(all(map(math.isfinite, coords)))
                        self.assertEqual(len(labels), n)
                        self.assertTrue(all(type(i) is int for i in labels))
                        clusters.update(labels)
                        total += row['n']
                        displayed += n
                self.assertEqual(clusters, set(range(7)))
                self.assertEqual((displayed, total), (view['count'], view['total']))

    def test_gene_overlay_against_full_counts(self):
        for key, view in self.maps.items():
            genes = view['genes']
            self.assertEqual(len(genes), len(set(genes)))
            self.assertLessEqual(len(genes), 30)
            for side, samples in view['groups'].items():
                for pid, coords in samples.items():
                    with self.subTest(key=key, side=side, sample=pid):
                        masks = coords[3::4]
                        self.assertTrue(all(type(m) is int and 0 <= m < 2**len(genes) for m in masks))
                        row = self.studies[key]['groups'][side][pid]
                        for pair, full in row['v'].items():
                            bits = sum(1 << genes.index(g) for g in pair.split(' + '))
                            shown = sum(m & bits == bits for m in masks)
                            # For uncapped samples the two bounds force exact equality.
                            self.assertLessEqual(shown, full)
                            self.assertLessEqual(full - shown, row['n'] - len(masks))
