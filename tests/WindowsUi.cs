using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed partial class Workbench
    {
        static void Require(bool test,string description){ if(!test)throw new Exception(description); }
        static void Render(Form form,string path)
        {
            if(!form.Visible){form.WindowState=FormWindowState.Normal;form.StartPosition=FormStartPosition.Manual;form.Location=new Point(-12000,-12000);form.ShowInTaskbar=false;form.Show();}
            form.PerformLayout();Application.DoEvents();
            using(var bmp=new Bitmap(form.Width,form.Height))
            {
                form.DrawToBitmap(bmp, new Rectangle(Point.Empty,form.Size));
                if(path!=null) bmp.Save(path,System.Drawing.Imaging.ImageFormat.Png);
            }
        }
        void Exercise(bool images)
        {
            Require(view.StudyKey=="KC" && view.Gene=="EPCAM + CDH3" && alpha.HigherB==7,"Unexpected start view");
            foreach(int width in new[]{1366,1024,1600})
            {
                ClientSize=new Size(P(width),P(width==1600?910:width==1024?640:730));
                Arrange();Render(this,images?"rk_data/native"+width+".png":null);
                Require(heat.Left>field.Right && plot.Top>heat.Bottom && distribution.Bottom<status.Top,"Panel overlap");
            }
            var start=view.Gene;
            Require(start=="EPCAM + CDH3" && checks.Count==39 && checks[start].KeepsDirection,"Initial sensitivity column");
            var unstable=checks["BGN + DMD"];
            Require(!unstable.KeepsDirection && unstable.MinWithout<0 && unstable.MaxWithout>0,"Detect reversals");
            using(var alphaDialog=new AlphaWindow(alpha))Render(alphaDialog,images?"rk_data/native-alpha.png":null);
            Step(1);Require(view.Gene!=start,"Cannot move between genes");
            genes.CurrentCell=genes.Rows[0].Cells[0];Require(view.Gene==view.Genes[0].Name,"List selection");
            PickGene(start,true);Require(coloring=="gene" && view.Gene==start,"Linked plots");
            samples.CurrentCell=samples.Rows[1].Cells[0];Application.DoEvents();Require(AId=="P2" && BId==AId,"Linked person");
            query.Text="nothing-here";Require(view.Gene==null && !save.Enabled && !check.Enabled,"Empty state");
            Render(this,null);query.Text="EPCAM";Require(view.Genes.All(g=>g.Name.Contains("EPCAM")),"Filter");
            query.Clear();Expand(field);Require(!plot.Visible && !heat.Visible,"Expanded map");Expand(heat);Expand(null);
            Require(plot.Visible && heat.Visible && samples.Visible,"Return to normal layout");
            int n=0;
            foreach (var k in keys)
            {
                studies.SelectedIndex=Array.IndexOf(keys,k);
                foreach(string m in Modes.Where(ActiveStudy.Allows))
                {
                    SwitchMode(m);n++;
                    Require(view.Mode==m && view.Genes.Count>0 && view.StudyKey==k,"Mode mismatch");
                    Require(check.Enabled==view.Paired && (alpha!=null)==view.Paired,"Pair check available for wrong mode");
                    a.SelectedIndex=a.Items.Count-1;
                    if(view.Paired){Require(AId==BId,"Locked samples");paired.Checked=false;Require(AId!=BId && !check.Enabled,"Unlocked samples");}
                    order.SelectedIndex=n%4;
                    Require(genes.Rows.Count==view.Genes.Count && samples.Rows.Count>1,"Data grid");
                    Render(this,null);
                }
            }
            Require(n==25,"Expected 25 modes");
            Console.WriteLine("Windows UI passed. {0} modes, selection, filtering, matrix, plot, pair checks and resizing.",n);
        }
        [STAThread]
        public static int Main(string[] args)
        {
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            try{using(var form=new Workbench(new Catalog())){form.Exercise(args.Contains("--screenshots"));}return 0;}
            catch(Exception e){Console.Error.WriteLine(e.ToString());return 1;}
        }
    }
}
