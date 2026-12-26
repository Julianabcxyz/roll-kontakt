using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.Windows.Forms;

namespace RollKontakt
{
    // GDI text keeps the small numeric labels sharp at Windows display scales.
    internal abstract class StudyChart : Control
    {
        protected static readonly Color Ink = Color.FromArgb(18, 38, 60);
        protected static readonly Color Muted = Color.FromArgb(71, 85, 105);
        protected static readonly Color Grid = Color.FromArgb(220, 229, 238);
        protected static readonly Color Axis = Color.FromArgb(135, 153, 175);
        protected static readonly CultureInfo Swedish = CultureInfo.GetCultureInfo("sv-SE");
        protected ViewData data;
        protected int selected, preview;
        protected float scale = 1;
        protected int Px(int n) { return (int)Math.Round(n * scale); }
        protected int FooterTop { get { return ClientSize.Height - Px(23); } }
        protected bool HasRows { get { return data != null && data.Genes != null && data.Genes.Count > 0; } }
        protected string Unit { get { return data.Study.bulk ? " log₂(CPM + 1)" : " %"; } }
        protected static string Number(double n) { return n.ToString("0.00", Swedish); }

        protected StudyChart()
        {
            SetStyle(ControlStyles.Selectable | ControlStyles.ResizeRedraw |
                ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint |
                ControlStyles.UserPaint, true);
            BackColor = Color.White;
            TabStop = true;
            AccessibleRole = AccessibleRole.Chart;
        }

        public virtual void Bind(ViewData view)
        {
            data = view;
            selected = preview = HasRows ? Math.Max(0, view.Genes.FindIndex(r => r.Name == view.Gene)) : 0;
            Invalidate();
        }

        protected static void TextAt(Graphics g, string text, Font font, Color color,
            Rectangle bounds, TextFormatFlags align = TextFormatFlags.Left)
        {
            if (bounds.Width < 1 || bounds.Height < 1) return;
            TextRenderer.DrawText(g, text, font, bounds, color, align | TextFormatFlags.NoPadding |
                TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            scale = g.DpiX / 96f;
            if (FooterTop < Px(42) || ClientSize.Width < Px(132)) return;
            using (Font mono = new Font("Consolas", 9f, FontStyle.Regular, GraphicsUnit.Point))
            using (Font small = new Font("Tahoma", 8.25f, FontStyle.Regular, GraphicsUnit.Point))
            {
                if (!HasRows)
                {
                    TextAt(g, "Inga träffar", small, Muted, ClientRectangle, TextFormatFlags.HorizontalCenter);
                    return;
                }
                string value = DrawPlot(g, mono, small);
                int w = ClientSize.Width, y = FooterTop;
                using (Brush b = new SolidBrush(Color.FromArgb(242, 245, 248)))
                    g.FillRectangle(b, 0, y, w, Height - y);
                using (Pen p = new Pen(Color.FromArgb(183, 195, 207))) g.DrawLine(p, 0, y, w, y);
                TextAt(g, value, mono, Ink, new Rectangle(Px(7), y, w - Px(14), Px(23)));
                if (Focused && ShowFocusCues)
                    ControlPaint.DrawFocusRectangle(g, new Rectangle(1, y + 1, w - 2, Height - y - 2));
            }
        }

        protected abstract string DrawPlot(Graphics g, Font mono, Font small);
        protected override void OnGotFocus(EventArgs e) { base.OnGotFocus(e); Invalidate(); }
        protected override void OnLostFocus(EventArgs e) { base.OnLostFocus(e); Invalidate(); }
        protected override bool IsInputKey(Keys keyData)
        {
            switch (keyData & Keys.KeyCode)
            {
                case Keys.Left: case Keys.Right: case Keys.Up: case Keys.Down:
                case Keys.Home: case Keys.End: case Keys.PageUp: case Keys.PageDown:
                case Keys.Enter: case Keys.Space: return true;
                default: return base.IsInputKey(keyData);
            }
        }
    }

    internal sealed class ExpressionMatrix : StudyChart
    {
        static readonly Color[] Ramp = {
            Color.FromArgb(237, 248, 246), Color.FromArgb(180, 228, 220), Color.FromArgb(89, 189, 181),
            Color.FromArgb(39, 136, 164), Color.FromArgb(49, 84, 147), Color.FromArgb(42, 33, 91)
        };
        readonly VScrollBar scroll = new VScrollBar { TabStop = false };
        int current, active, first, shown;
        Rectangle tiles;
        bool reveal;
        public event Action<string, string> Picked;

        public ExpressionMatrix()
        {
            AccessibleName = "Uttrycksmatris";
            AccessibleDescription = "Flytta med piltangenterna. Välj gen och eventuellt person med Enter.";
            Controls.Add(scroll);
            scroll.Visible = false;
            scroll.ValueChanged += delegate { first = scroll.Value; Invalidate(); };
        }

        public override void Bind(ViewData view)
        {
            base.Bind(view);
            active = current = HasRows ? Math.Max(0, view.Matrix.FindIndex(r => r.Active)) : 0;
            reveal = true;
            if (!HasRows) scroll.Visible = false;
        }

        // Colors are absolute within this view, including when filtering the columns.
        static Color Shade(double fraction)
        {
            double t = Math.Sqrt(Math.Min(1, Math.Max(0, fraction))) * (Ramp.Length - 1);
            int k = Math.Min(Ramp.Length - 2, (int)t);
            Color a = Ramp[k], b = Ramp[k + 1];
            t -= k;
            return Color.FromArgb((int)Math.Round(a.R + (b.R - a.R) * t),
                (int)Math.Round(a.G + (b.G - a.G) * t), (int)Math.Round(a.B + (b.B - a.B) * t));
        }

        int LeftOf(int col) { return tiles.Left + col * tiles.Width / data.Genes.Count; }
        int TopOf(int row) { return tiles.Top + (row - first) * tiles.Height / shown; }
        static string ShortId(string id)
        {
            int i = id.IndexOf('_');
            return i > 0 && id.StartsWith("GSM", StringComparison.Ordinal) ? id.Substring(i + 1) : id;
        }

        void SetViewport()
        {
            int count = data.Matrix.Count, h = FooterTop - Px(23);
            shown = Math.Max(1, Math.Min(count, h / Px(data.Paired ? 8 : 16)));
            if (data.Paired && shown >= 2) shown -= shown % 2;
            if (reveal)
            {
                if (current < first || current >= first + shown) first = current - shown / 2;
                reveal = false;
            }
            first = Math.Min(count - shown, Math.Max(0, first));
            if (data.Paired && shown >= 2) first -= first % 2;
            int right = Width - Px(7);
            scroll.Visible = shown < count;
            if (shown < count)
            {
                scroll.SetBounds(Width - scroll.Width, Px(20), scroll.Width, h);
                scroll.Maximum = count - 1;
                scroll.LargeChange = shown;
                scroll.SmallChange = data.Paired ? 2 : 1;
                scroll.Value = first;
                right -= scroll.Width;
            }
            int left = Math.Min(right / 3, Px(data.Paired ? 49 : 100));
            tiles = new Rectangle(left, Px(20), right - left, h);
        }

        protected override string DrawPlot(Graphics g, Font mono, Font small)
        {
            if (data.Matrix.Count == 0) return "Inga prover";
            SetViewport();
            bool compressed = data.Paired && tiles.Height < shown * Px(12);
            int n = data.Genes.Count, w = Width, top = Px(20);
            double max = Math.Max(1, Math.Ceiling(data.MatrixMax));
            int end = w - Px(34), start = end - Math.Min(Px(82), w / 6);
            string caption = data.Study.bulk ? "log₂(CPM + 1)" : "Dubbelpositiva (%)";
            if (data.Paired) caption += "   ·   A över B";
            TextAt(g, caption, small, Muted, new Rectangle(Px(7), 0, start - Px(25), top));
            TextAt(g, "0", mono, Muted, new Rectangle(start - Px(13), 0, Px(12), top));
            TextAt(g, max.ToString("0", Swedish), mono, Muted, new Rectangle(end + Px(5), 0, Px(29), top));
            using (SolidBrush brush = new SolidBrush(Color.White))
            {
                for (int x = start; x < end; x++)
                {
                    brush.Color = Shade((double)(x - start) / (end - start - 1));
                    g.FillRectangle(brush, x, Px(6), 1, Px(8));
                }
                for (int y = first; y < first + shown; y++)
                {
                    Specimen sample = data.Matrix[y];
                    int t = TopOf(y), h = TopOf(y + 1) - t;
                    int gap = data.Paired && sample.Slot == "B" ? Px(2) : 1;
                    Color slotColor = sample.Slot == "A" ? data.ColorA : data.ColorB;
                    if (sample.Active)
                    {
                        brush.Color = Color.FromArgb(222, 237, 251);
                        g.FillRectangle(brush, Px(3), t, tiles.Left - Px(5), h - 1);
                    }
                    if (sample.Slot == "A" || sample.Slot == "B")
                    {
                        if (compressed)
                        {
                            brush.Color = slotColor;
                            g.FillRectangle(brush, tiles.Left - Px(9), t, Px(5), h - gap);
                        }
                        else TextAt(g, sample.Slot, small, slotColor,
                            new Rectangle(tiles.Left - Px(14), t, Px(13), h));
                    }
                    for (int x = 0; x < n; x++)
                    {
                        int l = LeftOf(x), tw = LeftOf(x + 1) - l;
                        brush.Color = Shade(sample.Value(data.Genes[x].Name) / max);
                        g.FillRectangle(brush, l, t, Math.Max(1, tw - 1), h - gap);
                    }
                }
            }
            // Labels span each pair. Paint after backgrounds so the second row does not erase the ID.
            for (int y = first; y < first + shown; y++)
            {
                Specimen sample = data.Matrix[y];
                if (data.Paired && y > first && sample.Slot == "B") continue;
                int rows = data.Paired && sample.Slot == "A" && y + 1 < first + shown ? 2 : 1;
                TextAt(g, ShortId(sample.Id), mono, sample.Active ? Ink : Muted,
                    new Rectangle(Px(6), TopOf(y), tiles.Left - Px(compressed ? 16 : 21), TopOf(y + rows) - TopOf(y)));
            }
            using (Pen p = new Pen(Ink, Px(1)))
            {
                g.DrawRectangle(p, LeftOf(selected), tiles.Top, Math.Max(1, LeftOf(selected + 1) - LeftOf(selected) - 1), tiles.Height - 1);
                if (current >= first && current < first + shown)
                {
                    Rectangle r = Rectangle.FromLTRB(LeftOf(preview), TopOf(current), LeftOf(preview + 1) - 1, TopOf(current + 1) - 1);
                    if (r.Width > 3 && r.Height > 3)
                    {
                        g.DrawRectangle(p, r);
                        r.Inflate(-1, -1);
                        g.DrawRectangle(Pens.White, r);
                    }
                }
            }
            Specimen row = data.Matrix[current];
            string gene = data.Genes[preview].Name;
            string count = row.N.HasValue ? " (" + row.Raw(gene).ToString("0", Swedish) + "/" + row.N.Value + ")" : "";
            return gene + "  ·  " + ShortId(row.Id) + " " + row.Slot + "  ·  " + Number(row.Value(gene)) + Unit + count;
        }

        bool Inspect(Point point)
        {
            if (!HasRows || !tiles.Contains(point) || data.Matrix.Count == 0) return false;
            // Invert the floor-rounded cell boundaries used by LeftOf and TopOf.
            int col = ((point.X - tiles.Left + 1) * data.Genes.Count - 1) / tiles.Width;
            int row = first + ((point.Y - tiles.Top + 1) * shown - 1) / tiles.Height;
            if (row >= data.Matrix.Count) return false;
            if (col != preview || row != current) { current = row; preview = col; Invalidate(); }
            return true;
        }

        void Choose()
        {
            if (Picked == null || !HasRows || data.Matrix.Count == 0) return;
            Specimen specimen = data.Matrix[current];
            string name = data.Genes[preview].Name;
            Picked(name, data.Paired ? specimen.Id : null);
            // The host can sort and rebind on selection. Keep the clicked specimen in the readout.
            if (HasRows && data.Gene == name)
            {
                int y = data.Matrix.FindIndex(r => r.Id == specimen.Id && r.Side == specimen.Side);
                if (y >= 0) { current = y; reveal = true; Invalidate(); }
            }
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            Cursor = Inspect(e.Location) ? Cursors.Cross : Cursors.Default;
        }
        protected override void OnMouseLeave(EventArgs e)
        {
            base.OnMouseLeave(e);
            if (!Focused) { preview = selected; current = active; Invalidate(); }
        }
        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button == MouseButtons.Left && Inspect(e.Location)) { Focus(); Choose(); }
        }
        protected override void OnMouseWheel(MouseEventArgs e)
        {
            if (!HasRows || data.Matrix.Count <= shown) { base.OnMouseWheel(e); return; }
            first = Math.Max(0, Math.Min(data.Matrix.Count - shown, first - Math.Sign(e.Delta) * (data.Paired ? 2 : 3)));
            Inspect(e.Location);
            Invalidate();
        }
        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);
            if (!HasRows || data.Matrix.Count == 0 || e.Modifiers != Keys.None) return;
            switch (e.KeyCode)
            {
                case Keys.Up: current--; break;
                case Keys.Down: current++; break;
                case Keys.Left: preview--; break;
                case Keys.Right: preview++; break;
                case Keys.PageUp: current -= shown; break;
                case Keys.PageDown: current += shown; break;
                case Keys.Home: preview = 0; break;
                case Keys.End: preview = data.Genes.Count - 1; break;
                case Keys.Enter: case Keys.Space: Choose(); break;
                default: return;
            }
            preview = Math.Min(data.Genes.Count - 1, Math.Max(0, preview));
            current = Math.Min(data.Matrix.Count - 1, Math.Max(0, current));
            reveal = e.SuppressKeyPress = true;
            Invalidate();
        }
    }

    internal sealed class ComparisonPlot : StudyChart
    {
        PointF[] points = new PointF[0];
        public event Action<string> GenePicked;

        public ComparisonPlot()
        {
            AccessibleName = "Prov A × B";
            AccessibleDescription = "Välj en punkt med musen eller bläddra i genlistans ordning med piltangenterna och tryck Enter.";
        }

        public override void Bind(ViewData view)
        {
            base.Bind(view);
            points = new PointF[0];
        }

        protected override string DrawPlot(Graphics g, Font mono, Font small)
        {
            bool bulk = data.Study.bulk;
            double peak = .01;
            foreach (GeneRow gene in data.Genes) peak = Math.Max(peak, Math.Max(gene.A, gene.B));
            int count = FooterTop > Px(142) && Width > Px(310) ? 4 : 3;
            int power = bulk ? 1 : 2;
            double rawStep = peak / Math.Pow(count, power);
            double unit = Math.Pow(10, Math.Floor(Math.Log10(rawStep)));
            double step = unit * 10;
            foreach (double k in new double[] { 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10 })
                if (k * unit >= rawStep) { step = k * unit; break; }
            double ceiling = step * Math.Pow(count, power);
            if (!bulk) ceiling = Math.Min(100, ceiling);
            string suffix = "Ovanför linjen är B högre";
            string axisUnit = bulk ? " log₂" : " %";
            int labelWidth = TextRenderer.MeasureText(g, "A" + axisUnit + " →", mono, Size.Empty,
                TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width + Px(2);
            int x0 = Px(48), x1 = Width - labelWidth - Px(11), y0 = FooterTop - Px(21), y1 = Px(20);
            TextAt(g, "B" + axisUnit + " ↑", mono, data.ColorB, new Rectangle(Px(5), 0, labelWidth, Px(19)));
            TextAt(g, suffix, small, Muted, new Rectangle(labelWidth + Px(9), 0, Width - labelWidth - Px(16), Px(19)), TextFormatFlags.Right);
            TextAt(g, "A" + axisUnit + " →", mono, data.ColorA, new Rectangle(x1 + Px(5), y0 - Px(9), labelWidth, Px(18)));
            string format = ceiling < .2 ? "0.####" : ceiling < 1 ? "0.###" : "0.##";
            using (Pen grid = new Pen(Grid))
            using (Pen axis = new Pen(Axis, Px(1)))
            {
                for (int i = 0; i <= count; i++)
                {
                    double f = (double)i / count;
                    int x = x0 + (int)Math.Round((x1 - x0) * f), y = y0 - (int)Math.Round((y0 - y1) * f);
                    string label = (ceiling * Math.Pow(f, power)).ToString(format, Swedish);
                    g.DrawLine(grid, x, y1, x, y0);
                    g.DrawLine(grid, x0, y, x1, y);
                    TextAt(g, label, small, Muted, new Rectangle(0, y - Px(9), x0 - Px(6), Px(18)), TextFormatFlags.Right);
                    TextAt(g, label, small, Muted, new Rectangle(x - Px(25), y0 + Px(2), Px(50), Px(18)), TextFormatFlags.HorizontalCenter);
                }
                g.DrawLine(axis, x0, y0, x1, y0);
                g.DrawLine(axis, x0, y0, x0, y1);
                g.SmoothingMode = SmoothingMode.AntiAlias;
                axis.DashStyle = DashStyle.Dash;
                g.DrawLine(axis, x0, y0, x1, y1);
            }
            // One scale on both axes keeps the dashed line at equal measured values.
            points = new PointF[data.Genes.Count];
            for (int i = 0; i < points.Length; i++)
            {
                GeneRow row = data.Genes[i];
                double a = row.A / ceiling, b = row.B / ceiling;
                points[i] = new PointF(x0 + (float)((x1 - x0) * (bulk ? a : Math.Sqrt(a))),
                    y0 - (float)((y0 - y1) * (bulk ? b : Math.Sqrt(b))));
            }
            PointF mark = points[preview];
            using (Pen cross = new Pen(Muted) { DashStyle = DashStyle.Dash })
            {
                g.DrawLine(cross, x0, mark.Y, mark.X, mark.Y);
                g.DrawLine(cross, mark.X, mark.Y, mark.X, y0);
            }
            using (SolidBrush brush = new SolidBrush(Ink))
            using (Pen outline = new Pen(Ink, 1.7f * scale))
            {
                for (int i = 0; i < points.Length; i++)
                    if (i != selected && i != preview) Dot(g, i, 4 * scale, brush, Pens.White);
                Dot(g, selected, 5.5f * scale, brush, outline);
                if (preview != selected)
                {
                    outline.Color = Color.FromArgb(124, 58, 237);
                    Dot(g, preview, 5.5f * scale, brush, outline);
                }
            }
            g.SmoothingMode = SmoothingMode.None;
            GeneRow target = data.Genes[preview];
            string sign = bulk ? "" : " %";
            return target.Name + "  ·  A " + Number(target.A) + sign + "  ·  B " + Number(target.B) + Unit;
        }

        void Dot(Graphics g, int index, float radius, SolidBrush brush, Pen border)
        {
            PointF p = points[index];
            double delta = data.Genes[index].Delta;
            brush.Color = delta == 0 ? Axis : delta > 0 ? data.ColorA : data.ColorB;
            RectangleF circle = new RectangleF(p.X - radius, p.Y - radius, radius * 2, radius * 2);
            g.FillEllipse(brush, circle);
            g.DrawEllipse(border, circle);
        }

        int Hit(Point point)
        {
            float best = Px(9) * Px(9);
            int hit = -1;
            // If genes coincide, prefer the next one after the selection in list order.
            for (int i = 1; i <= points.Length; i++)
            {
                int index = (selected + i) % points.Length;
                float x = point.X - points[index].X, y = point.Y - points[index].Y;
                float d = x * x + y * y;
                if (d < best) { best = d; hit = index; }
            }
            return hit;
        }
        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            int hit = Hit(e.Location);
            Cursor = hit >= 0 ? Cursors.Hand : Cursors.Default;
            int index = hit >= 0 ? hit : selected;
            if (index != preview) { preview = index; Invalidate(); }
        }
        protected override void OnMouseLeave(EventArgs e)
        {
            base.OnMouseLeave(e);
            preview = selected;
            Invalidate();
        }
        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button != MouseButtons.Left) return;
            Focus();
            int hit = Hit(e.Location);
            if (hit >= 0 && GenePicked != null) GenePicked(data.Genes[hit].Name);
        }
        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);
            if (!HasRows || e.Modifiers != Keys.None) return;
            switch (e.KeyCode)
            {
                case Keys.Left: case Keys.Up: preview--; break;
                case Keys.Right: case Keys.Down: preview++; break;
                case Keys.Home: preview = 0; break;
                case Keys.End: preview = data.Genes.Count - 1; break;
                case Keys.Enter: case Keys.Space:
                    if (GenePicked != null) GenePicked(data.Genes[preview].Name);
                    break;
                default: return;
            }
            preview = Math.Min(data.Genes.Count - 1, Math.Max(0, preview));
            e.SuppressKeyPress = true;
            Invalidate();
        }
    }
}
