using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.Windows.Forms;

namespace RollKontakt
{
    // The saved t-SNE coordinates never change with the camera, gene or selected pair.
    internal sealed class CellMap : Control
    {
        private static readonly Color Ink = Color.FromArgb(18, 38, 60);
        private static readonly Color Muted = Color.FromArgb(135, 153, 172);
        private static readonly Color Violet = Color.FromArgb(124, 58, 237);
        private static readonly Color[] Clusters = {
            Color.FromArgb(0,114,178), Color.FromArgb(213,94,0), Color.FromArgb(0,139,111),
            Color.FromArgb(166,79,153), Color.FromArgb(217,155,6), Color.FromArgb(80,73,166),
            Color.FromArgb(57,155,201)
        };
        private static readonly CultureInfo Swedish = CultureInfo.GetCultureInfo("sv-SE");
        private const TextFormatFlags TextStyle = TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix |
            TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.SingleLine;

        private sealed class Dot
        {
            internal double X, Y, Z, Depth;
            internal PointF Screen;
            internal int Group, Sample, Cluster;
            internal bool Both, Bright;
            internal string Gene, Tip;
        }

        private readonly Timer spin = new Timer { Interval = 33 };
        private readonly ToolTip tips = new ToolTip { InitialDelay = 180, ReshowDelay = 60, AutoPopDelay = 7000 };
        private readonly List<Dot> dots = new List<Dot>();
        private ViewData data;
        private string studyKey, mode = "cluster", shownTip;
        private string[] labels = new string[0];
        private Color[] colors = new Color[0];
        private Rectangle[] keys = new Rectangle[0];
        private int[] counts = new int[0];
        private int active = -1;
        private bool dragging;
        private Point start;
        private double azimuth, elevation, zoom = 1, startAzimuth, startElevation;
        private double sinA, cosA, sinE, cosE, scale;
        private float cx, cy;
        private int chartHeight;
        private bool HasMap { get { return data != null && data.Map != null; } }
        public bool IsSpinning { get { return spin.Enabled; } }
        public event Action<string> GenePicked;
        public event Action SpinChanged;

        public CellMap()
        {
            SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint |
                ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true);
            BackColor = Color.White;
            TabStop = true;
            AccessibleName = "Roterbart 3D-diagram";
            AccessibleDescription = "Dra eller tryck på piltangenterna för att rotera. Zooma med plus och minus. Home återställer kameran. Siffertangenterna framhäver grupper.";
            Cursor = Cursors.SizeAll;
            spin.Tick += delegate { if (Visible) { azimuth += .012; Invalidate(); } };
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) { spin.Dispose(); tips.Dispose(); }
            base.Dispose(disposing);
        }

        public void Bind(ViewData view)
        {
            HideTip();
            bool changed = view == null || studyKey != view.StudyKey || HasMap != (view.Map != null);
            data = view;
            dots.Clear();
            if (changed)
            {
                studyKey = view == null ? null : view.StudyKey;
                active = -1;
                mode = HasMap ? "cluster" : "sample";
                ResetCamera();
            }
            if (view == null || view.Genes == null || view.Genes.Count == 0 || String.IsNullOrEmpty(view.Gene))
            {
                StopSpin();
                keys = new Rectangle[0];
                Invalidate();
                return;
            }
            if (HasMap) LoadCells(); else LoadGenes();
            Normalize();
            Recolor();
        }

        private void LoadCells()
        {
            CellProjection map = data.Map;
            int bits = 0;
            foreach (string name in data.Gene.Split('+'))
            {
                int bit = Array.IndexOf(map.genes, name.Trim());
                if (bit < 0 || bit >= 31) { bits = 0; break; }
                bits |= 1 << bit;
            }
            foreach (var side in map.groups)
            foreach (var row in side.Value)
            {
                string id = row.Key, tissue = side.Key == "T" ? "Tumör" : "Normal hud";
                int sample = side.Key[0] == data.Mode[0] && id == data.AId ? 0 :
                             side.Key[0] == data.Mode[1] && id == data.BId ? 1 : 2;
                int[] clusters = map.clusters[side.Key][id];
                double[] xyz = row.Value;
                for (int i = 0; i < xyz.Length; i += 4)
                {
                    bool both = bits > 0 && ((int)xyz[i+3] & bits) == bits;
                    int cluster = clusters[i/4];
                    dots.Add(new Dot {
                        X = xyz[i], Y = xyz[i+1], Z = xyz[i+2], Cluster = cluster, Sample = sample, Both = both,
                        Tip = (sample == 0 ? "A · " : sample == 1 ? "B · " : "") + id + " · " + tissue +
                            " · K" + (cluster+1) + Environment.NewLine + data.Gene +
                            (bits == 0 ? " · Saknas i kartan" : both ? " · Båda RNA uppmätta" : " · Ej båda RNA uppmätta")
                    });
                }
            }
        }

        // No projection in this study. Each point represents one gene or gene pair.
        private void LoadGenes()
        {
            if (data.Matrix == null || data.Matrix.Count == 0) return;
            double[] values = new double[data.Matrix.Count];
            string unit = data.Study.bulk ? " log₂(CPM + 1)" : " %";
            foreach (GeneRow gene in data.Genes)
            {
                for (int i = 0; i < values.Length; i++) values[i] = data.Matrix[i].Value(gene.Name);
                Array.Sort(values);
                double median = (values[(values.Length-1)/2] + values[values.Length/2]) / 2;
                dots.Add(new Dot {
                    X = gene.A, Y = gene.B, Z = median, Gene = gene.Name,
                    Group = gene.A > gene.B ? 0 : gene.A < gene.B ? 1 : 2,
                    Tip = gene.Name + Environment.NewLine + String.Format(Swedish,
                        "A {0:F2} · B {1:F2} · Median {2:F2}{3}", gene.A, gene.B, median, unit)
                });
            }
        }

        private void Normalize()
        {
            if (dots.Count == 0) return;
            double minX = Double.MaxValue, minY = minX, minZ = minX;
            double maxX = Double.MinValue, maxY = maxX, maxZ = maxX;
            foreach (Dot d in dots)
            {
                minX = Math.Min(minX, d.X); minY = Math.Min(minY, d.Y); minZ = Math.Min(minZ, d.Z);
                maxX = Math.Max(maxX, d.X); maxY = Math.Max(maxY, d.Y); maxZ = Math.Max(maxZ, d.Z);
            }
            // A common divisor preserves the relative distances on all three axes.
            double span = Math.Max(1e-6, HasMap ? Math.Max(maxX-minX, Math.Max(maxY-minY, maxZ-minZ)) :
                Math.Max(maxX, Math.Max(maxY, maxZ)));
            double x = HasMap ? minX+maxX : span, y = HasMap ? minY+maxY : span, z = HasMap ? minZ+maxZ : span;
            foreach (Dot d in dots)
            {
                d.X = (2*d.X - x)/span; d.Y = (2*d.Y - y)/span; d.Z = (2*d.Z - z)/span;
            }
        }

        public void SetColorMode(string value)
        {
            if (!HasMap || (value != "cluster" && value != "sample" && value != "gene")) return;
            mode = value;
            active = -1;
            Recolor();
        }

        private void Recolor()
        {
            colors = new[] { data.ColorA, data.ColorB, Muted };
            if (!HasMap) labels = new[] { "A > B", "B > A", "A = B" };
            else if (mode == "cluster")
            {
                labels = new[] { "K1", "K2", "K3", "K4", "K5", "K6", "K7" };
                colors = Clusters;
            }
            else if (mode == "sample") labels = new[] { "Prov A", "Prov B", "Övriga" };
            else { labels = new[] { "Båda RNA", "Övriga" }; colors = new[] { Violet, Muted }; }
            counts = new int[colors.Length];
            keys = new Rectangle[colors.Length];
            foreach (Dot d in dots)
            {
                if (HasMap) d.Group = mode == "cluster" ? d.Cluster : mode == "sample" ? d.Sample : d.Both ? 0 : 1;
                counts[d.Group]++;
            }
            if (active >= 0 && (active >= counts.Length || counts[active] == 0)) active = -1;
            Invalidate();
        }

        public void ResetCamera()
        {
            StopSpin();
            azimuth = HasMap ? .2 : -.53;
            elevation = HasMap ? .55 : .32;
            zoom = 1;
            Invalidate();
        }

        public void ZoomBy(double factor)
        {
            if (!(factor > 0)) return;
            HideTip();
            zoom = Math.Max(.35, Math.Min(8, zoom * factor));
            Invalidate();
        }

        public void ToggleSpin()
        {
            if (dots.Count == 0) return;
            HideTip();
            spin.Enabled = !spin.Enabled;
            if (SpinChanged != null) SpinChanged();
        }

        public void StopSpin()
        {
            if (!spin.Enabled) return;
            spin.Stop();
            if (SpinChanged != null) SpinChanged();
        }

        private PointF Project(double x, double y, double z, out double depth)
        {
            double u = x*cosA + z*sinA, v = z*cosA - x*sinA;
            depth = v*cosE + y*sinE;
            double distance = scale*4.8/(4.8-depth);
            return new PointF(cx + (float)(u*distance), cy + (float)((v*sinE-y*cosE)*distance));
        }

        private PointF Project(double x, double y, double z)
        {
            double depth;
            return Project(x, y, z, out depth);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Graphics g = e.Graphics;
            if (dots.Count == 0)
            {
                TextRenderer.DrawText(g, "Inga punkter att visa", Font, ClientRectangle, Ink, TextStyle | TextFormatFlags.HorizontalCenter);
                return;
            }
            chartHeight = ClientSize.Height - Font.Height - 11;
            if (chartHeight < 8 || Width < 24) return;
            cx = ClientSize.Width / 2f; cy = chartHeight / 2f;
            cosA = Math.Cos(azimuth); sinA = Math.Sin(azimuth);
            cosE = Math.Cos(elevation); sinE = Math.Sin(elevation);
            scale = zoom * (HasMap ? Math.Min(Width*.42, chartHeight*.50) : Math.Min(Width*.29, chartHeight*.28));
            g.SmoothingMode = SmoothingMode.AntiAlias;
            DrawGrid(g);
            DrawPoints(g);
            if (HasMap && chartHeight > 110 && Width > 200) DrawOrientation(g);
            DrawLegend(g);
            if (Focused && ShowFocusCues) ControlPaint.DrawFocusRectangle(g, new Rectangle(1,1,Width-2,chartHeight-2));
        }

        private void DrawGrid(Graphics g)
        {
            double floor = HasMap ? -.85 : -1;
            using (Pen grid = new Pen(Color.FromArgb(220,229,238)))
            for (double i = -1; i <= 1; i += .25)
            {
                g.DrawLine(grid, Project(i,floor,-1), Project(i,floor,1));
                g.DrawLine(grid, Project(-1,floor,i), Project(1,floor,i));
            }
            if (HasMap) return;
            PointF origin = Project(-1,-1,-1);
            PointF[] ends = { Project(1,-1,-1), Project(-1,1,-1), Project(-1,-1,1) };
            using (Pen axis = new Pen(Muted))
            for (int i = 0; i < ends.Length; i++)
            {
                PointF p = ends[i];
                g.DrawLine(axis, origin, p);
                if (p.X < 0 || p.X >= Width || p.Y < 0 || p.Y >= chartHeight) continue;
                int y = Math.Max(0, Math.Min(chartHeight-Font.Height, (int)p.Y+(i == 1 ? -Font.Height-3 : 3)));
                int x = Math.Max(0, Math.Min(Width-62, (int)p.X-31));
                TextRenderer.DrawText(g, i == 0 ? "A" : i == 1 ? "B" : "Median", Font,
                    new Rectangle(x,y,62,Font.Height), i == 2 ? Ink : colors[i], TextStyle|TextFormatFlags.HorizontalCenter);
            }
        }

        private void DrawOrientation(Graphics g)
        {
            // This inset indicates the camera direction only. There is no physical length scale.
            PointF center = new PointF(45,chartHeight-42);
            using (Pen axis = new Pen(Muted,1.2f))
            for (int i = 0; i < 3; i++)
            {
                double u = i == 0 ? cosA : i == 2 ? sinA : 0;
                double v = i == 0 ? -sinA*sinE : i == 2 ? cosA*sinE : -cosE;
                g.DrawLine(axis, center, new PointF(center.X+(float)(u*23), center.Y+(float)(v*23)));
                if (u*u+v*v > .1)
                    TextRenderer.DrawText(g, "t"+(i+1), Font, new Rectangle((int)(center.X+u*34)-11,
                        (int)(center.Y+v*33)-Font.Height/2,22,Font.Height), Color.SlateGray, TextStyle|TextFormatFlags.HorizontalCenter);
            }
        }

        private static int DrawOrder(Dot a, Dot b)
        {
            return a.Bright == b.Bright ? a.Depth.CompareTo(b.Depth) : a.Bright.CompareTo(b.Bright);
        }

        private void DrawPoints(Graphics g)
        {
            bool cells = HasMap;
            foreach (Dot d in dots)
            {
                d.Screen = Project(d.X,d.Y,d.Z,out d.Depth);
                d.Bright = active >= 0 ? d.Group == active : !cells || mode == "cluster" ||
                    (mode == "sample" ? d.Sample < 2 : d.Both);
            }
            dots.Sort(DrawOrder);
            float size = (float)(Math.Max(1.35,Math.Min(3.1,Math.Min(Width,chartHeight)/210.0))*Math.Sqrt(zoom));
            Dot selected = null;
            using (SolidBrush brush = new SolidBrush(Ink))
            foreach (Dot d in dots)
            {
                float x = d.Screen.X, y = d.Screen.Y;
                if (x < 0 || y < 0 || x > Width || y >= chartHeight) continue;
                bool hit = cells && mode == "gene" && d.Bright && d.Both;
                int alpha = !d.Bright ? 75 : hit ? 255 : Math.Min(248, (int)(212 + d.Depth*36));
                float r = cells ? (float)(size*(hit ? 1.5 : d.Bright ? 1 : .8)*(1+.19*d.Depth)) : 4.5f;
                brush.Color = Color.FromArgb(alpha, d.Bright ? colors[d.Group] : Muted);
                g.FillEllipse(brush, x-r, y-r, 2*r, 2*r);
                if (hit && r >= 2.2f) g.DrawEllipse(Pens.White,x-r,y-r,2*r,2*r);
                if (!cells && d.Gene == data.Gene) selected = d;
            }
            if (selected != null)
            using (Pen ring = new Pen(Ink,1.6f))
                g.DrawEllipse(ring, selected.Screen.X-7, selected.Screen.Y-7, 14, 14);
        }

        private string Summary()
        {
            if (active >= 0) return labels[active] + " · " + counts[active].ToString("N0",Swedish) + (HasMap ? " celler i kartan" : " punkter");
            if (!HasMap) return (data.Study.bulk ? "En punkt per gen" : "En punkt per genpar") + " · Klicka för att välja";
            if (mode == "cluster") return "7 beräknade kluster · Dra för att rotera";
            if (mode == "sample") return String.Format(Swedish, "A {0:N0} · B {1:N0} celler i kartan",counts[0],counts[1]);
            return data.Gene + " · " + counts[0].ToString("N0",Swedish) + " träffar i kartan";
        }

        private void DrawLegend(Graphics g)
        {
            int top = chartHeight, height = ClientSize.Height - top;
            using (SolidBrush fill = new SolidBrush(Color.FromArgb(242,245,248))) g.FillRectangle(fill,0,top,Width,height);
            using (Pen line = new Pen(Color.FromArgb(183,195,207))) g.DrawLine(line,0,top,Width,top);
            int x = 4, cap = Math.Max(1,(Width-8)/labels.Length);
            for (int i = 0; i < labels.Length; i++)
            {
                int width = Math.Min(cap, TextRenderer.MeasureText(g,labels[i],Font,new Size(1000,height),
                    TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width+26);
                Rectangle key = new Rectangle(x,top+2,width,height-4);
                keys[i] = key;
                if (active == i)
                {
                    using (SolidBrush fill = new SolidBrush(Color.FromArgb(211,229,246))) g.FillRectangle(fill,key);
                    using (Pen line = new Pen(Muted)) g.DrawRectangle(line,key);
                }
                using (SolidBrush fill = new SolidBrush(colors[i])) g.FillEllipse(fill,x+5,top+height/2-4,9,9);
                if (width > 20) TextRenderer.DrawText(g,labels[i],Font,new Rectangle(x+18,top,width-19,height),counts[i] > 0 ? Ink : Color.Gray,TextStyle);
                x += width;
            }
            if (Width > x+54) TextRenderer.DrawText(g,Summary(),Font,new Rectangle(x+5,top,Width-x-12,height),
                Color.FromArgb(71,85,105),TextStyle|TextFormatFlags.Right);
        }

        private int LegendAt(Point p)
        {
            for (int i = 0; i < keys.Length; i++) if (keys[i].Contains(p)) return i;
            return -1;
        }

        private void Highlight(int index)
        {
            if (index < 0 || index >= counts.Length || counts[index] == 0) return;
            active = active == index ? -1 : index;
            HideTip(); Invalidate();
        }

        private Dot Nearest(Point p)
        {
            double best = 64;
            Dot hit = null;
            foreach (Dot d in dots)
            {
                double dx = p.X-d.Screen.X, dy = p.Y-d.Screen.Y;
                double distance = dx*dx + dy*dy;
                if (distance <= best) { best = distance; hit = d; }
            }
            return hit;
        }

        private void HideTip()
        {
            if (shownTip == null) return;
            tips.Hide(this);
            shownTip = null;
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button != MouseButtons.Left || dots.Count == 0) return;
            Focus(); HideTip();
            if (e.Y >= chartHeight) { Highlight(LegendAt(e.Location)); return; }
            StopSpin();
            start = e.Location; startAzimuth = azimuth; startElevation = elevation;
            dragging = true; Capture = true;
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            if (dots.Count == 0) return;
            if (dragging)
            {
                azimuth = startAzimuth + (e.X-start.X)*.009;
                elevation = startElevation + (e.Y-start.Y)*.009;
                Invalidate(); return;
            }
            int i = LegendAt(e.Location);
            Dot dot = e.Y < chartHeight && !IsSpinning ? Nearest(e.Location) : null;
            Cursor = i >= 0 || (dot != null && !HasMap) ? Cursors.Hand : e.Y >= chartHeight ? Cursors.Default : Cursors.SizeAll;
            string tip = i >= 0 ? labels[i]+" · "+counts[i].ToString("N0", Swedish)+" i vyn" : dot != null ? dot.Tip : e.Y >= chartHeight ? Summary() : null;
            if (tip == shownTip) return;
            HideTip();
            if (tip != null && IsHandleCreated && Visible)
            {
                shownTip = tip;
                tips.Show(tip, this, e.X+14, e.Y+17, 7000);
            }
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e);
            if (!dragging || e.Button != MouseButtons.Left) return;
            dragging = false; Capture = false;
            if (!HasMap && e.Y < chartHeight && Math.Abs(e.X-start.X) < 4 && Math.Abs(e.Y-start.Y) < 4)
            {
                Dot hit = Nearest(e.Location);
                if (hit != null && GenePicked != null) GenePicked(hit.Gene);
            }
        }

        protected override void OnMouseCaptureChanged(EventArgs e)
        {
            if (!Capture) dragging = false;
            base.OnMouseCaptureChanged(e);
        }

        protected override void OnMouseLeave(EventArgs e) { HideTip(); base.OnMouseLeave(e); }
        protected override void OnMouseWheel(MouseEventArgs e) { ZoomBy(Math.Pow(1.14,e.Delta/120.0)); base.OnMouseWheel(e); }
        protected override void OnGotFocus(EventArgs e) { base.OnGotFocus(e); Invalidate(); }
        protected override void OnLostFocus(EventArgs e) { base.OnLostFocus(e); HideTip(); Invalidate(); }

        protected override bool IsInputKey(Keys keyData)
        {
            switch (keyData & Keys.KeyCode)
            {
                case Keys.Left: case Keys.Right: case Keys.Up: case Keys.Down: case Keys.Home: return true;
                default: return base.IsInputKey(keyData);
            }
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);
            if (e.Handled || e.Alt || e.Control || dots.Count == 0) return;
            switch (e.KeyCode)
            {
                case Keys.Left: azimuth -= .13; break;
                case Keys.Right: azimuth += .13; break;
                case Keys.Up: elevation -= .13; break;
                case Keys.Down: elevation += .13; break;
                case Keys.Add: case Keys.Oemplus: ZoomBy(1.2); break;
                case Keys.Subtract: case Keys.OemMinus: ZoomBy(1/1.2); break;
                case Keys.Home: ResetCamera(); break;
                default:
                    int index = e.KeyValue - (int)Keys.D1;
                    if (index < 0 || index >= counts.Length) return;
                    Highlight(index); break;
            }
            e.SuppressKeyPress = true;
            StopSpin(); HideTip(); Invalidate();
        }
    }
}
