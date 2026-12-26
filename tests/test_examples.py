"""Check the two reusable Windows CSV examples against the published study extract."""
import csv
from fractions import Fraction
from pathlib import Path
from statistics import median
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WindowsExamples(unittest.TestCase):
    def test_paired_counts_and_sensitivity(self):
        with (ROOT / 'resultat_v04/GSE144236.csv').open(encoding='utf-8-sig', newline='') as f:
            study = [row for row in csv.DictReader(f) if row['Urval'] == 'KC']
        for genes, expected in [('EPCAM-CDH3', (-5.51, -6.02, -5.29)),
                                ('BGN-DMD', (0.32, -0.12, 0.65))]:
            with self.subTest(genes=genes):
                reference = {(r['Prov'], r['Grupp']): [r['Bada'], r['Celler']] for r in study
                             if r['Gen_A'] + '-' + r['Gen_B'] == genes}
                with (ROOT / 'docs' / (genes + '.csv')).open(encoding='utf-8-sig', newline='') as f:
                    header, *rows = csv.reader(f, delimiter=';')
                self.assertEqual(header, ['ID', 'Antal_A', 'Celler_A', 'Antal_B', 'Celler_B'])
                self.assertEqual(len(rows), 7)
                self.assertEqual({r[0] for r in rows}, {person for person, _ in reference})
                differences = []
                for person, *counts in rows:
                    self.assertEqual(counts, reference[person, 'Normal'] + reference[person, 'Tumor'])
                    a, na, b, nb = map(int, counts)
                    differences.append(100 * (Fraction(a, na) - Fraction(b, nb)))
                omitted = [median(differences[:i] + differences[i+1:]) for i in range(len(rows))]
                results = median(differences), min(omitted), max(omitted)
                self.assertEqual(tuple(round(float(x), 2) for x in results), expected)
