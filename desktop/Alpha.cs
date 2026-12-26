using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace RollKontakt
{
    internal sealed class AlphaRow
    {
        public string Id;
        public double A, B, Without;
        public int? CountA, CellsA, CountB, CellsB;
        public double Delta
        {
            get
            {
                if (!CountA.HasValue) return A - B;
                // Compute A minus B as a single fraction so opposite changes of
                // exactly one third cancel even when the percentages are recurring.
                decimal numerator = (decimal)CountA.Value * CellsB.Value - (decimal)CountB.Value * CellsA.Value;
                return (double)(100m * numerator / ((decimal)CellsA.Value * CellsB.Value));
            }
        }
    }

    // One difference per person. Cell counts affect the two percentages,
    // never the weight of that person in the median.
    internal sealed class AlphaResult
    {
        const string Header = "ID;Antal_A;Celler_A;Antal_B;Celler_B";
        public readonly List<AlphaRow> Rows = new List<AlphaRow>();
        public string Title, Source, Unit;
        public double Median, MinWithout, MaxWithout;
        public int HigherA, HigherB, Equal;
        public bool KeepsDirection;
        public string TypeA { get; private set; }
        public string TypeB { get; private set; }
        string selection, measure, description, valueUnit;

        private AlphaResult() { }

        public static AlphaResult FromView(ViewData view)
        {
            return ForGene(view,view==null ? null : view.Gene);
        }

        public static AlphaResult ForGene(ViewData view,string gene)
        {
            if (view == null || !view.Paired || view.Mode != "NT" || !view.Study.paired)
                throw new InvalidDataException("Välj parade prover från samma person i en studie som stöder detta.");
            if (String.IsNullOrEmpty(gene))
                throw new InvalidDataException("Välj en gen eller ett genpar i listan.");

            Study study = view.Study;
            var result = new AlphaResult {
                Title = gene + " · " + study.title, Source = study.source, Unit = study.DiffUnit,
                selection = study.title, measure = gene, description = study.note,
                valueUnit = study.Units, TypeA = study.Tissue('N'), TypeB = study.Tissue('T')
            };
            foreach (var pair in view.Matrix.GroupBy(r => r.Id, StringComparer.Ordinal))
            {
                var a = pair.FirstOrDefault(r => r.Slot == "A" && r.Side == "N");
                var b = pair.FirstOrDefault(r => r.Slot == "B" && r.Side == "T");
                if (String.IsNullOrWhiteSpace(pair.Key) || pair.Count() != 2 || a == null || b == null)
                    throw new InvalidDataException("Varje person måste ha exakt ett kontrollprov A och ett tumörprov B.");
                if (!a.Sample.v.ContainsKey(gene) || !b.Sample.v.ContainsKey(gene))
                    throw new InvalidDataException("Det valda måttet saknas i minst ett prov.");
                if (study.bulk)
                    result.Rows.Add(new AlphaRow { Id = pair.Key, A = a.Raw(gene), B = b.Raw(gene) });
                else
                    result.AddCounts(pair.Key, a.Raw(gene), a.N ?? 0, b.Raw(gene), b.N ?? 0, pair.Key);
            }
            return result.Summarize();
        }

        public static AlphaResult FromCsv(string csv)
        {
            var result = new AlphaResult {
                Title = "Eget mått · Parade prover", Source = "Lokal CSV", Unit = "pe",
                selection = "Parade prover", measure = "Eget mått", valueUnit = "Andel (%)",
                description = "Samma mått för A och B. Användaren ansvarar för parning och jämförbarhet.",
                TypeA = "A", TypeB = "B"
            };
            var ids = new HashSet<string>(StringComparer.Ordinal);
            using (var reader = new StringReader(csv ?? ""))
            {
                if ((reader.ReadLine() ?? "").TrimStart('\uFEFF') != Header)
                    throw new InvalidDataException("Första raden ska vara exakt " + Header);
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (ids.Count >= 2000) throw new InvalidDataException("CSV-filen får innehålla högst 2 000 personer.");
                    string location = "Rad " + (ids.Count + 2);
                    string[] fields = line.Split(';');
                    if (fields.Length != 5)
                        throw new InvalidDataException(location + " måste innehålla exakt fem fält separerade med semikolon.");
                    string id = fields[0];
                    if (!Regex.IsMatch(id, @"\AP[1-9][0-9]*\z"))
                        throw new InvalidDataException(location + " behöver en anonym kod som P1 eller P2, utan inledande nollor.");
                    if (!ids.Add(id)) throw new InvalidDataException(location + " har en kod som redan finns. Använd en rad per person.");
                    int[] values = new int[4];
                    for (int i = 0; i < values.Length; i++)
                    {
                        string field = fields[i + 1];
                        if (field.Any(c => c < '0' || c > '9') ||
                            !Int32.TryParse(field, NumberStyles.None, CultureInfo.InvariantCulture, out values[i]))
                            throw new InvalidDataException(location + ", kolumn " + (i + 2) + " kräver ett heltal mellan 0 och 2 147 483 647.");
                    }
                    result.AddCounts(id, values[0], values[1], values[2], values[3], location);
                }
            }
            return result.Summarize();
        }

        void AddCounts(string id, double a, int nA, double b, int nB, string location)
        {
            if (nA < 1 || nB < 1)
                throw new InvalidDataException(location + " måste ha minst en cell i varje prov.");
            if (a < 0 || a > nA || a != Math.Truncate(a) || b < 0 || b > nB || b != Math.Truncate(b))
                throw new InvalidDataException(location + " kräver heltal från noll upp till antalet celler i respektive prov.");
            Rows.Add(new AlphaRow {
                Id = id, A = 100.0 * a / nA, B = 100.0 * b / nB,
                CountA = (int)a, CellsA = nA, CountB = (int)b, CellsB = nB
            });
        }

        // Select the central one or two sorted values, stepping over the omitted
        // person's index. Sorting once keeps all leave-one-out medians O(n log n).
        static double Middle(AlphaRow[] sorted, int omit)
        {
            int n = sorted.Length - (omit < 0 ? 0 : 1);
            int lo = (n - 1) / 2, hi = n / 2;
            if (omit >= 0 && lo >= omit) lo++;
            if (omit >= 0 && hi >= omit) hi++;
            return (sorted[lo].Delta + sorted[hi].Delta) / 2;
        }

        AlphaResult Summarize()
        {
            if (Rows.Count < 3) throw new InvalidDataException("Det behövs minst tre personer med ett provpar var.");
            var sorted = Rows.OrderBy(r => r.Delta).ToArray();
            Median = Middle(sorted, -1);
            for (int i = 0; i < sorted.Length; i++)
            {
                AlphaRow row = sorted[i];
                row.Without = Middle(sorted, i);
                if (row.Delta > 0) HigherA++;
                else if (row.Delta < 0) HigherB++;
                else Equal++;
            }
            MinWithout = Rows.Min(r => r.Without);
            MaxWithout = Rows.Max(r => r.Without);
            KeepsDirection = (Median > 0 && MinWithout > 0) || (Median < 0 && MaxWithout < 0);
            return this;
        }

        public string Export()
        {
            var text = new StringBuilder();
            text.AppendLine(Formats.Csv("Version", "Källa", "Urval", "Mått", "Beskrivning", "ID", "Typ_A", "Typ_B",
                "Antal_A", "Celler_A", "Antal_B", "Celler_B", "A", "B", "Enhet_AB", "A_minus_B", "Enhet_skillnad",
                "Median_A_minus_B", "Median_utan_personen", "Antal_personer"));
            foreach (var row in Rows)
                text.AppendLine(Formats.Csv("v0.7-alpha", Source, selection, measure, description, row.Id, TypeA, TypeB,
                    row.CountA, row.CellsA, row.CountB, row.CellsB, Formats.Precise(row.A), Formats.Precise(row.B),
                    valueUnit, Formats.Precise(row.Delta), Unit, Formats.Precise(Median), Formats.Precise(row.Without), Rows.Count));
            return text.ToString();
        }
    }
}
