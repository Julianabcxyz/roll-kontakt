using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

namespace RollKontakt
{
    // Console tests run against the same embedded payloads as the desktop EXE.
    internal static class DesktopTests
    {
        const string Pair = "EPCAM + CDH3";
        const string Header = "ID;Antal_A;Celler_A;Antal_B;Celler_B\n";
        static Catalog catalog;

        static void Check(bool ok, string message)
        {
            if (!ok) throw new Exception(message);
        }

        static void Near(double got, double expected, string label, double tolerance = 1e-9)
        {
            Check(Math.Abs(got-expected) <= tolerance, label + " expected " + expected + ", got " + got);
        }

        static void Reject<T>(Action action, string label) where T : Exception
        {
            try { action(); }
            catch (T) { return; }
            throw new Exception("Unexpectedly accepted " + label);
        }

        // Formats.Csv always quotes every field, including empty cells.
        static string[][] ExportRows(string text, int width, int count)
        {
            var lines = text.TrimEnd('\r','\n').Split('\n');
            Check(lines.Length == count+1, "Export row count");
            return lines.Select(line => {
                string value = line.TrimEnd('\r');
                Check(value.StartsWith("\"") && value.EndsWith("\""), "Unquoted CSV");
                var row = value.Substring(1,value.Length-2).Split(new[]{"\";\""}, StringSplitOptions.None);
                Check(row.Length == width, "Export column count");
                return row;
            }).ToArray();
        }

        static double Number(string field)
        {
            return Double.Parse(field, NumberStyles.Float, CultureInfo.GetCultureInfo("sv-SE"));
        }

        static void TestCatalog()
        {
            Check(catalog.Studies.Count == 11 && catalog.Studies.Values.Select(s=>s.source).Distinct().Count() == 9, "Study inventory");
            Check(catalog.Maps.Count == 3 && catalog.Maps["KC"].count == 4148 && catalog.Maps["alla"].count == 4789 &&
                catalog.Maps["bcc"].count == 2567 && !catalog.Maps.ContainsKey("BCC"), "Projection inventory or key case");
            foreach (var map in catalog.Maps.Values)
            {
                int rendered = 0;
                foreach (var side in map.groups)
                foreach (var sample in side.Value)
                {
                    int[] clusters = map.clusters[side.Key][sample.Key];
                    Check(sample.Value.Length == 4*clusters.Length && clusters.All(k=>k>=0 && k<7), "Projection rows");
                    rendered += clusters.Length;
                }
                Check(rendered == map.count, "Missing projection points");
            }
            int combinations = 0;
            foreach (var entry in catalog.Studies)
            foreach (string mode in new[]{"NT", "TT", "NN"})
            {
                Study study = entry.Value;
                if (!study.Allows(mode)) continue;
                combinations++;
                var left = study.groups[mode[0].ToString()];
                var right = study.groups[mode[1].ToString()];
                bool paired = study.paired && mode == "NT";
                string a = left.Keys.First(), b = paired ? a : right.Keys.Last(id=>id!=a);
                var v = new ViewData(catalog,entry.Key,mode,a,b,paired,Pair,"",0);
                string label = entry.Key + " " + mode;
                Check(v.Genes.Count == left[a].v.Count && v.Current != null, label + " genes");
                Check(v.Matrix.Count == left.Count + (mode == "NT" ? right.Count : 0), label + " matrix");
                Check(v.Matrix.Single(r=>r.Active && r.Slot=="A").Sample == left[a] &&
                      v.Matrix.Single(r=>r.Active && r.Slot=="B").Sample == right[b], label + " sample selection");
                if (!paired) Reject<InvalidDataException>(()=>AlphaResult.FromView(v), label + " unpaired analysis");
                else Check(v.Matrix.GroupBy(r=>r.Id).All(g=>g.Count()==2 && g.First().Side=="N" && g.Last().Side=="T"), label + " pairing");
                var csv = ExportRows(v.Export(),16,v.Genes.Count);
                Check(csv[0][10] == "A_minus_B" && csv[0][15] == "Celler_B", label + " CSV header");
                for (int i=0; i<v.Genes.Count; i++)
                {
                    var row = v.Genes[i];
                    double x = left[a].v[row.Name], y = right[b].v[row.Name];
                    if (!study.bulk) { x = 100*x/left[a].n.Value; y = 100*y/right[b].n.Value; }
                    Near(row.A,x,label+" A"); Near(row.B,y,label+" B"); Near(row.Delta,x-y,label+" delta");
                    string[] cells = csv[i+1];
                    Check(cells[0] == study.source && cells[2] == a && cells[4] == b &&
                          cells[6] == (paired ? "Ja" : "Nej") && cells[7] == row.Name, label + " CSV identity/order");
                    Near(Number(cells[8]),x,"CSV A",1e-8); Near(Number(cells[9]),y,"CSV B",1e-8);
                    Near(Number(cells[10]),x-y,"CSV A-B",1e-8);
                    if (study.bulk) Check(cells.Skip(12).All(String.IsNullOrEmpty), label + " spurious cell counts");
                    else Check(Number(cells[12]) == left[a].v[row.Name] && Number(cells[13]) == left[a].n &&
                               Number(cells[14]) == right[b].v[row.Name] && Number(cells[15]) == right[b].n, label + " counts");
                }
            }
            Check(combinations == 25, "Study/mode count");
            Reject<ArgumentException>(()=>new ViewData(catalog,"KC","NT","P1","P2",true,Pair,"",0), "mismatched IDs");
            Reject<ArgumentException>(()=>new ViewData(catalog,"KC","TT","P1","P1",false,Pair,"",0), "same specimen twice");
            var different = new ViewData(catalog,"KC","NT","P1","P2",false,Pair,"",0);
            Reject<InvalidDataException>(()=>AlphaResult.FromView(different),"two unrelated people");
            var filtered = new ViewData(catalog,"KC","NT","P1","P1",true,Pair,"epcam+cdh3",1);
            Check(filtered.Genes.Count == 1 && filtered.Current.Name == Pair, "Filtered pair");
            ExportRows(filtered.Export(),16,1);
            filtered.Matrix.RemoveAt(0);
            Reject<InvalidDataException>(()=>AlphaResult.FromView(filtered), "incomplete pair");
        }

        static void TestPairs(string key, int people, int higherA, double median, double low, double high)
        {
            bool bulk = key == "BCC" || key == "SCC";
            string gene = bulk ? "ALCAM" : Pair;
            string id = catalog.Studies[key].groups["N"].Keys.First();
            var v = new ViewData(catalog,key,"NT",id,id,true,gene,"",0);
            var result = AlphaResult.FromView(v);
            Check(result.Rows.Count == people && result.Unit == (bulk ? "log₂" : "pe"), key + " population and units");
            Check(result.HigherA == higherA && result.HigherB == people-higherA && result.Equal == 0 && result.KeepsDirection, key + " direction");
            Near(result.Median,median,key + " median"); Near(result.MinWithout,low,key + " low"); Near(result.MaxWithout,high,key + " high");
            var csv = ExportRows(result.Export(),20,people);
            Check(csv[0][18] == "Median_utan_personen", "Sensitivity export header");
            foreach (var person in result.Rows)
            {
                // Independent reference: remove each ID and sort the remaining values from scratch.
                var rest = result.Rows.Where(r=>r.Id!=person.Id).Select(r=>r.A-r.B).OrderBy(x=>x).ToArray();
                Near(person.Without,(rest[(people-2)/2]+rest[(people-1)/2])/2,key + " excluding " + person.Id);
                var cells = csv.Skip(1).Single(r=>r[5] == person.Id);
                Check(cells[1] == v.Study.source && cells[3] == gene && cells[6] == (bulk ? "Intilliggande" : "Normal hud") &&
                      cells[7] == "Tumör" && cells[16] == result.Unit && Number(cells[19]) == people, "Alpha metadata");
                if (bulk) Check(cells.Skip(8).Take(4).All(String.IsNullOrEmpty), "Tissue counts");
                Near(Number(cells[12]),person.A,"Alpha A",1e-8); Near(Number(cells[13]),person.B,"Alpha B",1e-8);
                Near(Number(cells[15]),person.A-person.B,"Alpha A-B",1e-8);
                Near(Number(cells[17]),median,"Alpha median",1e-8); Near(Number(cells[18]),person.Without,"Alpha omission",1e-8);
            }
            if (key == "BCC")
            {
                var sample = result.Rows.Single(r=>r.Id == "V01");
                Near(sample.A,5.546440578,"V01 adjacent"); Near(sample.B,9.491000955,"V01 tumour");
            }
            if (key != "KC") return;
            // Fixed reference counts in resultat_v04/GSE144236.csv, including both denominators.
            const string raw = "P1;10;751;63;1064\nP2;31;2305;41;640\nP5;5;710;5;40\nP6;28;3513;46;729\n" +
                               "P7;32;1617;86;1012\nP9;44;3429;74;268\nP10;64;1151;115;1130";
            var imported = AlphaResult.FromCsv("\uFEFF" + Header + raw);
            foreach (string line in raw.Split('\n'))
            {
                string[] fields = line.Split(';');
                var person = result.Rows.Single(row=>row.Id==fields[0]);
                Near(person.A,100*Number(fields[1])/Number(fields[2]),person.Id+" normal");
                Near(person.B,100*Number(fields[3])/Number(fields[4]),person.Id+" tumour");
                Near(imported.Rows.Single(row=>row.Id==person.Id).Without,person.Without,"CSV vs embedded "+person.Id);
            }
        }

        static void TestCsv()
        {
            const string two = Header + "P1;8;10;0;10\nP2;2;10;0;10\n";
            var unstable = AlphaResult.FromCsv(two + "P3;0;10;1;10\nP4;0;10;2;10\n");
            Near(unstable.Median,5,"Even median"); Near(unstable.MinWithout,-10,"Omit higher value");
            Near(unstable.MaxWithout,20,"Omit lower value"); Check(!unstable.KeepsDirection,"Sign reversal");
            var ties = AlphaResult.FromCsv(Header + "P1;0;1;0;1\nP2;1;1;1;1\nP3;0;2;2;2");
            Check(ties.Equal == 2 && ties.Median == 0 && !ties.KeepsDirection, "Ties");
            var reachesZero = AlphaResult.FromCsv(Header + "P1;0;10;1;10\nP2;1;10;0;10\nP3;2;10;0;10");
            Check(reachesZero.Median == 10 && reachesZero.MinWithout == 0 && !reachesZero.KeepsDirection, "Touches zero");
            foreach (string invalid in new[]{"", Header, two, two.Replace("ID;","Sample;")+"P3;0;1;1;2", two+"P1;0;1;1;2",
                two+"P03;0;1;1;2",two+"P0;0;1;1;2",two+"Name;0;1;1;2",two+"P3;1;2;1",two+"P3;1;2;1;2;5",
                two+"P3;2;1;1;2",two+"P3;0;1;3;2",two+"P3;0;0;1;2",two+"P3;1;1;0;0",two+"P3;0;1;-1;2",
                two+"P3;0.5;1;1;2",two+"P3;0;1;1;2147483648",two+"P3;;1;1;2"})
                Reject<InvalidDataException>(()=>AlphaResult.FromCsv(invalid),"invalid CSV");
            var csv = new StringBuilder(Header);
            for (int i=1; i<=2000; i++) csv.Append("P").Append(i).AppendLine(";1;2;0;1");
            Check(AlphaResult.FromCsv(csv.ToString()).Rows.Count == 2000,"Max population");
            Reject<InvalidDataException>(()=>AlphaResult.FromCsv(csv.AppendLine("P2001;1;2;0;1").ToString()),"over 2000 rows");
        }

        static int Main()
        {
            try
            {
                catalog = new Catalog();
                TestCatalog();
                TestPairs("KC",7,0,-5.5129741501,-6.0160122290,-5.2871608820);
                TestPairs("alla",10,1,-2.2192830146,-2.6492975212,-1.7892685081);
                TestPairs("BCC",25,2,-1.2227176030,-1.2733636840,-1.2060990780);
                TestPairs("SCC",10,10,.879232364,.803888189,.954576539);
                TestCsv();
                Console.WriteLine("Desktop OK: 11 views, 25 modes, 3 maps, 4 paired analyses, CSV imports and exports.");
                return 0;
            }
            catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
        }
    }
}
