using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

namespace RollKontakt
{
    internal sealed class Study
    {
        public string title {get;set;}
        public string source {get;set;}
        public string note {get;set;}
        public bool bulk {get;set;}
        public bool paired {get;set;}
        public Dictionary<string, Dictionary<string, Sample>> groups {get;set;}
        public bool Adjacent { get {return bulk || source == "GSE141526";} }
        public string Tissue(char side) { return side == 'T' ? "Tumör" : Adjacent ? "Intilliggande" : "Normal hud"; }
        public string Units { get {return bulk ? "log₂(CPM + 1)" : "Dubbelpositiva (%)";} }
        public string DiffUnit { get {return bulk ? "log₂" : "pe";} }
        public bool Allows(string mode)
        {
            string a = mode[0].ToString(), b = mode[1].ToString();
            return groups.ContainsKey(a) && groups.ContainsKey(b) && groups[a].Count > 0 && groups[b].Count >= (a==b ? 2 : 1);
        }
    }
    internal sealed class Sample
    {
        public int? n {get;set;}
        public Dictionary<string,double> v {get;set;}
        public double Value(string g) { return n.HasValue ? 100.0*v[g]/n.Value : v[g]; }
    }
    internal sealed class CellProjection
    {
        public string method {get;set;}
        public int count {get;set;}
        public int total {get;set;}
        public string[] genes {get;set;}
        public Dictionary<string,Dictionary<string,double[]>> groups {get;set;}
        public Dictionary<string,Dictionary<string,int[]>> clusters {get;set;}
    }
    internal sealed class Specimen
    {
        public string Id, Side, Slot;
        public bool Active;
        public Sample Sample;
        public int? N { get {return Sample.n;} }
        public double Value(string gene) {return Sample.Value(gene);}
        public double Raw(string gene) {return Sample.v[gene];}
    }
    internal sealed class GeneRow
    {
        public string Name;
        public double A,B;
        public double Delta {get {return A-B;}}
    }
    internal static class Formats
    {
        public static readonly CultureInfo Sv = CultureInfo.GetCultureInfo("sv-SE");
        public static string Num(double v) {return v.ToString("F2",Sv);}
        public static string Signed(double v) {return v.ToString("+0.00;-0.00;0.00",Sv);}
        public static string Precise(double v) {return v.ToString("F8",Sv);}
        public static string Count(int v) {return v.ToString("N0",Sv);}
        public static string Short(string id) {return System.Text.RegularExpressions.Regex.Replace(id,@"^GSM\d+_","");}
        public static string Csv(params object[] fields)
        {
            return String.Join(";",fields.Select(f=>"\""+Convert.ToString(f,Sv).Replace("\"","\"\"")+"\""));
        }
    }
    internal sealed class Catalog
    {
        public readonly Dictionary<string,Study> Studies = Load<Study>("studies.js","const studies = ");
        public readonly Dictionary<string,CellProjection> Maps = Load<CellProjection>("maps.js","const cellMaps = ");
        static Dictionary<string,T> Load<T>(string name,string prefix)
        {
            using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            using(var reader=new StreamReader(stream,Encoding.UTF8))
            {
                string s=reader.ReadToEnd().Trim();
                if (!s.StartsWith(prefix,StringComparison.Ordinal) || !s.EndsWith(";")) throw new InvalidDataException(name);
                var js = new JavaScriptSerializer {MaxJsonLength=16000000};
                return js.Deserialize<Dictionary<string,T>>(s.Substring(prefix.Length,s.Length-prefix.Length-1));
            }
        }
    }
    internal sealed class ViewData
    {
        public string StudyKey, Gene, Mode, AId, BId;
        public Study Study;
        public CellProjection Map;
        public List<GeneRow> Genes;
        public List<Specimen> Matrix = new List<Specimen>();
        public bool Paired;
        public Color ColorA, ColorB;
        public double MatrixMax;
        public Sample A,B;
        public GeneRow Current {get {return Genes.Find(row=>row.Name==Gene);}}
        public string ValueText(double v) {return Formats.Num(v)+(Study.bulk ? "" : " %");}
        public ViewData(Catalog catalog,string key,string mode,string a,string b,bool pair,string gene,string query,int sort)
        {
            StudyKey=key; Study=catalog.Studies[key]; Mode=mode; AId=a; BId=b;
            catalog.Maps.TryGetValue(key,out Map);
            if (!Study.Allows(mode) || (pair && (!Study.paired || mode!="NT" || a!=b)) ||
                (!pair && a==b && (Study.paired || mode!="NT"))) throw new ArgumentException("Ogiltigt provpar");
            Paired=pair;
            string t0=mode[0].ToString(), t1=mode[1].ToString();
            A=Study.groups[t0][a]; B=Study.groups[t1][b];
            ColorA=mode=="TT" ? Color.FromArgb(145,58,23) : Study.Adjacent ? Color.FromArgb(8,123,136) : Color.FromArgb(37,99,235);
            ColorB=mode=="NN" ? (Study.Adjacent?Color.FromArgb(24,69,92):Color.FromArgb(23,63,126)) : Color.FromArgb(217,119,6);
            string filter=query.Replace(" ", "");
            var rows=A.v.Keys.Where(g=>g.Replace(" ","").IndexOf(filter,StringComparison.OrdinalIgnoreCase)>=0)
                       .Select(g=>new GeneRow{Name=g,A=A.Value(g),B=B.Value(g)});
            Genes=(sort==1 ? rows.OrderBy(r=>r.Name,StringComparer.Ordinal) : sort==2 ? rows.OrderByDescending(r=>r.A) :
                   sort==3 ? rows.OrderByDescending(r=>r.B) : rows.OrderByDescending(r=>Math.Abs(r.Delta))).ToList();
            Gene=Genes.Any(r=>r.Name==gene) ? gene : Genes.Count==0 ? null : Genes[0].Name;
            if (pair)
            {
                foreach(string id in Study.groups["N"].Keys)
                {
                    Add(id,"N","A",id==a); Add(id,"T","B",id==b);
                }
            }
            else foreach(string side in mode=="NT" ? new[]{"N","T"} : new[]{t0})
            {
                foreach(string id in Study.groups[side].Keys)
                {
                    bool isA=side==t0 && id==a, isB=side==t1 && id==b;
                    Add(id,side,mode=="NT" ? (side=="N" ? "A":"B") : isA?"A":isB?"B":"",isA||isB);
                }
            }
            MatrixMax=Math.Max(1,Math.Ceiling(Matrix.Max(r=>r.Sample.v.Keys.Max(g=>r.Value(g)))));
        }
        void Add(string id,string side,string slot,bool active)
        {
            Matrix.Add(new Specimen{Id=id,Side=side,Slot=slot,Active=active,Sample=Study.groups[side][id]});
        }
        public string Export()
        {
            var text = new StringBuilder();
            text.AppendLine(Formats.Csv("Studie","Urval","Prov_A","Typ_A","Prov_B","Typ_B","Parat","Gen","A","B","A_minus_B","Enhet","Antal_A","Celler_A","Antal_B","Celler_B"));
            foreach(var r in Genes)
                text.AppendLine(Formats.Csv(Study.source,Study.title,AId,Study.Tissue(Mode[0]),BId,Study.Tissue(Mode[1]),Paired?"Ja":"Nej",r.Name,
                  Formats.Precise(r.A),Formats.Precise(r.B),Formats.Precise(r.Delta),Study.bulk?"log2(CPM+1)":"% / differens i pe",
                  Study.bulk?"":A.v[r.Name].ToString(),A.n,Study.bulk?"":B.v[r.Name].ToString(),B.n));
            return text.ToString();
        }
    }
}
