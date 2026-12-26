using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed partial class Workbench
    {
        void ReportError(Exception e)
        {
            MessageBox.Show(this,e.Message,"Roll & Kontakt",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        }
        void SaveCsv(string name,string csv)
        {
            using(var dlg=new SaveFileDialog{Filter="CSV-fil (*.csv)|*.csv",FileName=name,DefaultExt="csv",AddExtension=true,OverwritePrompt=true})
            {
                if(dlg.ShowDialog(this)!=DialogResult.OK)return;
                try{File.WriteAllText(dlg.FileName,csv,new UTF8Encoding(true));}
                catch(Exception e){ReportError(e);}
            }
        }
        void SaveTemplate(){SaveCsv("RK-mall-exempel.csv","ID;Antal_A;Celler_A;Antal_B;Celler_B\r\nP1;4;100;9;100\r\nP2;5;100;8;100\r\nP3;3;100;7;100\r\n");}
        void SaveSelection()
        {
            if(view.Gene!=null)SaveCsv("RK-"+view.Study.source.Replace('/','-')+"-"+mode+".csv",view.Export());
        }
        void ImportPairs()
        {
            using(var dlg=new OpenFileDialog{Title="Öppna parade, avidentifierade antal. En rad per person.",Filter="CSV-fil (*.csv)|*.csv",CheckFileExists=true,Multiselect=false})
            {
                if(dlg.ShowDialog(this)!=DialogResult.OK)return;
                try
                {
                    if(new FileInfo(dlg.FileName).Length>1024*1024)throw new InvalidDataException("Välj en CSV-fil på högst 1 MB. Formatet finns i Hjälp.");
                    var result=AlphaResult.FromCsv(File.ReadAllText(dlg.FileName,new UTF8Encoding(false,true)));
                    using(var win=new AlphaWindow(result))win.ShowDialog(this);
                }
                catch(Exception e){ReportError(e);}
            }
        }
        void RunAlpha(){if(alpha!=null)using(var dialog=new AlphaWindow(alpha))dialog.ShowDialog(this);}
        void Explain(string title,params string[] paragraphs)
        {
            using(var box=new Form {Text=title+"  |  Roll & Kontakt",StartPosition=FormStartPosition.CenterParent,
                  ShowInTaskbar=false,MinimizeBox=false,MaximizeBox=false,Icon=Icon,Font=Font,MinimumSize=new Size(P(420),P(300)),
                  ClientSize=new Size(P(655),Math.Min(P(510),Screen.FromControl(this).WorkingArea.Height-P(92)))})
            using(var titleFont=new Font("Tahoma",12f,FontStyle.Bold))
            using(var bodyFont=new Font("Tahoma",10f))
            {
                var text=new RichTextBox{Dock=DockStyle.Fill,ReadOnly=true,BackColor=Color.White,BorderStyle=BorderStyle.None,
                   ForeColor=Ink,Font=bodyFont,DetectUrls=false,ScrollBars=RichTextBoxScrollBars.Vertical,AccessibleName=title};
                var bg=new Panel{Dock=DockStyle.Fill,Padding=new Padding(P(16),P(16),P(12),P(8)),BackColor=Color.White};
                bg.Controls.Add(text);box.Controls.Add(bg);
                var buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,FlowDirection=FlowDirection.RightToLeft,Height=P(42),Padding=new Padding(P(5))};
                var close=new Button{Text="Stäng",DialogResult=DialogResult.OK,Width=P(84),Height=P(26)};buttons.Controls.Add(close);
                box.Controls.Add(buttons);box.AcceptButton=box.CancelButton=close;
                for(int i=0;i<paragraphs.Length;i++)
                {
                    text.SelectionFont=i%2==0?titleFont:bodyFont;text.SelectionColor=i%2==0?Navy:Ink;
                    text.AppendText(paragraphs[i]+(i%2==0?"\n":"\n\n"));
                }
                text.Select(0,0);text.ScrollToCaret();box.ShowDialog(this);
            }
        }
        void Manual()
        {
            Explain("Snabbmanual",
              "1. Börja med en person",
              "Välj den första studien och markera Samma person. Prov A är normal hud och B är tumör från samma person. I vissa studier är A vävnad intill tumören. Den kan också vara påverkad. Flikarna låter dig även jämföra två prover av samma typ från olika provkoder.",
              "2. Vad betyder siffrorna?",
              "Gener är instruktioner i cellerna. RNA ger ledtrådar om vilka instruktioner cellerna använder. Sök på EPCAM och välj EPCAM + CDH3. Vi räknar celler där RNA från båda generna har uppmätts över noll. Hos P1 gäller det 10 av 751 celler i A och 63 av 1 064 i B. A minus B blir −4,59 procentenheter. Minustecknet betyder att B ligger högre. Utebliven mätning kan också ha tekniska orsaker.",
              "3. Återkommer skillnaden?",
              "Klicka på Kontrollera provpar. Varje person väger lika oavsett cellantal. Medianen är värdet i mitten när skillnaderna sorterats. Vid jämnt antal används medelvärdet av de två i mitten. Appen räknar om medianen utan en person i taget. Titta i kolumnen Utan en i taget. För EPCAM + CDH3 är B fortfarande högre i varje omräkning. Prova även BGN + DMD. Där byter medianen tecken. Dubbelklicka på raden för att se varför. Analysen beskriver bara det valda urvalet.",
              "4. Så läser du diagrammen",
              "I cellkartan är varje punkt en cell i det visade urvalet. Kluster är beräknade grupper. Avstånd visar likheter i mätdata och saknar fysisk enhet. Prov färgar A och B. Genpar markerar träffar i hela kartan. Tabellerna använder hela provet. När en cellkarta saknas visas en punkt per gen eller genpar i 3D med axlarna A, B och medianen över provraderna.",
              "Varje ruta är ett värde",
              "I matrisen är raderna prover och kolumnerna följer genlistan. Mörkare rutor visar högre värden. I Prov A × B motsvarar en punkt en rad i genlistan. Ovanför diagonalen är B högre. Klicka på en punkt för att välja raden. Skalan för procentandelar använder kvadratrot för att visa små värden tydligare. Vid mätning av hel vävnad jämförs en gen åt gången i log₂(CPM + 1).",
              "5. Egna parade antal",
              "Välj Arkiv → Spara CSV-mall för att få tre påhittade exempelrader. Ersätt alla med dina egna sammanräknade värden. En rad per person, koder P1, P2 och så vidare. Antal är antalet träffar. Celler är hela antalet undersökta celler i samma prov. Använd ett enda mått från samma studie och metod, 3–2 000 personer. Kontrollera själv att A och B hör ihop. Använd inga personuppgifter. Öppna filen med Ctrl+O. Den visas i ett eget analysfönster utan att påverka grunddata.",
              "Tangentbord",
              "F1 öppnar hjälpen. / eller Ctrl+F söker. Piltangenterna väljer en rad. Ctrl+R kontrollerar provpar. Ctrl+S exporterar sökresultatet. Dra i 3D-vyn för att rotera. Zooma med + och −. Esc återställer vyn eller rensar sökningen.");
        }
        void ShowSources()
        {
            var text=catalog.Studies.Values.GroupBy(s=>s.source).SelectMany(g=>new[]{g.Key,
                String.Join("\n",g.Select(s=>s.title))+"\n"+(g.Key.StartsWith("GSE")?"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=":"https://doi.org/")+g.Key}).ToList();
            text.InsertRange(0,new[]{"Elva urval från nio källor","Markera en adress för att kopiera den. Flera urval överlappar. Lägg inte ihop deras cellantal. Välj Om urvalet för att läsa om begränsningar."});
            Explain("Datakällor",text.ToArray());
        }
        void ShowDetails()
        {
            var study=view.Study;
            Explain("Om urvalet",study.title,study.source+"\n"+study.note,
                "Mätning",study.bulk?"En gen åt gången i hel vävnad, log₂(CPM + 1). Detta går inte att översätta till ett antal celler med två RNA-signaler.":
                "Andel celler med båda RNA-värdena över noll i provet. Små prov ger osäkra andelar. I kartan kan ett mindre urval visas än i tabellerna.",
                "Jämförelse",(view.Paired?"Ett provpar per person. ":"Nu visas separata prov. ")+"A är "+study.Tissue(mode[0]).ToLower()+" och B är "+study.Tissue(mode[1]).ToLower()+". Skillnaden beräknas som A minus B.",
                "Forskningsbruk","Skillnaderna kan påverkas av celltyper, provtagning och mätmetod. Resultaten kan inte avgöra om en person har cancer eller vilken behandling som fungerar.");
        }
        void About()
        {
            Explain("Om Roll & Kontakt","Roll & Kontakt 0.7 alpha","Lokalt analysprogram för Windows. Koden är öppen under MIT-licensen. Provdata har egna användningsvillkor. Inga webbtjänster används av programmet.",
                "Vad gör motorn?","Motorn jämför två redan uppmätta prover per person. Den beräknar skillnader, median och hur medianen påverkas när en person tas bort i taget. Den kan inte simulera en behandling, ställa diagnos eller förutsäga ett enskilt utfall.",
                "Källkod och uppgifter om studier","https://github.com/Julianabcxyz/roll-kontakt\nSe Arkiv → Datakällor och rapporten för version 0.7.");
        }
    }
}
