using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed partial class Workbench : Form
    {
        readonly Catalog catalog;
        readonly string[] keys;
        static readonly string[] Modes={"NT","TT","NN"};
        readonly ComboBox studies=Combo("Studie och urval"), order=Combo("Sortering"), a=Combo("Prov A"), b=Combo("Prov B");
        readonly TextBox query=new TextBox{AccessibleName="Sök gen eller genpar"};
        readonly CheckBox paired=new CheckBox{Text="Samma person",AutoSize=false};
        readonly Button[] modes=new Button[3], color=new Button[3];
        readonly ToolTip tips=new ToolTip{InitialDelay=320,ReshowDelay=80,AutoPopDelay=12000};
        readonly CellMap map=new CellMap();
        readonly ExpressionMatrix matrix=new ExpressionMatrix();
        readonly ComparisonPlot scatter=new ComparisonPlot();
        readonly Table genes, samples;
        readonly Pane field, heat, plot, list, distribution;
        readonly Font bold, mono, heading;
        readonly Panel reading,toolbar,comparison,status;
        readonly Label studyText,searchText,subtitle,selected,caption,statA,statB,delta,textA,textB,deltaTitle,warning,context;
        readonly Button save,check,help,back,forward,details,expand,expandMatrix,zoomIn,zoomOut,spin,reset,range,clear;
        readonly MenuStrip menu=new MenuStrip();
        readonly ToolStripMenuItem saveMenu,checkMenu;
        readonly ToolStripLabel source=new ToolStripLabel{Alignment=ToolStripItemAlignment.Right};
        static readonly Color Ink=Color.FromArgb(18,38,60), Navy=Color.FromArgb(15,76,129);
        readonly float scale;
        ViewData view;
        bool busy, fullScale;
        string mode, gene="EPCAM + CDH3", coloring="cluster";
        Pane expanded;
        AlphaResult alpha;
        readonly Dictionary<string,AlphaResult> checks=new Dictionary<string,AlphaResult>();
        double chartMax;
        Study ActiveStudy {get {return catalog.Studies[keys[studies.SelectedIndex]];}}
        int P(double n) {return (int)Math.Round(n*scale);}
        static ComboBox Combo(string label) {return new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,AccessibleName=label,MaxDropDownItems=16,IntegralHeight=false,DropDownHeight=275};}
        static Panel Strip(Control parent,Color bg)
        {
            var pane=new Panel{BackColor=bg};parent.Controls.Add(pane);return pane;
        }
        Label TextLabel(Control c,string value,bool strong=false)
        {
            var label=new Label{Text=value,AutoEllipsis=true,UseMnemonic=false,TextAlign=ContentAlignment.MiddleLeft,
                Font=strong?bold:Font,BackColor=Color.Transparent}; c.Controls.Add(label);return label;
        }
        Button Btn(Control c,string name,string tip,Action click)
        {
            var btn=new Button{Text=name,AutoSize=false,UseVisualStyleBackColor=true,ForeColor=Ink,
                FlatStyle=FlatStyle.Standard,AccessibleName=tip,TabStop=true,UseMnemonic=false};
            btn.Click+=delegate{click();};c.Controls.Add(btn);tips.SetToolTip(btn,tip);return btn;
        }
        static ToolStripMenuItem Item(ToolStripMenuItem group,string title,Action click,Keys shortcut=Keys.None)
        {
            var m=new ToolStripMenuItem(title){ShortcutKeys=shortcut}; m.Click+=delegate{click();};group.DropDownItems.Add(m);return m;
        }
        ToolStripMenuItem Group(string name)
        {
            var group=new ToolStripMenuItem(name);menu.Items.Add(group);return group;
        }
        public Workbench(Catalog data)
        {
            SuspendLayout();
            catalog=data; keys=catalog.Studies.Keys.ToArray();
            using(var g=CreateGraphics())scale=g.DpiX/96f;
            AutoScaleMode=AutoScaleMode.None;
            Font=new Font("Tahoma",9f);bold=new Font(Font,FontStyle.Bold);
            mono=new Font("Consolas",9.5f);heading=new Font("Consolas",11f,FontStyle.Bold);
            BackColor=Color.FromArgb(238,242,247);ForeColor=Ink;
            Text="Roll & Kontakt   |   RNA-analys   ·   0.7 alpha";
            Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            StartPosition=FormStartPosition.CenterScreen; MinimumSize=new Size(P(900),P(620));
            ClientSize=new Size(P(1366),P(770)); KeyPreview=true;
            if(Width>=Screen.FromControl(this).WorkingArea.Width || Height>=Screen.FromControl(this).WorkingArea.Height)
                WindowState=FormWindowState.Maximized;
            menu.Font=Font;menu.RenderMode=ToolStripRenderMode.System;menu.BackColor=Color.FromArgb(246,248,251);
            menu.Items.Add(new ToolStripLabel("Roll && Kontakt   0.7 α  "){Font=bold,ForeColor=Navy});
            var file=Group("&Arkiv");
            Item(file,"Öppna parade antal från CSV…",ImportPairs,Keys.Control|Keys.O);
            Item(file,"Spara CSV-mall…",SaveTemplate);
            saveMenu=Item(file,"Exportera valda prover…",SaveSelection,Keys.Control|Keys.S);
            Item(file,"Datakällor…",ShowSources); file.DropDownItems.Add(new ToolStripSeparator());Item(file,"Avsluta",Close);
            var analysis=Group("A&nalys");
            checkMenu=Item(analysis,"Kontrollera provpar…",RunAlpha,Keys.Control|Keys.R);
            Item(analysis,"Sök gen…",Search,Keys.Control|Keys.F);Item(analysis,"Om urvalet…",ShowDetails);
            var display=Group("&Visa");
            Item(display,"Alla diagram",()=>Expand(null));Item(display,"Förstora 3D-vyn",()=>Expand(field));
            Item(display,"Förstora matrisen",()=>Expand(heat)); Item(display,"Återställ kameran",map.ResetCamera);
            var docs=Group("&Hjälp");Item(docs,"Så här läser du diagrammen…",Manual,Keys.F1);
            Item(docs,"Om analysmotorn…",About);
            source.ForeColor=Color.FromArgb(55,76,99);menu.Items.Add(source);
            MainMenuStrip=menu;Controls.Add(menu);
            toolbar=Strip(this,Color.FromArgb(227,233,240));
            studyText=TextLabel(toolbar,"Studie",true);searchText=TextLabel(toolbar,"Sök  /",true);
            toolbar.Controls.AddRange(new Control[]{studies,query});
            clear=Btn(toolbar,"×","Rensa sökning",()=>{query.Clear();query.Focus();});
            check=Btn(toolbar,"Kontrollera provpar", "Ta bort en person i taget och jämför medianen (Ctrl+R)",RunAlpha);
            check.Font=bold;check.ForeColor=Navy;
            save=Btn(toolbar,"Exportera CSV","Exportera sökresultatet för A och B (Ctrl+S)",SaveSelection);
            help=Btn(toolbar,"Hjälp  F1","Så här läser du vyn",Manual);
            comparison=Strip(this,Color.FromArgb(232,237,243));
            for(int i=0;i<3;i++){int n=i;modes[i]=Btn(comparison,"","Välj jämförelse",()=>SwitchMode(Modes[n]));}
            comparison.Controls.Add(paired);
            subtitle=TextLabel(comparison,"Samma studie och mätmetod");subtitle.TextAlign=ContentAlignment.MiddleRight;
            reading=Strip(this,Color.White);reading.Paint+=PaintReadings;
            caption=TextLabel(reading,"");selected=TextLabel(reading,"",true);selected.Font=heading;
            back=Btn(reading,"‹","Föregående rad",()=>Step(-1));forward=Btn(reading,"›","Nästa rad",()=>Step(1));
            textA=TextLabel(reading,"Prov A",true);textB=TextLabel(reading,"Prov B",true);deltaTitle=TextLabel(reading,"Skillnad A − B",true);
            reading.Controls.AddRange(new Control[]{a,b});
            statA=TextLabel(reading,"");statB=TextLabel(reading,"");delta=TextLabel(reading,"");
            statA.Font=statB.Font=delta.Font=mono;
            field=new Pane(map,P(29),true,bold); heat=new Pane(matrix,P(27),false,bold);
            plot=new Pane(scatter,P(27),false,bold);
            for(int i=0;i<3;i++){
                int n=i; string text=new[]{"Kluster","Prov","Genpar"}[i];
                color[i]=Btn(field.Bar,text,"Färga cellerna efter "+text.ToLower(),()=>SetColor(n));
            }
            zoomIn=Btn(field.Bar,"+","Zooma in",()=>map.ZoomBy(1.2));zoomOut=Btn(field.Bar,"−","Zooma ut",()=>map.ZoomBy(1/1.2));
            spin=Btn(field.Bar,"▶","Starta eller pausa rotation",map.ToggleSpin);
            reset=Btn(field.Bar,"↺","Återställ kameran",map.ResetCamera);
            expand=Btn(field.Bar,"⛶","Förstora eller återställ kartan",()=>Expand(field));
            expandMatrix=Btn(heat.Bar,"⛶","Förstora eller återställ matrisen",()=>Expand(heat));
            genes=new Table(mono,Font,P(22),P(23)){AccessibleName="Genlista"};
            samples=new Table(mono,Font,P(21),P(22)){AccessibleName="Prover"};
            genes.Column("Genpar",32);genes.Column("Prov A",13);genes.Column("Prov B",13);genes.Column("A − B",16);
            genes.Column("Median",13);genes.Column("Utan en i taget",23);
            genes.Columns[5].ToolTipText="Median A − B när en person i taget tas bort. Dubbelklicka på raden för att granska resultatet.";
            genes.CellDoubleClick+=delegate(object sender,DataGridViewCellEventArgs e){if(e.RowIndex>=0 && view.Paired)RunAlpha();};
            samples.Column("ID",16);samples.Column("A och B",43);samples.Column("A",13);samples.Column("B",13);samples.Column("A − B",15);
            list=new Pane(genes,P(28),false,bold); distribution=new Pane(samples,P(28),false,bold){Foot=P(24)};
            order.Items.AddRange(new object[]{"Störst skillnad","Namn A–Ö","Högst i A","Högst i B"}); order.SelectedIndex=0; list.Bar.Controls.Add(order);
            range=Btn(distribution.Bar,"0–100 %","Växla mellan fast och automatisk skala",()=>{fullScale=!fullScale;FillSamples();});
            Controls.AddRange(new Control[]{field,heat,plot,list,distribution});
            status=Strip(this,Color.FromArgb(226,233,240));
            warning=TextLabel(status,"Endast forskning   |   Ej validerad för diagnos, prognos eller behandlingsval");
            context=TextLabel(status,"");context.TextAlign=ContentAlignment.MiddleRight;
            details=Btn(status,"Om urvalet…","Visa källa, mätmetod och begränsningar",ShowDetails);
            studies.Items.AddRange(keys.Select(k=>(object)data.Studies[k].title).ToArray());
            studies.SelectedIndexChanged+=delegate{if(!busy)SwitchStudy();};
            paired.CheckedChanged+=delegate{if(!busy)PopulateB(null);};
            a.SelectedIndexChanged+=delegate{if(!busy)PopulateB(BId);};
            b.SelectedIndexChanged+=delegate{if(!busy)RefreshView();};
            query.TextChanged+=delegate{if(!busy)RefreshView();};order.SelectedIndexChanged+=delegate{if(!busy)RefreshView();};
            genes.CurrentCellChanged+=delegate{if(!busy && genes.CurrentRow!=null)PickGene((string)genes.CurrentRow.Tag,false);};
            samples.CellPainting+=PaintTrack;
            samples.CurrentCellChanged+=delegate{
                if(busy || !IsHandleCreated || view==null || !view.Paired || samples.CurrentRow==null)return;
                // Rebuild the table after the current cell change has completed.
                var shown=view;string id=(string)samples.CurrentRow.Tag;
                BeginInvoke((Action)delegate{if(!IsDisposed && view==shown && samples.CurrentRow!=null && (string)samples.CurrentRow.Tag==id)PickPerson(id);});
            };
            map.SpinChanged+=delegate{spin.Text=map.IsSpinning?"Ⅱ":"▶";};
            map.GenePicked+=g=>PickGene(g,false);scatter.GenePicked+=g=>PickGene(g,true);
            matrix.Picked+=(g,id)=>{if(id!=null && id!=AId){gene=g;PickPerson(id);}else PickGene(g,false);};
            studies.SelectedIndex=Array.IndexOf(keys,"KC");
            Resize+=delegate{Arrange();};Shown+=delegate{Arrange();genes.Focus();};
            ResumeLayout(true);Arrange();
        }
        protected override void Dispose(bool disposing)
        {
            if(disposing){busy=true; tips.Dispose();}
            base.Dispose(disposing);
            if (disposing){bold.Dispose();mono.Dispose();heading.Dispose();}
        }
        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if(keyData==Keys.Escape){if(expanded!=null)Expand(null);else if(query.TextLength>0)query.Clear();else genes.Focus();return true;}
            if(query.Focused && (keyData==Keys.Down || keyData==Keys.Up)){Step(keyData==Keys.Down?1:-1);return true;}
            if(query.Focused && keyData==Keys.Enter){genes.Focus();return true;}
            return base.ProcessCmdKey(ref msg,keyData);
        }
        protected override void OnKeyPress(KeyPressEventArgs e)
        {
            if(e.KeyChar=='/' && !query.Focused){e.Handled=true; Search();}
            if(e.KeyChar=='?' && !query.Focused){e.Handled=true; Manual();}
            base.OnKeyPress(e);
        }
        void Search(){query.Focus();query.SelectAll();}
    }
}
