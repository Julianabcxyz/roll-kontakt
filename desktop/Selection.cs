using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed partial class Workbench
    {
        sealed class Choice
        {
            public string Id, Label;
            public override string ToString(){return Label;}
        }
        static void Populate(ComboBox box,IEnumerable<string> ids,string label,string keep)
        {
            box.BeginUpdate();box.Items.Clear();int selectedIndex=0;
            foreach(var id in ids){if(id==keep)selectedIndex=box.Items.Count;box.Items.Add(new Choice{Id=id,Label=Formats.Short(id)+" · "+label});}
            box.SelectedIndex=selectedIndex;box.EndUpdate();
        }
        string AId {get {return ((Choice)a.SelectedItem).Id;}}
        string BId {get {return ((Choice)b.SelectedItem).Id;}}
        void SwitchStudy()
        {
            busy=true;query.Clear();fullScale=false;coloring="cluster";
            var s=ActiveStudy;
            source.Text=s.source+"   ·   "+(s.paired ? s.groups["N"].Count+" provpar" : "Oparade prover")+"   ";
            for(int i=0;i<Modes.Length;i++)
            {
                string m=Modes[i]; modes[i].Text=s.Tissue(m[0])+" / "+s.Tissue(m[1]).ToLower();
                modes[i].AccessibleName=modes[i].Text;modes[i].Enabled=s.Allows(m);
            }
            if(!s.paired && expanded!=null)expanded=null;
            SwitchMode(s.Allows("NT")?"NT":"NN");
        }
        void Flag(Button btn,bool active)
        {
            btn.FlatStyle=active?FlatStyle.Flat:FlatStyle.Standard;btn.UseVisualStyleBackColor=!active;
            btn.ForeColor=active?Navy:Ink;btn.Font=active?bold:Font;
            btn.FlatAppearance.BorderColor=Navy;btn.BackColor=active?Color.FromArgb(210,229,248):SystemColors.Control;
        }
        void SwitchMode(string next)
        {
            busy=true;
            string keep=view!=null && view.Study==ActiveStudy && mode[0]==next[0]?AId:null;
            mode=next;for(int i=0;i<3;i++)Flag(modes[i],Modes[i]==mode);
            paired.Checked=paired.Enabled=ActiveStudy.paired && mode=="NT";
            Populate(a,ActiveStudy.groups[mode[0].ToString()].Keys,ActiveStudy.Tissue(mode[0]),keep);PopulateB(null);
        }
        void PopulateB(string keep)
        {
            busy=true;
            var options=ActiveStudy.groups[mode[1].ToString()].Keys.Where(id=>paired.Checked?id==AId:
                       (mode=="NT" && !ActiveStudy.paired)||id!=AId);
            Populate(b,options,ActiveStudy.Tissue(mode[1]),keep);b.Enabled=!paired.Checked;RefreshView();
        }
        void RefreshView()
        {
            busy=true;
            try
            {
                view=new ViewData(catalog,keys[studies.SelectedIndex],mode,AId,BId,paired.Checked,gene,query.Text,order.SelectedIndex);
                if(view.Gene!=null)gene=view.Gene;
                var study=view.Study;
                bool any=view.Genes.Count>0;
                saveMenu.Enabled=save.Enabled=any;checkMenu.Enabled=check.Enabled=any && view.Paired;
                tips.SetToolTip(check,check.Enabled?"Ta bort en person i taget och jämför medianen (Ctrl+R)":"Kräver provpar från samma personer. Välj första studien och markera Samma person.");
                clear.Enabled=query.TextLength!=0;
                genes.SuspendLayout();genes.Rows.Clear();checks.Clear();
                genes.Columns[4].Visible=genes.Columns[5].Visible=view.Paired;
                genes.Columns[4].HeaderText="Med. "+study.DiffUnit;
                genes.Columns[4].ToolTipText="Median av alla personers skillnader A − B, i "+(study.bulk?"log₂":"procentenheter");
                genes.Columns[0].HeaderText=study.bulk?"Gen · log₂(CPM + 1)":"Genpar · %";
                genes.Columns[3].HeaderText="A − B ("+study.DiffUnit+")";
                foreach(var row in view.Genes)
                {
                    int n=genes.Rows.Add(row.Name,Formats.Num(row.A),Formats.Num(row.B),Formats.Signed(row.Delta));
                    genes.Rows[n].Tag=row.Name;
                    if(view.Paired)
                    {
                        var result=AlphaResult.ForGene(view,row.Name);checks.Add(row.Name,result);
                        var cell=genes.Rows[n].Cells[5];
                        genes.Rows[n].Cells[4].Value=Formats.Signed(result.Median);
                        cell.Value=result.MinWithout<0 && result.MaxWithout>0?"Byter tecken":
                                   result.KeepsDirection?(result.Median<0?"B högre":"A högre"):
                                   result.Median==0?"Median noll":"Når noll";
                        cell.ToolTipText="Median utan en i taget från "+Formats.Signed(result.MinWithout)+" till "+Formats.Signed(result.MaxWithout)+" "+result.Unit+". Dubbelklicka för att granska.";
                        if(!result.KeepsDirection)cell.Style.BackColor=Color.FromArgb(255,246,218);
                    }
                }
                genes.ResumeLayout();
                list.Title.Text="Genlista    |    "+view.Genes.Count+(study.bulk?" gener":" genpar");
                heat.Title.Text="Uttrycksmatris    |    "+view.Matrix.Count+" prov × "+view.Genes.Count+(study.bulk?" gener":" genpar");
                plot.Title.Text="Prov A × B    |    "+study.Units+(study.bulk?"":"   ·   √-skala");
                distribution.Title.Text=(view.Paired?"Matchade prover":"Fördelning per prov")+"   |   "+(study.bulk?"log₂(CPM + 1)":"%");
                range.Visible=!study.bulk;
                context.Text=(!study.bulk && Math.Min(view.A.n.Value,view.B.n.Value)<20)?"Litet prov med färre än 20 celler. Tolka försiktigt.":
                    (view.Paired?"Parade prover":study.paired?"Olika personer":"Oparade prover")+"   ·   "+(study.bulk?"Hel vävnad":"Enskilda celler");
                tips.SetToolTip(context,study.note);
                statA.ForeColor=textA.ForeColor=mode=="TT"?view.ColorA:study.Adjacent?Color.FromArgb(7,104,116):Color.FromArgb(25,77,163);
                statB.ForeColor=textB.ForeColor=mode=="NN"?view.ColorB:Color.FromArgb(152,74,10);
                genes.Columns[1].HeaderCell.Style.ForeColor=textA.ForeColor;genes.Columns[2].HeaderCell.Style.ForeColor=textB.ForeColor;
                UpdateSelection();Arrange();
            } finally {busy=false;}
        }
        void PickPerson(string id)
        {
            if(!view.Paired || id==AId)return;
            foreach(Choice opt in a.Items) if(opt.Id==id){a.SelectedItem=opt;return;}
        }
        void PickGene(string name,bool fromPlot)
        {
            if(busy || String.IsNullOrEmpty(name) || !view.Genes.Any(r=>r.Name==name))return;
            busy=true;
            try
            {
                if(name!=view.Gene){gene=view.Gene=name; UpdateSelection();}
                if(fromPlot && view.Map!=null)SetColor(2);
            }finally{busy=false;}
        }
        void SetColor(int index)
        {
            if (view.Map==null || view.Gene==null)return;
            coloring=new[]{"cluster","sample","gene"}[index];
            map.SetColorMode(coloring);MarkColor();
        }
        void MarkColor()
        {
            for(int k=0;k<3;k++)Flag(color[k],coloring==new[]{"cluster","sample","gene"}[k]);
        }
        void Step(int dir)
        {
            int index=view.Genes.FindIndex(r=>r.Name==view.Gene)+dir;
            if(index>=0 && index<view.Genes.Count)PickGene(view.Genes[index].Name,false);
        }
        string Stat(Sample s)
        {
            string value=view.ValueText(s.Value(view.Gene));
            return value+(s.n.HasValue?"   "+Formats.Count((int)s.v[view.Gene])+" av "+Formats.Count(s.n.Value)+" celler":"   log₂(CPM + 1)");
        }
        void UpdateSelection()
        {
            var current=view.Current;int index=view.Genes.IndexOf(current);
            if(current==null)
            {
                selected.Text="Inga träffar";caption.Text="Rensa sökningen";statA.Text=statB.Text=delta.Text="";
            }else{
                caption.Text=(view.Study.bulk?"Gen ":"Genpar ")+(index+1)+" av "+view.Genes.Count;
                selected.Text=view.Gene;statA.Text=Stat(view.A);statB.Text=Stat(view.B);
                delta.Text=Formats.Signed(current.Delta)+(view.Study.bulk?" log₂":" procentenheter");
                genes.Mark(index);
            }
            back.Enabled=index>0;forward.Enabled=index>=0 && index<view.Genes.Count-1;
            matrix.Bind(view);scatter.Bind(view);map.Bind(view);MarkColor();
            alpha=view.Paired && current!=null?checks[current.Name]:null;
            FillSamples();
        }
        void FillSamples()
        {
            bool prior=busy;busy=true;samples.SuspendLayout();
            try
            {
                samples.Rows.Clear();distribution.Note.Text="";
                if(view.Gene==null)return;
                chartMax=fullScale&&!view.Study.bulk?100:Math.Max(.01,view.Matrix.Max(r=>r.Value(view.Gene)));
                range.Text=fullScale?"Auto":"0–100 %";
                samples.Columns[0].HeaderText=view.Paired?"ID":"Prov";
                samples.Columns[0].FillWeight=view.Paired?14:32;
                samples.Columns[1].HeaderText="0  –  "+Formats.Num(chartMax)+(view.Study.bulk?" log₂":" %");
                samples.Columns[2].HeaderText=view.Paired?"A":"Värde";
                samples.Columns[3].Visible=samples.Columns[4].Visible=view.Paired;
                samples.Columns[4].HeaderText="Δ "+view.Study.DiffUnit;
                samples.Columns[2].DefaultCellStyle.ForeColor=view.Paired?textA.ForeColor:Ink;
                samples.Columns[3].DefaultCellStyle.ForeColor=textB.ForeColor;
                int selectedIndex=-1;
                if(view.Paired)
                {
                    foreach(var pair in alpha.Rows)
                    {
                        int n=samples.Rows.Add(pair.Id,"",Formats.Num(pair.A),Formats.Num(pair.B),Formats.Signed(pair.Delta));
                        samples.Rows[n].Tag=pair.Id;if(pair.Id==AId)selectedIndex=n;
                    }
                    distribution.Note.Text="Median A − B  "+Formats.Signed(alpha.Median)+" "+alpha.Unit+"   ·   A högre hos "+alpha.HigherA+"   ·   B högre hos "+alpha.HigherB+" av "+alpha.Rows.Count;
                }
                else
                {
                    foreach(var item in view.Matrix)
                    {
                        string name=(item.Slot.Length==0?"":item.Slot+" · ")+Formats.Short(item.Id);
                        int n=samples.Rows.Add(name,"",view.ValueText(item.Value(view.Gene)));
                        if(item.Active){samples.Rows[n].DefaultCellStyle.BackColor=Color.FromArgb(229,240,253);if(item.Slot=="A")selectedIndex=n;}
                    }
                    distribution.Note.Text="Oparade prover   ·   A och B väljs i provfälten ovan.";
                }
                samples.DefaultCellStyle.SelectionBackColor=Color.FromArgb(222,237,252);
                samples.DefaultCellStyle.SelectionForeColor=Navy;samples.Mark(selectedIndex);
                tips.SetToolTip(distribution.Note,distribution.Note.Text);
                ArrangeBars();
            }finally{samples.ResumeLayout();busy=prior;}
        }
        void PaintTrack(object sender,DataGridViewCellPaintingEventArgs e)
        {
            if(e.ColumnIndex!=1 || e.RowIndex<0 || view==null || view.Gene==null || chartMax<=0)return;
            int i=e.RowIndex;if(view.Paired?(alpha==null||i>=alpha.Rows.Count):i>=view.Matrix.Count)return;
            e.PaintBackground(e.ClipBounds,true);e.Paint(e.ClipBounds,DataGridViewPaintParts.Border);
            var rect=e.CellBounds;
            int x=rect.X+P(8), width=rect.Width-P(17),y=rect.Top+rect.Height/2, r=P(4);
            if(width<1)return;
            var g=e.Graphics;
            for(int j=0;j<=5;j++)g.DrawLine(Pens.Gainsboro,x+j*width/5,rect.Top,x+j*width/5,rect.Bottom-1);
            if(view.Paired)
            {
                var row=alpha.Rows[i];int xa=x+(int)Math.Round(width*row.A/chartMax),xb=x+(int)Math.Round(width*row.B/chartMax);
                g.DrawLine(Pens.SlateGray,xa,y,xb,y);int shift=Math.Abs(xa-xb)<2*r?Math.Max(1,r-1):0;
                PointMark(g,xa,y-shift,r,view.ColorA,false);PointMark(g,xb,y+shift,r,view.ColorB,true);
            }else{
                var row=view.Matrix[i];int xx=x+(int)Math.Round(width*row.Value(view.Gene)/chartMax);
                PointMark(g,xx,y,r,row.Slot=="A"?view.ColorA:row.Slot=="B"?view.ColorB:Color.SlateGray,row.Slot=="B");
            }
            e.Handled=true;
        }
        static void PointMark(Graphics g,int x,int y,int r,Color color,bool diamond)
        {
            using(var brush=new SolidBrush(color)){
                if(diamond)g.FillPolygon(brush,new[]{new Point(x-r,y),new Point(x,y-r),new Point(x+r,y),new Point(x,y+r)});
                else g.FillEllipse(brush,x-r,y-r,2*r,2*r);
            }
        }
    }
}
