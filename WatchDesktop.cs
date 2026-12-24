using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace SVNRiskGuard
{
    // One UI thread for all watches. Carbon & Emerald Aegis Studio desktop cards.
    internal sealed class WatchDesktop : Form
    {
        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        readonly Dictionary<string, WatchCard> cards = new Dictionary<string, WatchCard>();
        readonly FlowLayoutPanel stack = new FlowLayoutPanel();
        readonly float dpiScale;
        readonly int cardWidth;
        readonly int cardHeight;
        readonly int cardGap;

        readonly Font fontStatus = new Font("Microsoft YaHei UI", 8.5f, FontStyle.Bold);
        readonly Font fontRepo = new Font("Microsoft YaHei UI", 11.5f, FontStyle.Bold);
        readonly Font fontMeta = new Font("Consolas", 9f, FontStyle.Regular);
        readonly Font fontSummary = new Font("Microsoft YaHei UI", 9f, FontStyle.Regular);
        readonly Font fontClose = new Font("Segoe UI", 10.5f, FontStyle.Regular);

        static readonly Color ColBackdrop = Color.FromArgb(11, 13, 17);       // #0B0D11
        static readonly Color ColSurface = Color.FromArgb(22, 26, 35);        // #161A23
        static readonly Color ColBorder = Color.FromArgb(40, 47, 61);         // #282F3D
        static readonly Color ColHover = Color.FromArgb(34, 41, 56);          // #222938
        static readonly Color ColTextPrimary = Color.FromArgb(243, 245, 248); // #F3F5F8
        static readonly Color ColTextMeta = Color.FromArgb(154, 164, 181);    // #9AA4B5
        static readonly Color ColTextSummary = Color.FromArgb(209, 216, 227);
        static readonly Color ColAccentNew = Color.FromArgb(129, 140, 248);   // #818CF8 Indigo
        static readonly Color ColAccentSync = Color.FromArgb(16, 185, 129);   // #10B981 Emerald

        bool disconnected;

        sealed class WatchCard : Panel
        {
            public Color AccentColor = ColAccentNew;
            public Label StatusLabel;
            public Label RepoLabel;
            public Label AuthorLabel;
            public Label SummaryLabel;
            public int Radius;
            public int BarInset;
            public int BarWidth;

            public WatchCard()
            {
                DoubleBuffered = true;
            }

            protected override void OnPaint(PaintEventArgs e)
            {
                e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
                var rect = new Rectangle(0, 0, Width - 1, Height - 1);
                using (var path = RoundedPath(rect, Radius))
                using (var fill = new SolidBrush(ColSurface))
                using (var border = new Pen(ColBorder, 1f))
                {
                    e.Graphics.FillPath(fill, path);
                    e.Graphics.DrawPath(border, path);
                }

                // Subtle inset vertical accent pill
                var barRect = new Rectangle(BarInset, BarInset + 3, BarWidth, Height - (BarInset + 3) * 2);
                using (var barPath = RoundedPath(barRect, BarWidth))
                using (var barBrush = new SolidBrush(AccentColor))
                {
                    e.Graphics.FillPath(barBrush, barPath);
                }
            }

            static GraphicsPath RoundedPath(Rectangle r, int radius)
            {
                int d = Math.Max(2, Math.Min(radius * 2, Math.Min(r.Width, r.Height)));
                var path = new GraphicsPath();
                path.AddArc(r.X, r.Y, d, d, 180, 90);
                path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
                path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
                path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
                path.CloseFigure();
                return path;
            }
        }

        protected override bool ShowWithoutActivation { get { return true; } }
        protected override CreateParams CreateParams
        {
            get
            {
                var cp = base.CreateParams;
                cp.ExStyle |= 0x08000000 | 0x80 | 0x8; // WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
                return cp;
            }
        }

        WatchDesktop()
        {
            using (var g = CreateGraphics())
                dpiScale = Math.Max(1.0f, Math.Min(2.25f, g.DpiX / 96f));

            cardWidth = S(392);
            cardHeight = S(148);
            cardGap = S(8);

            Text = "SVN Risk Guard · 提交提醒";
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = ColBackdrop;
            DoubleBuffered = true;

            stack.FlowDirection = FlowDirection.TopDown;
            stack.WrapContents = false;
            stack.AutoScroll = true;
            stack.BackColor = ColBackdrop;
            stack.Dock = DockStyle.Fill;
            stack.Padding = new Padding(0);
            Controls.Add(stack);
        }

        int S(int logicalPx) { return Math.Max(1, (int)Math.Round(logicalPx * dpiScale)); }

        void ApplyRoundedWindow()
        {
            try
            {
                int pref = 2; // DWMWCP_ROUND
                DwmSetWindowAttribute(Handle, 33, ref pref, sizeof(int));
            }
            catch { }
        }

        void ArrangeCards()
        {
            if (cards.Count == 0)
            {
                Hide();
                if (disconnected) Application.ExitThread();
                return;
            }
            var area = Screen.PrimaryScreen.WorkingArea;
            int totalH = cards.Count * (cardHeight + cardGap) - cardGap;
            int maxH = area.Height - S(40);
            int h = Math.Min(totalH, maxH);
            int w = cardWidth + (totalH > maxH ? SystemInformation.VerticalScrollBarWidth : 0);
            int margin = S(18);
            Bounds = new Rectangle(area.Right - w - margin, area.Bottom - h - margin, w, h);
            ApplyRoundedWindow();
            if (!Visible) Show();
            TopMost = true;
        }

        Label MakeLabel(Panel p, int x, int y, int width, int height, Font font, Color color)
        {
            var label = new Label
            {
                Font = font,
                ForeColor = color,
                BackColor = Color.Transparent,
                UseMnemonic = false,
                AutoEllipsis = true,
                TextAlign = ContentAlignment.MiddleLeft,
                Bounds = new Rectangle(x, y, width, height),
            };
            p.Controls.Add(label);
            return label;
        }

        void RemoveCard(string key)
        {
            WatchCard panel;
            if (!cards.TryGetValue(key, out panel)) return;
            cards.Remove(key);
            stack.Controls.Remove(panel);
            panel.Dispose();
            ArrangeCards();
        }

        WatchCard CreateCard(string key)
        {
            string name = @"Local\SVNRiskGuard.Watch." + key;
            var replace = new EventWaitHandle(false, EventResetMode.AutoReset, name + ".replace");
            var owner = new Mutex(false, name + ".owner");
            bool acquired = false;
            try
            {
                acquired = owner.WaitOne(0);
                if (!acquired)
                {
                    replace.Set();
                    acquired = owner.WaitOne(1500);
                }
            }
            catch (AbandonedMutexException) { acquired = true; }
            if (!acquired)
            {
                owner.Dispose();
                replace.Dispose();
                return null;
            }
            replace.Reset();

            var p = new WatchCard
            {
                Width = cardWidth,
                Height = cardHeight,
                Margin = new Padding(0, 0, 0, cardGap),
                BackColor = ColBackdrop,
                Radius = S(12),
                BarInset = S(10),
                BarWidth = S(3),
            };

            int lx = S(23);
            int contentW = cardWidth - lx - S(16);

            p.StatusLabel = MakeLabel(p, lx, S(12), contentW - S(40), S(22), fontStatus, ColAccentNew);
            p.RepoLabel = MakeLabel(p, lx, S(36), contentW, S(28), fontRepo, ColTextPrimary);
            p.AuthorLabel = MakeLabel(p, lx, S(65), contentW, S(22), fontMeta, ColTextMeta);
            p.SummaryLabel = MakeLabel(p, lx, S(90), contentW, S(44), fontSummary, ColTextSummary);
            p.SummaryLabel.TextAlign = ContentAlignment.TopLeft;

            var close = new Label
            {
                Text = "×",
                AccessibleName = "关闭提交提醒",
                Font = fontClose,
                ForeColor = ColTextMeta,
                BackColor = ColSurface,
                TextAlign = ContentAlignment.MiddleCenter,
                Bounds = new Rectangle(cardWidth - S(38), S(10), S(26), S(26)),
                Cursor = Cursors.Hand,
            };
            close.MouseEnter += delegate { close.BackColor = ColHover; close.ForeColor = ColTextPrimary; };
            close.MouseLeave += delegate { close.BackColor = ColSurface; close.ForeColor = ColTextMeta; };
            close.Click += delegate { RemoveCard(key); };

            var transfer = new System.Windows.Forms.Timer { Interval = 200 };
            transfer.Tick += delegate
            {
                if (disconnected && replace.WaitOne(0)) RemoveCard(key);
            };
            p.Disposed += delegate
            {
                transfer.Dispose();
                replace.Dispose();
                try { owner.ReleaseMutex(); } catch { }
                owner.Dispose();
            };
            transfer.Start();
            p.Controls.Add(close);
            cards.Add(key, p);
            stack.Controls.Add(p);
            return p;
        }

        bool Accept(string[] fields)
        {
            string action = fields[0], key = fields[1];
            WatchCard p;
            if (!cards.TryGetValue(key, out p))
            {
                if (action != "show") return true;
                p = CreateCard(key);
                if (p == null) return false;
            }
            bool synced = action == "sync";
            Color accent = synced ? ColAccentSync : ColAccentNew;
            p.AccentColor = accent;
            p.StatusLabel.ForeColor = accent;
            p.StatusLabel.Text = synced ? "●  已同步此提交" : "●  SVN 有新提交";
            if (!synced)
            {
                string[] body = fields[3].Split(new char[] { '\n' }, 2);
                p.RepoLabel.Text = fields[2];
                p.AuthorLabel.Text = body[0];
                p.SummaryLabel.Text = body.Length > 1 ? body[1] : "";
            }
            if (action == "show")
            {
                stack.Controls.SetChildIndex(p, 0);
                ArrangeCards();
                stack.ScrollControlIntoView(p);
            }
            p.Invalidate();
            p.Refresh();
            return true;
        }

        void ReadPipe()
        {
            try
            {
                using (var input = new StreamReader(Console.OpenStandardInput(), Encoding.ASCII))
                using (var output = new StreamWriter(Console.OpenStandardOutput(), Encoding.ASCII))
                {
                    output.AutoFlush = true;
                    string line;
                    while ((line = input.ReadLine()) != null)
                    {
                        var fields = line.Split('|');
                        if (fields.Length != 4) break;
                        for (int i = 0; i < fields.Length; i++)
                            fields[i] = Encoding.UTF8.GetString(Convert.FromBase64String(fields[i]));
                        bool accepted = (bool)Invoke((Func<bool>)(() => Accept(fields)));
                        output.WriteLine(accepted ? "ok" : "busy");
                    }
                }
            }
            catch (IOException) { }
            catch (InvalidOperationException) { }
            finally
            {
                try
                {
                    BeginInvoke((Action)(() =>
                    {
                        disconnected = true;
                        if (cards.Count == 0) Application.ExitThread();
                    }));
                }
                catch { }
            }
        }

        internal static void RunDesktop()
        {
            using (var form = new WatchDesktop())
            {
                var handle = form.Handle;
                new Thread(form.ReadPipe) { IsBackground = true }.Start();
                Application.Run();
            }
        }
    }
}
