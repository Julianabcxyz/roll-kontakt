using System;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed class AlphaWindow : Form
    {
        static readonly Color Ink = Color.FromArgb(18, 38, 60);
        static readonly Color Navy = Color.FromArgb(15, 76, 129);
        static readonly Color Blue = Color.FromArgb(29, 84, 191);
        static readonly Color Amber = Color.FromArgb(165, 80, 5);
        static readonly Color Rail = Color.FromArgb(232, 237, 243);
        static readonly Color Rule = Color.FromArgb(183, 195, 207);
        readonly Font normal = new Font("Tahoma", 9f);
        readonly Font bold = new Font("Tahoma", 9f, FontStyle.Bold);
        readonly Font heading = new Font("Tahoma", 11f, FontStyle.Bold);
        readonly Font mono = new Font("Consolas", 10f);
        readonly AlphaResult result;
        readonly double limit;
        readonly float dpi;
        readonly Label status = new Label();
        int U(int pixels) { return (int)Math.Round(dpi * pixels); }

        public AlphaWindow(AlphaResult result)
        {
            this.result = result;
            foreach (AlphaRow row in result.Rows) limit = Math.Max(limit, Math.Abs(row.Delta));
            using (Graphics g = Graphics.FromHwnd(IntPtr.Zero)) dpi = g.DpiX / 96f;
            Font = normal;
            AutoScaleMode = AutoScaleMode.None;
            Text = "Roll & Kontakt   |   Känslighetsanalys";
            ShowInTaskbar = false;
            ShowIcon = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterParent;
            BackColor = Rail;
            ForeColor = Ink;
            Size screen = Screen.FromPoint(Cursor.Position).WorkingArea.Size;
            MinimumSize = new Size(Math.Min(U(628), screen.Width), Math.Min(U(416), screen.Height));
            ClientSize = new Size(Math.Min(U(796), screen.Width - U(32)),
                Math.Min(U(304 + Math.Max(7, Math.Min(13, result.Rows.Count)) * 25), screen.Height - U(58)));

            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 7 };
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            foreach (int height in new[] { 35, 28, 55, 31, 0, 65, 42 })
                layout.RowStyles.Add(height == 0 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.Absolute, U(height)));
            layout.SuspendLayout();
            layout.Controls.Add(Line("Håller skillnaden när vi tar bort en person i taget?", heading, Color.White, Navy), 0, 0);
            string tissues = result.TypeA == "A" && result.TypeB == "B" ? "" :
                "    ·    A  " + result.TypeA + "    B  " + result.TypeB;
            layout.Controls.Add(Line(result.Title + "    ·    " + result.Source + "    ·    " +
                Formats.Count(result.Rows.Count) + " personer" + tissues, normal, Ink, Color.White), 0, 1);
            layout.Controls.Add(Summary(), 0, 2);
            string answer = result.Median == 0 ? "Medianen med alla personer är noll. Se sista kolumnen för varje nytt resultat." :
                result.KeepsDirection ? (result.Median < 0 ? "B" : "A") + " är högre enligt medianen, oavsett vem vi tar bort." :
                "Medianen kan bli noll eller byta tecken beroende på vem vi tar bort.";
            layout.Controls.Add(Line(answer, bold, Navy, Rail), 0, 3);
            layout.Controls.Add(Table(), 0, 4);
            string units = result.Unit == "pe" ? "Enheten pe betyder procentenheter." : "Uttrycket mäts i log₂(CPM + 1).";
            string note = "Vi sorterar skillnaderna A − B och tar det mittersta värdet, eller snittet av de två i mitten. " +
                "I sista kolumnen gör vi om det utan personen på raden. Varje person väger lika. " + units +
                " Intervallet visar hur medianen ändras. Det mäter inte statistisk säkerhet och bevisar ingen orsak.";
            layout.Controls.Add(Line(note, normal, Ink, Color.White), 0, 5);
            layout.Controls.Add(Buttons(), 0, 6);
            layout.ResumeLayout();
            Controls.Add(layout);
        }

        Label Line(string text, Font font, Color fore, Color back)
        {
            return new Label { Text = text, Font = font, ForeColor = fore, BackColor = back,
                Padding = new Padding(U(10), 0, U(7), 0), Dock = DockStyle.Fill, Margin = Padding.Empty,
                AutoEllipsis = true, UseMnemonic = false, TextAlign = ContentAlignment.MiddleLeft };
        }

        static string Signed(double value)
        {
            if (value != 0 && Math.Abs(value) < .005) return value.ToString("+0.###E+0;-0.###E+0", CultureInfo.GetCultureInfo("sv-SE"));
            return Formats.Signed(value).Replace('-', '−');
        }

        Control Summary()
        {
            var box = new TableLayoutPanel { Dock = DockStyle.Fill, Margin = Padding.Empty,
                BackColor = Rule, Padding = new Padding(0, 1, 0, 1), ColumnCount = 3, RowCount = 2 };
            foreach (int share in new[] { 39, 22, 39 }) box.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, share));
            box.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
            box.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
            string[] titles = { "Antal personer", "Median A − B", "Median utan en i taget" };
            string[] numbers = {
                "A högre " + result.HigherA + "   B högre " + result.HigherB + "   Lika " + result.Equal,
                Signed(result.Median) + " " + result.Unit,
                Signed(result.MinWithout) + " till " + Signed(result.MaxWithout) + " " + result.Unit
            };
            for (int col = 0; col < 3; col++)
            {
                var title = Line(titles[col], bold, Ink, Rail);
                var value = Line(numbers[col], col == 0 ? normal : mono, Ink, Color.White);
                title.Margin = value.Margin = new Padding(0, 0, col < 2 ? 1 : 0, 0);
                box.Controls.Add(title, col, 0);
                box.Controls.Add(value, col, 1);
            }
            return box;
        }

        DataGridView Table()
        {
            var grid = new DataGridView {
                AccessibleName = "Skillnad per person och median när en person utelämnas",
                Dock = DockStyle.Fill, Margin = new Padding(U(8), 0, U(8), U(5)),
                BorderStyle = BorderStyle.FixedSingle, BackgroundColor = Color.White, GridColor = Color.FromArgb(219, 227, 236),
                ReadOnly = true, VirtualMode = true, AllowUserToAddRows = false, AllowUserToDeleteRows = false,
                AllowUserToResizeRows = false, RowHeadersVisible = false, MultiSelect = false,
                EnableHeadersVisualStyles = false, SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
                ColumnHeadersHeightSizeMode = DataGridViewColumnHeadersHeightSizeMode.DisableResizing,
                ColumnHeadersHeight = U(31), ClipboardCopyMode = DataGridViewClipboardCopyMode.EnableAlwaysIncludeHeaderText
            };
            grid.RowTemplate.Height = U(25);
            grid.DefaultCellStyle = new DataGridViewCellStyle {
                Font = mono, ForeColor = Ink, BackColor = Color.White, Padding = new Padding(U(4), 0, U(4), 0),
                SelectionBackColor = Color.FromArgb(215, 233, 250), SelectionForeColor = Ink,
                Alignment = DataGridViewContentAlignment.MiddleRight
            };
            grid.AlternatingRowsDefaultCellStyle.BackColor = Color.FromArgb(248, 250, 252);
            grid.ColumnHeadersDefaultCellStyle = new DataGridViewCellStyle {
                Font = normal, BackColor = Rail, ForeColor = Ink, SelectionBackColor = Rail,
                Alignment = DataGridViewContentAlignment.MiddleRight, WrapMode = DataGridViewTriState.True
            };
            string value = result.Unit == "pe" ? " %" : " log₂";
            string unit = " " + result.Unit;
            string[] headers = { "Person", "A" + value, "B" + value, "A−B" + unit, "B högre | A högre", "Median utan ID" + unit };
            int[] widths = { 11, 13, 13, 15, 22, 26 };
            for (int i = 0; i < headers.Length; i++)
            {
                var column = new DataGridViewTextBoxColumn { HeaderText = headers[i], FillWeight = widths[i],
                    SortMode = DataGridViewColumnSortMode.NotSortable, MinimumWidth = U(55) };
                if (i == 0 || i == 4) column.DefaultCellStyle.Alignment = column.HeaderCell.Style.Alignment =
                    i == 0 ? DataGridViewContentAlignment.MiddleLeft : DataGridViewContentAlignment.MiddleCenter;
                if (i == 1 || i == 2) column.DefaultCellStyle.ForeColor = column.HeaderCell.Style.ForeColor = i == 1 ? Blue : Amber;
                grid.Columns.Add(column);
            }
            grid.CellValueNeeded += delegate(object sender, DataGridViewCellValueEventArgs e) {
                var row = result.Rows[e.RowIndex];
                switch (e.ColumnIndex)
                {
                    case 0: e.Value = row.Id; break;
                    case 1: e.Value = Formats.Num(row.A); break;
                    case 2: e.Value = Formats.Num(row.B); break;
                    case 3: e.Value = Signed(row.Delta); break;
                    case 5: e.Value = Signed(row.Without); break;
                }
            };
            grid.CellPainting += PaintDifference;
            grid.RowCount = result.Rows.Count;
            return grid;
        }

        void PaintDifference(object sender, DataGridViewCellPaintingEventArgs e)
        {
            if (e.RowIndex < 0 || e.ColumnIndex != 4) return;
            e.Paint(e.ClipBounds, DataGridViewPaintParts.Background | DataGridViewPaintParts.SelectionBackground |
                DataGridViewPaintParts.Border);
            Rectangle r = e.CellBounds;
            double delta = result.Rows[e.RowIndex].Delta;
            int mid = r.X + r.Width / 2, y = r.Y + r.Height / 2, radius = U(3);
            int offset = limit > 0 ? (int)Math.Round((r.Width / 2 - U(11)) * delta / limit) : 0;
            using (Pen axis = new Pen(Rule)) e.Graphics.DrawLine(axis, mid, r.Top, mid, r.Bottom - 1);
            using (Pen pen = new Pen(delta == 0 ? Color.Gray : delta > 0 ? Blue : Amber, U(2)))
            {
                e.Graphics.DrawLine(pen, mid, y, mid + offset, y);
                using (Brush brush = new SolidBrush(pen.Color))
                    e.Graphics.FillEllipse(brush, mid + offset - radius, y - radius, radius * 2, radius * 2);
            }
            e.Handled = true;
        }

        Control Buttons()
        {
            var bar = new TableLayoutPanel { ColumnCount = 3, RowCount = 1, Dock = DockStyle.Fill,
                Margin = Padding.Empty, Padding = new Padding(U(10), U(5), U(8), U(5)) };
            bar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, U(144)));
            bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, U(87)));
            status.Text = "Endast forskning. Ej för diagnos.";
            status.TextAlign = ContentAlignment.MiddleLeft;
            status.Dock = DockStyle.Fill;
            status.AutoEllipsis = true;
            var save = new Button { Text = "&Exportera CSV…", Dock = DockStyle.Fill, UseVisualStyleBackColor = true };
            save.Click += Save;
            var close = new Button { Text = "&Stäng", Dock = DockStyle.Fill, DialogResult = DialogResult.Cancel, UseVisualStyleBackColor = true };
            CancelButton = close;
            bar.Controls.Add(status, 0, 0);
            bar.Controls.Add(save, 1, 0);
            bar.Controls.Add(close, 2, 0);
            return bar;
        }

        void Save(object sender, EventArgs e)
        {
            using (var dialog = new SaveFileDialog {
                Title = "Spara känslighetsanalysen", Filter = "CSV-fil (*.csv)|*.csv", DefaultExt = "csv",
                AddExtension = true, OverwritePrompt = true, FileName = "RollKontakt-Alpha.csv", RestoreDirectory = true
            })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                try
                {
                    File.WriteAllText(dialog.FileName, result.Export(), new UTF8Encoding(true));
                    status.Text = "CSV sparad. Endast för forskning.";
                }
                catch (Exception error)
                {
                    if (!(error is IOException || error is UnauthorizedAccessException || error is ArgumentException ||
                        error is NotSupportedException || error is System.Security.SecurityException)) throw;
                    status.Text = "CSV kunde inte sparas.";
                    MessageBox.Show(this, "Stäng filen om den är öppen eller välj en annan mapp.\r\n\r\n" + error.Message,
                        status.Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            }
        }

        protected override void Dispose(bool disposing)
        {
            base.Dispose(disposing);
            if (disposing) { normal.Dispose(); bold.Dispose(); mono.Dispose(); heading.Dispose(); }
        }
    }
}
