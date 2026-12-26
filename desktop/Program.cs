using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Roll & Kontakt")]
[assembly: AssemblyProduct("Roll & Kontakt")]
[assembly: AssemblyDescription("Lokal jämförelse av RNA i hudprover")]
[assembly: AssemblyVersion("0.7.0.0")]
[assembly: AssemblyInformationalVersion("0.7.0-alpha")]
namespace RollKontakt
{
    internal static class Program
    {
        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            try { Application.Run(new Workbench(new Catalog())); }
            catch (Exception ex) { MessageBox.Show("Kunde inte öppna analysen. " + ex.Message, "Roll & Kontakt",MessageBoxButtons.OK,MessageBoxIcon.Error); }
        }
    }

    internal sealed class Pane : Panel
    {
        public readonly Label Title;
        public readonly Panel Bar = new Panel();
        public readonly Control Body;
        public readonly int Header;
        public int Foot;
        public readonly Label Note;
        public Pane(Control body, int header, bool active, Font bold)
        {
            DoubleBuffered=true;
            SetStyle(ControlStyles.ResizeRedraw,true);
            Padding = new Padding(1);
            BackColor=Color.White;
            Header=header;
            Body=body;
            Title = new Label {Font=bold, UseMnemonic=false, BackColor=Color.Transparent, AutoEllipsis=true,
                TextAlign=ContentAlignment.MiddleLeft, ForeColor=active?Color.White:Color.FromArgb(20,57,93)};
            Note=new Label {TextAlign=ContentAlignment.MiddleLeft,UseMnemonic=false,AutoEllipsis=true,
                BackColor=Color.FromArgb(241,245,249),Padding=new Padding(6,0,3,0)};
            Bar.Paint += delegate(object sender, PaintEventArgs e) {
                if (Bar.Width<2 || Bar.Height<2) return;
                using (var bg=new LinearGradientBrush(Bar.ClientRectangle,
                    active?Color.FromArgb(66,112,158):Color.FromArgb(248,251,255),
                    active?Color.FromArgb(32,75,122):Color.FromArgb(209,225,242),90f))
                    e.Graphics.FillRectangle(bg,Bar.ClientRectangle);
                e.Graphics.DrawLine(SystemPens.InactiveCaption,0,Bar.Height-1,Bar.Width,Bar.Height-1);
            };
            Bar.Controls.Add(Title);
            Controls.AddRange(new Control[]{body,Bar,Note});
        }
        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (Body==null) return;
            Bar.SetBounds(1,1,Width-2,Header);
            Note.SetBounds(1,Height-1-Foot,Width-2,Foot);
            Body.SetBounds(1,1+Header,Width-2,Math.Max(1,Height-2-Header-Foot));
        }
        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            using(var pen=new Pen(Color.FromArgb(133,156,178)))e.Graphics.DrawRectangle(pen,0,0,Width-1,Height-1);
        }
    }
    internal sealed class Table : DataGridView
    {
        public Table(Font mono,Font normal,int rowHeight,int header)
        {
            DoubleBuffered=true; BackgroundColor=Color.White; BorderStyle=BorderStyle.None;
            Font=mono; ReadOnly=true; MultiSelect=false; RowHeadersVisible=false; AllowUserToAddRows=false;
            AllowUserToResizeRows=false; AllowUserToDeleteRows=false; AllowUserToOrderColumns=false;
            SelectionMode=DataGridViewSelectionMode.FullRowSelect; EnableHeadersVisualStyles=false;
            AutoSizeColumnsMode=DataGridViewAutoSizeColumnsMode.Fill;
            ColumnHeadersHeightSizeMode=DataGridViewColumnHeadersHeightSizeMode.DisableResizing;
            RowTemplate.Height=rowHeight; ColumnHeadersHeight=header;
            GridColor=Color.FromArgb(222,230,237); CellBorderStyle=DataGridViewCellBorderStyle.Single;
            ColumnHeadersDefaultCellStyle=new DataGridViewCellStyle {Font=normal,ForeColor=Color.FromArgb(37,60,84),
                BackColor=Color.FromArgb(236,241,246),SelectionBackColor=Color.FromArgb(236,241,246),
                Alignment=DataGridViewContentAlignment.MiddleRight,Padding=new Padding(3,0,4,0),WrapMode=DataGridViewTriState.False};
            DefaultCellStyle.Alignment=DataGridViewContentAlignment.MiddleRight;
            DefaultCellStyle.Padding=new Padding(3,0,4,0);
            DefaultCellStyle.SelectionBackColor=Color.FromArgb(15,76,129);
            DefaultCellStyle.SelectionForeColor=Color.White;
            AlternatingRowsDefaultCellStyle.BackColor=Color.FromArgb(248,250,252);
        }
        public void Column(string title,int weight)
        {
            var col=new DataGridViewTextBoxColumn {HeaderText=title,FillWeight=weight,MinimumWidth=24,SortMode=DataGridViewColumnSortMode.NotSortable};
            if(Columns.Count==0)col.HeaderCell.Style.Alignment=col.DefaultCellStyle.Alignment=DataGridViewContentAlignment.MiddleLeft;
            Columns.Add(col);
        }
        public void Mark(int index)
        {
            if(index<0 || index>=Rows.Count){ClearSelection(); return;}
            CurrentCell=Rows[index].Cells[0];
            Rows[index].Selected=true;
            if (Visible && IsHandleCreated && !Rows[index].Displayed) FirstDisplayedScrollingRowIndex=Math.Max(0,index-1);
        }
    }
}
