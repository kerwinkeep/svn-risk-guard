using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace SVNRiskGuard
{
    // One UI thread for all watch notifications. Carbon & Emerald Aegis Studio desktop cards.
    internal sealed class WatchDesktop : Form
    {
        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        const int PullCooldownSeconds = 30;
        const int PullQuietSeconds = 60;
        const int MaxResultCards = 3;
        const int SuccessAutoCloseMs = 8000;

        readonly Dictionary<string, WatchCard> cards = new Dictionary<string, WatchCard>();
        readonly List<WatchCard> cardOrder = new List<WatchCard>();
        readonly HashSet<string> activePullKeys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, PullNoticeState> pullHistory = new Dictionary<string, PullNoticeState>(StringComparer.OrdinalIgnoreCase);
        readonly CardViewport viewport = new CardViewport();
        readonly SlimScrollBar scrollBar = new SlimScrollBar();
        readonly ToolTip tip = new ToolTip();
        readonly WheelMessageFilter wheelFilter;

        readonly float dpiScale;
        readonly int cardWidth;
        readonly int commitCardHeight;
        readonly int resultSuccessHeight;
        readonly int resultErrorHeight;
        readonly int cardGap;
        readonly int scrollGutter;

        int scrollOffset;
        int maxScroll;
        int activePullCount;

        readonly Font fontStatus;
        readonly Font fontRepo;
        readonly Font fontMeta;
        readonly Font fontSummary;
        readonly Font fontFooter;
        readonly Font fontButton;

        static readonly Color ColBackdrop = Color.FromArgb(11, 13, 17);          // #0B0D11
        static readonly Color ColSurface = Color.FromArgb(22, 26, 35);           // #161A23
        static readonly Color ColBorder = Color.FromArgb(40, 47, 61);            // #282F3D
        static readonly Color ColTopGlow = Color.FromArgb(18, 255, 255, 255);
        static readonly Color ColDivider = Color.FromArgb(20, 255, 255, 255);
        static readonly Color ColCloseBg = Color.FromArgb(34, 41, 56);           // #222938
        static readonly Color ColCloseBorder = Color.FromArgb(58, 69, 92);       // #3A455C
        static readonly Color ColCloseIcon = Color.FromArgb(216, 224, 236);      // #D8E0EC
        static readonly Color ColCloseHoverBg = Color.FromArgb(68, 32, 43);      // #44202B
        static readonly Color ColCloseHoverBorder = Color.FromArgb(244, 63, 94); // #F43F5E
        static readonly Color ColCloseDownBg = Color.FromArgb(225, 29, 72);      // #E11D48
        static readonly Color ColTextPrimary = Color.FromArgb(243, 245, 248);    // #F3F5F8
        static readonly Color ColTextMeta = Color.FromArgb(154, 164, 181);       // #9AA4B5
        static readonly Color ColTextMuted = Color.FromArgb(108, 120, 142);      // #6C788E
        static readonly Color ColTextSummary = Color.FromArgb(203, 213, 225);    // #CBD5E1
        static readonly Color ColAccentNew = Color.FromArgb(129, 140, 248);      // #818CF8 Indigo
        static readonly Color ColAccentSync = Color.FromArgb(16, 185, 129);      // #10B981 Emerald
        static readonly Color ColAccentSyncHover = Color.FromArgb(5, 150, 105);  // #059669
        static readonly Color ColAccentSyncDown = Color.FromArgb(4, 120, 87);    // #047857
        static readonly Color ColAccentSyncText = Color.FromArgb(52, 211, 153);  // #34D399
        static readonly Color ColAccentSyncSoft = Color.FromArgb(21, 45, 40);    // #152D28
        static readonly Color ColAccentSyncBorder = Color.FromArgb(31, 98, 78);  // #1F624E
        static readonly Color ColAccentWarn = Color.FromArgb(245, 158, 11);      // #F59E0B Amber
        static readonly Color ColAccentWarnText = Color.FromArgb(251, 191, 36);  // #FBBF24
        static readonly Color ColAccentWarnSoft = Color.FromArgb(43, 36, 24);
        static readonly Color ColAccentWarnBorder = Color.FromArgb(107, 77, 26);
        static readonly Color ColAccentError = Color.FromArgb(244, 63, 94);      // #F43F5E Rose
        static readonly Color ColAccentErrorText = Color.FromArgb(251, 113, 133);// #FB7185
        static readonly Color ColAccentErrorSoft = Color.FromArgb(45, 25, 32);
        static readonly Color ColAccentErrorBorder = Color.FromArgb(110, 40, 58);

        static readonly Regex RxRevision = new Regex(
            @"(?:Updated to revision|At revision|更新到版本|版本)\s*(\d+)",
            RegexOptions.IgnoreCase | RegexOptions.Compiled);
        static readonly Regex RxChangeLine = new Regex(
            @"^[AUCDGR][AUCDGR ]{1,3}\s+\S",
            RegexOptions.Compiled);
        static readonly Regex RxConflictLine = new Regex(
            @"^(?:C\s|[A-Z ]C\s|Summary of conflicts|Tree conflicts|冲突摘要)",
            RegexOptions.IgnoreCase | RegexOptions.Compiled);
        static readonly Regex RxErrorCode = new Regex(@"\bE\d{6}\b", RegexOptions.Compiled);

        bool disconnected;

        enum ButtonTone
        {
            Primary,
            Warn,
            Error
        }

        sealed class PullNoticeState
        {
            public DateTime LastPopUtc;
            public string LastSignature;
            public string LastRevision;
            public bool LastFailed;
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

        sealed class CardViewport : Panel
        {
            public CardViewport()
            {
                DoubleBuffered = true;
                AutoScroll = false;
            }
        }

        sealed class SlimScrollBar : Control
        {
            int totalHeight;
            int viewportHeight;
            int offset;
            bool hovered;
            bool dragging;
            int dragStartY;
            int dragStartOffset;

            public event Action<int> ScrollRequested;

            public SlimScrollBar()
            {
                DoubleBuffered = true;
                SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
                BackColor = ColBackdrop;
                Cursor = Cursors.Hand;
            }

            public void SetMetrics(int totalH, int viewH, int scrollOffset)
            {
                totalHeight = Math.Max(1, totalH);
                viewportHeight = Math.Max(1, viewH);
                offset = Math.Max(0, Math.Min(scrollOffset, Math.Max(0, totalHeight - viewportHeight)));
                Invalidate();
            }

            Rectangle GetThumbRect()
            {
                int trackTop = 4;
                int trackBottom = Math.Max(trackTop + 16, Height - 4);
                int trackH = trackBottom - trackTop;
                int maxOff = Math.Max(1, totalHeight - viewportHeight);
                int thumbH = Math.Max(28, (int)Math.Round(trackH * ((double)viewportHeight / totalHeight)));
                thumbH = Math.Min(trackH, thumbH);
                int travel = Math.Max(1, trackH - thumbH);
                int thumbY = trackTop + (int)Math.Round(travel * ((double)offset / maxOff));
                int pillW = (hovered || dragging) ? Math.Max(5, Width - 4) : Math.Max(4, Width - 6);
                int pillX = (Width - pillW) / 2;
                return new Rectangle(pillX, thumbY, pillW, thumbH);
            }

            protected override void OnPaint(PaintEventArgs e)
            {
                e.Graphics.Clear(ColBackdrop);
                if (totalHeight <= viewportHeight) return;

                e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
                var thumb = GetThumbRect();
                Color col = dragging
                    ? Color.FromArgb(230, 16, 185, 129)
                    : (hovered ? Color.FromArgb(190, 154, 164, 181) : Color.FromArgb(108, 154, 164, 181));
                using (var path = RoundedPath(thumb, thumb.Width))
                using (var brush = new SolidBrush(col))
                {
                    e.Graphics.FillPath(brush, path);
                }
            }

            protected override void OnMouseEnter(EventArgs e)
            {
                hovered = true;
                Invalidate();
                base.OnMouseEnter(e);
            }

            protected override void OnMouseLeave(EventArgs e)
            {
                hovered = false;
                if (!dragging) Invalidate();
                base.OnMouseLeave(e);
            }

            protected override void OnMouseDown(MouseEventArgs e)
            {
                if (e.Button != MouseButtons.Left || totalHeight <= viewportHeight) return;
                var thumb = GetThumbRect();
                if (e.Y >= thumb.Top && e.Y <= thumb.Bottom)
                {
                    dragging = true;
                    dragStartY = e.Y;
                    dragStartOffset = offset;
                    Capture = true;
                    Invalidate();
                }
                else
                {
                    int trackTop = 4;
                    int trackH = Math.Max(1, Height - 8 - thumb.Height);
                    double ratio = Math.Max(0.0, Math.Min(1.0, (double)(e.Y - trackTop - thumb.Height / 2) / trackH));
                    int target = (int)Math.Round(ratio * (totalHeight - viewportHeight));
                    if (ScrollRequested != null) ScrollRequested(target);
                }
                base.OnMouseDown(e);
            }

            protected override void OnMouseMove(MouseEventArgs e)
            {
                if (dragging && totalHeight > viewportHeight)
                {
                    var thumb = GetThumbRect();
                    int travel = Math.Max(1, Height - 8 - thumb.Height);
                    int deltaY = e.Y - dragStartY;
                    int target = dragStartOffset + (int)Math.Round(deltaY * ((double)(totalHeight - viewportHeight) / travel));
                    if (ScrollRequested != null) ScrollRequested(target);
                }
                base.OnMouseMove(e);
            }

            protected override void OnMouseUp(MouseEventArgs e)
            {
                if (dragging)
                {
                    dragging = false;
                    Capture = false;
                    Invalidate();
                }
                base.OnMouseUp(e);
            }
        }

        sealed class CloseButton : Control
        {
            readonly float scale;
            bool hovered;
            bool pressed;

            public CloseButton(float dpiScale)
            {
                scale = dpiScale;
                DoubleBuffered = true;
                SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
                BackColor = ColSurface;
                Cursor = Cursors.Hand;
                AccessibleName = "关闭通知";
            }

            protected override void OnPaint(PaintEventArgs e)
            {
                var g = e.Graphics;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.Clear(ColSurface);

                Color bg = pressed ? ColCloseDownBg : (hovered ? ColCloseHoverBg : ColCloseBg);
                Color bd = pressed ? ColCloseDownBg : (hovered ? ColCloseHoverBorder : ColCloseBorder);
                Color fg = (hovered || pressed) ? Color.White : ColCloseIcon;

                var bgRect = new Rectangle(1, 1, Width - 3, Height - 3);
                int radius = Math.Max(6, (int)Math.Round(8 * scale));
                using (var path = RoundedPath(bgRect, radius))
                using (var brush = new SolidBrush(bg))
                using (var borderPen = new Pen(bd, 1f))
                {
                    g.FillPath(brush, path);
                    g.DrawPath(borderPen, path);
                }

                float half = 4.3f * scale;
                float cx = Width / 2f;
                float cy = Height / 2f;
                using (var pen = new Pen(fg, Math.Max(1.6f, 1.75f * scale)))
                {
                    pen.StartCap = LineCap.Round;
                    pen.EndCap = LineCap.Round;
                    g.DrawLine(pen, cx - half, cy - half, cx + half, cy + half);
                    g.DrawLine(pen, cx + half, cy - half, cx - half, cy + half);
                }
            }

            protected override void OnMouseEnter(EventArgs e)
            {
                hovered = true;
                Invalidate();
                base.OnMouseEnter(e);
            }

            protected override void OnMouseLeave(EventArgs e)
            {
                hovered = false;
                pressed = false;
                Invalidate();
                base.OnMouseLeave(e);
            }

            protected override void OnMouseDown(MouseEventArgs e)
            {
                if (e.Button == MouseButtons.Left)
                {
                    pressed = true;
                    Invalidate();
                }
                base.OnMouseDown(e);
            }

            protected override void OnMouseUp(MouseEventArgs e)
            {
                if (pressed)
                {
                    pressed = false;
                    Invalidate();
                }
                base.OnMouseUp(e);
            }
        }

        sealed class PillActionButton : Control
        {
            readonly float scale;
            ButtonTone tone = ButtonTone.Primary;
            bool hovered;
            bool pressed;

            public PillActionButton(float dpiScale, Font font)
            {
                scale = dpiScale;
                Font = font;
                Text = "拉取最新代码";
                DoubleBuffered = true;
                SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
                BackColor = ColSurface;
                Cursor = Cursors.Hand;
                AccessibleName = "拉取最新 SVN 代码";
            }

            public ButtonTone Tone
            {
                get { return tone; }
                set
                {
                    tone = value;
                    Invalidate();
                }
            }

            protected override void OnPaint(PaintEventArgs e)
            {
                var g = e.Graphics;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.Clear(ColSurface);

                Color bg;
                Color border;
                Color fg;

                if (tone == ButtonTone.Warn)
                {
                    bg = pressed ? Color.FromArgb(62, 48, 28) : (hovered ? Color.FromArgb(54, 43, 26) : ColAccentWarnSoft);
                    border = hovered ? ColAccentWarn : ColAccentWarnBorder;
                    fg = ColAccentWarnText;
                }
                else if (tone == ButtonTone.Error)
                {
                    bg = pressed ? Color.FromArgb(66, 31, 41) : (hovered ? Color.FromArgb(56, 28, 36) : ColAccentErrorSoft);
                    border = hovered ? ColAccentError : ColAccentErrorBorder;
                    fg = ColAccentErrorText;
                }
                else
                {
                    bg = pressed ? ColAccentSyncDown : (hovered ? ColAccentSyncHover : ColAccentSync);
                    border = bg;
                    fg = Color.White;
                }

                int radius = Math.Max(5, (int)Math.Round(7 * scale));
                var rect = new Rectangle(0, 0, Width - 1, Height - 1);
                using (var path = RoundedPath(rect, radius))
                using (var fill = new SolidBrush(bg))
                using (var pen = new Pen(border, 1f))
                {
                    g.FillPath(fill, path);
                    g.DrawPath(pen, path);
                }

                int iconSize = Math.Max(10, (int)Math.Round(11 * scale));
                int gap = Math.Max(4, (int)Math.Round(5 * scale));
                var textSize = TextRenderer.MeasureText(g, Text, Font, new Size(Width, Height), TextFormatFlags.NoPadding | TextFormatFlags.SingleLine);
                int totalW = textSize.Width + iconSize + gap;
                int startX = Math.Max(6, (Width - totalW) / 2);

                float ix = startX;
                float iy = (Height - iconSize) / 2f;
                using (var pen = new Pen(fg, Math.Max(1.4f, 1.5f * scale)))
                {
                    pen.StartCap = LineCap.Round;
                    pen.EndCap = LineCap.Round;
                    pen.LineJoin = LineJoin.Round;

                    float cx = ix + iconSize * 0.5f;
                    g.DrawLine(pen, cx, iy + iconSize * 0.10f, cx, iy + iconSize * 0.68f);
                    g.DrawLines(pen, new PointF[]
                    {
                        new PointF(cx - iconSize * 0.26f, iy + iconSize * 0.44f),
                        new PointF(cx, iy + iconSize * 0.72f),
                        new PointF(cx + iconSize * 0.26f, iy + iconSize * 0.44f)
                    });
                    g.DrawLine(pen, ix + iconSize * 0.14f, iy + iconSize * 0.92f, ix + iconSize * 0.86f, iy + iconSize * 0.92f);
                }

                startX += iconSize + gap;
                var textRect = new Rectangle(startX, 0, Math.Max(1, Width - startX - 4), Height);
                TextRenderer.DrawText(
                    g,
                    Text,
                    Font,
                    textRect,
                    fg,
                    TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine | TextFormatFlags.NoPadding);
            }

            protected override void OnMouseEnter(EventArgs e)
            {
                hovered = true;
                Invalidate();
                base.OnMouseEnter(e);
            }

            protected override void OnMouseLeave(EventArgs e)
            {
                hovered = false;
                pressed = false;
                Invalidate();
                base.OnMouseLeave(e);
            }

            protected override void OnMouseDown(MouseEventArgs e)
            {
                if (e.Button == MouseButtons.Left)
                {
                    pressed = true;
                    Invalidate();
                }
                base.OnMouseDown(e);
            }

            protected override void OnMouseUp(MouseEventArgs e)
            {
                if (pressed)
                {
                    pressed = false;
                    Invalidate();
                }
                base.OnMouseUp(e);
            }
        }

        sealed class WheelMessageFilter : IMessageFilter
        {
            const int WM_MOUSEWHEEL = 0x020A;
            readonly WatchDesktop owner;

            public WheelMessageFilter(WatchDesktop form)
            {
                owner = form;
            }

            public bool PreFilterMessage(ref Message m)
            {
                if (m.Msg == WM_MOUSEWHEEL && owner.Visible && !owner.IsDisposed && owner.maxScroll > 0)
                {
                    if (owner.Bounds.Contains(Cursor.Position))
                    {
                        int delta = (short)((m.WParam.ToInt64() >> 16) & 0xFFFF);
                        owner.ScrollByWheel(delta);
                        return true;
                    }
                }
                return false;
            }
        }

        sealed class WatchCard : Panel
        {
            public string Key;
            public string RepoKey;
            public string RepoTitle = "";
            public string WorkingCopyPath = "";
            public bool IsResultCard;
            public Color AccentColor = ColAccentNew;
            public Label StatusLabel;
            public Label RepoLabel;
            public Label AuthorLabel;
            public Label SummaryLabel;
            public Label FooterLabel;
            public Label AutoCloseLabel;
            public PillActionButton PullButton;
            public CloseButton CloseBtn;
            public System.Windows.Forms.Timer AutoDismissTimer;
            public int AutoDismissRemainingMs;
            public int AutoDismissTotalMs;
            public bool ShowDivider;
            public int Radius;
            public int BarInset;
            public int BarWidth;
            public int ContentLeft;
            public int RightPad;
            public int DividerY;
            public int DotCenterX;
            public int DotCenterY;
            public float DotRadius;

            public WatchCard()
            {
                DoubleBuffered = true;
                SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
            }

            protected override void OnPaint(PaintEventArgs e)
            {
                var g = e.Graphics;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.Clear(ColBackdrop);

                var rect = new Rectangle(0, 0, Width - 1, Height - 1);
                using (var path = RoundedPath(rect, Radius))
                using (var fill = new SolidBrush(ColSurface))
                using (var border = new Pen(ColBorder, 1f))
                {
                    g.FillPath(fill, path);
                    g.DrawPath(border, path);
                }

                // Subtle top inner highlight (Aegis Studio inner glow)
                using (var glow = new Pen(ColTopGlow, 1f))
                {
                    g.DrawLine(glow, Radius, 1, Width - Radius - 1, 1);
                }

                // Vertical accent pill on left edge
                var barRect = new Rectangle(BarInset, BarInset + 2, BarWidth, Height - (BarInset + 2) * 2);
                using (var barPath = RoundedPath(barRect, BarWidth))
                using (var barBrush = new SolidBrush(AccentColor))
                {
                    g.FillPath(barBrush, barPath);
                }

                // Status indicator dot with soft glow halo
                float haloR = DotRadius * 1.95f;
                using (var haloBrush = new SolidBrush(Color.FromArgb(42, AccentColor)))
                using (var dotBrush = new SolidBrush(AccentColor))
                {
                    g.FillEllipse(haloBrush, DotCenterX - haloR, DotCenterY - haloR, haloR * 2f, haloR * 2f);
                    g.FillEllipse(dotBrush, DotCenterX - DotRadius, DotCenterY - DotRadius, DotRadius * 2f, DotRadius * 2f);
                }

                if (ShowDivider)
                {
                    using (var divPen = new Pen(ColDivider, 1f))
                    {
                        g.DrawLine(divPen, ContentLeft, DividerY, Width - RightPad, DividerY);
                    }
                }

                // Subtle countdown progress bar at bottom of auto-closing result cards
                if (AutoDismissTotalMs > 0 && AutoDismissRemainingMs > 0)
                {
                    double ratio = Math.Max(0.0, Math.Min(1.0, (double)AutoDismissRemainingMs / AutoDismissTotalMs));
                    int trackW = Width - Radius * 2;
                    int barW = Math.Max(0, (int)Math.Round(trackW * ratio));
                    if (barW > 0)
                    {
                        using (var pBrush = new SolidBrush(Color.FromArgb(140, AccentColor)))
                        {
                            g.FillRectangle(pBrush, Radius, Height - 3, barW, 2);
                        }
                    }
                }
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

        static HashSet<string> installedFontFamilies;

        internal static Font CreateAppFont(float sizePt, bool mediumOrBold)
        {
            if (installedFontFamilies == null)
            {
                installedFontFamilies = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                try
                {
                    using (var col = new System.Drawing.Text.InstalledFontCollection())
                    {
                        foreach (var fam in col.Families)
                            installedFontFamilies.Add(fam.Name);
                    }
                }
                catch { }
            }

            if (mediumOrBold)
            {
                if (installedFontFamilies.Contains("Noto Sans SC Medium"))
                    return new Font("Noto Sans SC Medium", sizePt, FontStyle.Regular);
                string[] boldCandidates = new string[]
                {
                    "Noto Sans SC", "HarmonyOS Sans SC", "MiSans", "PingFang SC",
                    "Segoe UI Variable Text", "Microsoft YaHei UI"
                };
                foreach (string name in boldCandidates)
                {
                    if (installedFontFamilies.Contains(name))
                        return new Font(name, sizePt, FontStyle.Bold);
                }
                return new Font("Microsoft YaHei UI", sizePt, FontStyle.Bold);
            }

            string[] regularCandidates = new string[]
            {
                "Noto Sans SC", "HarmonyOS Sans SC", "MiSans", "PingFang SC",
                "Segoe UI Variable Text", "Microsoft YaHei UI"
            };
            foreach (string name in regularCandidates)
            {
                if (installedFontFamilies.Contains(name))
                    return new Font(name, sizePt, FontStyle.Regular);
            }
            return new Font("Microsoft YaHei UI", sizePt, FontStyle.Regular);
        }

        WatchDesktop()
        {
            using (var g = CreateGraphics())
                dpiScale = Math.Max(1.0f, Math.Min(2.25f, g.DpiX / 96f));

            fontStatus = CreateAppFont(8.5f, true);
            fontRepo = CreateAppFont(11.25f, true);
            fontMeta = CreateAppFont(8.5f, false);
            fontSummary = CreateAppFont(8.75f, false);
            fontFooter = CreateAppFont(8.25f, false);
            fontButton = CreateAppFont(8.5f, true);

            cardWidth = S(412);
            commitCardHeight = S(182);
            resultSuccessHeight = S(132);
            resultErrorHeight = S(166);
            cardGap = S(8);
            scrollGutter = S(10);

            Text = "SVN Risk Guard · 提交提醒";
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = ColBackdrop;
            DoubleBuffered = true;

            tip.InitialDelay = 350;
            tip.ReshowDelay = 120;
            tip.AutoPopDelay = 10000;
            tip.ShowAlways = true;

            viewport.BackColor = ColBackdrop;
            viewport.Location = new Point(0, 0);
            Controls.Add(viewport);

            scrollBar.Visible = false;
            scrollBar.ScrollRequested += OnScrollRequested;
            Controls.Add(scrollBar);

            wheelFilter = new WheelMessageFilter(this);
            Application.AddMessageFilter(wheelFilter);
            LoadPullHistory();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                try { Application.RemoveMessageFilter(wheelFilter); } catch { }
                tip.Dispose();
                fontStatus.Dispose();
                fontRepo.Dispose();
                fontMeta.Dispose();
                fontSummary.Dispose();
                fontFooter.Dispose();
                fontButton.Dispose();
            }
            base.Dispose(disposing);
        }

        int S(int logicalPx) { return Math.Max(1, (int)Math.Round(logicalPx * dpiScale)); }

        void ApplyRoundedWindow()
        {
            try
            {
                int dark = 1;
                DwmSetWindowAttribute(Handle, 20, ref dark, sizeof(int));
                int pref = 2; // DWMWCP_ROUND
                DwmSetWindowAttribute(Handle, 33, ref pref, sizeof(int));
                int borderRef = (ColBorder.B << 16) | (ColBorder.G << 8) | ColBorder.R;
                DwmSetWindowAttribute(Handle, 34, ref borderRef, sizeof(int));
            }
            catch { }
        }

        void OnScrollRequested(int targetOffset)
        {
            SetScrollOffset(targetOffset);
        }

        void ScrollByWheel(int delta)
        {
            if (maxScroll <= 0) return;
            int step = S(58);
            int dir = delta > 0 ? -1 : 1;
            SetScrollOffset(scrollOffset + dir * step);
        }

        void SetScrollOffset(int value)
        {
            int clamped = Math.Max(0, Math.Min(value, maxScroll));
            if (clamped == scrollOffset) return;
            scrollOffset = clamped;
            PositionCardsInViewport();
            scrollBar.SetMetrics(TotalContentHeight(), viewport.Height, scrollOffset);
        }

        int TotalContentHeight()
        {
            if (cardOrder.Count == 0) return 0;
            int total = 0;
            for (int i = 0; i < cardOrder.Count; i++)
            {
                if (i > 0) total += cardGap;
                total += cardOrder[i].Height;
            }
            return total;
        }

        void PositionCardsInViewport()
        {
            viewport.SuspendLayout();
            int y = -scrollOffset;
            for (int i = 0; i < cardOrder.Count; i++)
            {
                var card = cardOrder[i];
                card.Bounds = new Rectangle(0, y, cardWidth, card.Height);
                y += card.Height + cardGap;
            }
            viewport.ResumeLayout(false);
            viewport.Invalidate();
        }

        void MaybeExitIfIdle()
        {
            if (disconnected && cardOrder.Count == 0 && activePullCount == 0)
            {
                Application.ExitThread();
            }
        }

        void ArrangeCards()
        {
            if (cardOrder.Count == 0)
            {
                scrollOffset = 0;
                maxScroll = 0;
                scrollBar.Visible = false;
                Hide();
                MaybeExitIfIdle();
                return;
            }

            var area = Screen.PrimaryScreen.WorkingArea;
            int totalH = TotalContentHeight();
            int maxH = Math.Max(commitCardHeight, area.Height - S(40));
            bool needScroll = totalH > maxH;
            int h = needScroll ? maxH : totalH;
            int w = cardWidth + (needScroll ? scrollGutter : 0);
            int margin = S(18);

            maxScroll = needScroll ? (totalH - h) : 0;
            scrollOffset = Math.Max(0, Math.Min(scrollOffset, maxScroll));

            Bounds = new Rectangle(area.Right - w - margin, area.Bottom - h - margin, w, h);
            viewport.Bounds = new Rectangle(0, 0, cardWidth, h);

            if (needScroll)
            {
                scrollBar.Bounds = new Rectangle(cardWidth, 0, scrollGutter, h);
                scrollBar.Visible = true;
                scrollBar.SetMetrics(totalH, h, scrollOffset);
            }
            else
            {
                scrollBar.Visible = false;
            }

            PositionCardsInViewport();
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
                BackColor = ColSurface,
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
            cardOrder.Remove(panel);
            viewport.Controls.Remove(panel);
            panel.Dispose();
            ArrangeCards();
        }

        static string ResultKeyFor(string repoKey)
        {
            return "pull-result:" + repoKey;
        }

        void UpdateCardFooterLayout(WatchCard p)
        {
            bool hasPath = !string.IsNullOrEmpty(p.WorkingCopyPath);
            p.PullButton.Visible = hasPath;
            int btnGap = S(10);
            int availW = cardWidth - p.ContentLeft - p.RightPad - (hasPath ? (p.PullButton.Width + btnGap) : 0);
            p.FooterLabel.Width = Math.Max(S(60), availW);
        }

        string FormatIdleFooter(string workingCopyPath)
        {
            if (string.IsNullOrEmpty(workingCopyPath))
                return "未绑定本地工作副本";
            string trimmed = workingCopyPath.TrimEnd('\\', '/');
            string folder = Path.GetFileName(trimmed);
            return string.IsNullOrEmpty(folder) ? "本地工作副本就绪" : ("本地副本 · " + folder);
        }

        WatchCard CreateCommitCard(string key)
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

            int lx = S(22);
            int rx = S(14);
            int contentW = cardWidth - lx - rx;
            int dividerY = S(132);

            var p = new WatchCard
            {
                Key = key,
                RepoKey = key,
                IsResultCard = false,
                ShowDivider = true,
                Width = cardWidth,
                Height = commitCardHeight,
                BackColor = ColBackdrop,
                Radius = S(8),
                BarInset = S(10),
                BarWidth = S(3),
                ContentLeft = lx,
                RightPad = rx,
                DividerY = dividerY,
                DotCenterX = lx + S(4),
                DotCenterY = S(23),
                DotRadius = Math.Max(3f, 3.3f * dpiScale),
            };

            p.StatusLabel = MakeLabel(p, lx + S(14), S(11), contentW - S(48), S(24), fontStatus, ColAccentNew);
            p.RepoLabel = MakeLabel(p, lx, S(36), contentW - S(36), S(28), fontRepo, ColTextPrimary);
            p.AuthorLabel = MakeLabel(p, lx, S(64), contentW, S(22), fontMeta, ColTextMeta);
            p.SummaryLabel = MakeLabel(p, lx, S(88), contentW, S(40), fontSummary, ColTextSummary);
            p.SummaryLabel.TextAlign = ContentAlignment.TopLeft;

            int btnW = S(122);
            int btnH = S(30);
            int footerY = S(141);

            p.PullButton = new PillActionButton(dpiScale, fontButton)
            {
                Bounds = new Rectangle(cardWidth - rx - btnW, footerY, btnW, btnH),
                Visible = false,
            };
            p.PullButton.Click += delegate
            {
                TriggerPullAndClose(p.RepoKey, p.RepoTitle, p.WorkingCopyPath, p.Key);
            };
            p.Controls.Add(p.PullButton);

            p.FooterLabel = MakeLabel(p, lx, footerY, contentW, btnH, fontFooter, ColTextMuted);
            p.FooterLabel.TextAlign = ContentAlignment.MiddleLeft;

            p.CloseBtn = new CloseButton(dpiScale)
            {
                Bounds = new Rectangle(cardWidth - S(40), S(10), S(28), S(28)),
            };
            tip.SetToolTip(p.CloseBtn, "关闭通知");
            p.CloseBtn.Click += delegate { RemoveCard(key); };
            p.Controls.Add(p.CloseBtn);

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

            cards.Add(key, p);
            cardOrder.Add(p);
            viewport.Controls.Add(p);
            return p;
        }

        WatchCard CreateResultCard(string resultKey, string repoKey, string repoTitle, string workingCopyPath, SvnUpdateResult result)
        {
            bool isSuccess = result.Ok && !result.HasConflicts;
            bool isConflict = result.Ok && result.HasConflicts;
            int h = isSuccess ? resultSuccessHeight : resultErrorHeight;
            int lx = S(22);
            int rx = S(14);
            int contentW = cardWidth - lx - rx;

            Color accent = isSuccess ? ColAccentSync : (isConflict ? ColAccentWarn : ColAccentError);
            Color statusFg = isSuccess ? ColAccentSyncText : (isConflict ? ColAccentWarnText : ColAccentErrorText);

            var p = new WatchCard
            {
                Key = resultKey,
                RepoKey = repoKey,
                RepoTitle = repoTitle,
                WorkingCopyPath = workingCopyPath,
                IsResultCard = true,
                ShowDivider = !isSuccess,
                AccentColor = accent,
                Width = cardWidth,
                Height = h,
                BackColor = ColBackdrop,
                Radius = S(8),
                BarInset = S(10),
                BarWidth = S(3),
                ContentLeft = lx,
                RightPad = rx,
                DividerY = S(114),
                DotCenterX = lx + S(4),
                DotCenterY = S(23),
                DotRadius = Math.Max(3f, 3.3f * dpiScale),
            };

            string statusText;
            if (isSuccess)
            {
                statusText = string.IsNullOrEmpty(result.Revision)
                    ? "拉取最新代码成功"
                    : string.Format("拉取最新代码成功 · r{0}", result.Revision);
            }
            else if (isConflict)
            {
                statusText = "拉取完成，存在冲突需处理";
            }
            else
            {
                statusText = "拉取最新代码失败";
            }

            p.StatusLabel = MakeLabel(p, lx + S(14), S(11), contentW - S(48), S(24), fontStatus, statusFg);
            p.StatusLabel.Text = statusText;

            p.RepoLabel = MakeLabel(p, lx, S(36), contentW - S(36), S(28), fontRepo, ColTextPrimary);
            p.RepoLabel.Text = string.IsNullOrEmpty(repoTitle) ? FormatIdleFooter(workingCopyPath) : repoTitle;

            p.SummaryLabel = MakeLabel(p, lx, S(66), contentW, isSuccess ? S(24) : S(42), fontSummary, ColTextSummary);
            p.SummaryLabel.TextAlign = isSuccess ? ContentAlignment.MiddleLeft : ContentAlignment.TopLeft;
            p.SummaryLabel.Text = result.ShortMessage;

            p.CloseBtn = new CloseButton(dpiScale)
            {
                Bounds = new Rectangle(cardWidth - S(40), S(10), S(28), S(28)),
            };
            tip.SetToolTip(p.CloseBtn, "关闭通知");
            p.CloseBtn.Click += delegate { RemoveCard(resultKey); };
            p.Controls.Add(p.CloseBtn);

            if (isSuccess)
            {
                int rightHintW = S(108);
                p.FooterLabel = MakeLabel(p, lx, S(96), contentW - rightHintW - S(6), S(22), fontFooter, ColTextMuted);
                p.FooterLabel.Text = FormatIdleFooter(workingCopyPath);

                p.AutoCloseLabel = MakeLabel(p, cardWidth - rx - rightHintW, S(96), rightHintW, S(22), fontFooter, ColTextMuted);
                p.AutoCloseLabel.TextAlign = ContentAlignment.MiddleRight;
                p.AutoCloseLabel.Text = "8s 后自动关闭";

                p.AutoDismissTotalMs = SuccessAutoCloseMs;
                p.AutoDismissRemainingMs = SuccessAutoCloseMs;
                p.AutoDismissTimer = new System.Windows.Forms.Timer { Interval = 100 };
                p.AutoDismissTimer.Tick += delegate
                {
                    if (p.IsDisposed) return;
                    bool hovered = p.Visible && p.RectangleToScreen(p.ClientRectangle).Contains(Cursor.Position);
                    if (hovered)
                    {
                        if (p.AutoCloseLabel.Text != "悬停已暂停")
                            p.AutoCloseLabel.Text = "悬停已暂停";
                        return;
                    }
                    p.AutoDismissRemainingMs -= 100;
                    if (p.AutoDismissRemainingMs <= 0)
                    {
                        RemoveCard(resultKey);
                        return;
                    }
                    int sec = (int)Math.Ceiling(p.AutoDismissRemainingMs / 1000.0);
                    string labelText = string.Format("{0}s 后自动关闭", sec);
                    if (p.AutoCloseLabel.Text != labelText)
                        p.AutoCloseLabel.Text = labelText;
                    p.Invalidate(new Rectangle(0, p.Height - 5, p.Width, 5));
                };
                p.AutoDismissTimer.Start();
            }
            else
            {
                int btnW = S(108);
                int btnH = S(30);
                int footerY = S(123);

                p.PullButton = new PillActionButton(dpiScale, fontButton)
                {
                    Bounds = new Rectangle(cardWidth - rx - btnW, footerY, btnW, btnH),
                    Text = "重试拉取",
                    Tone = isConflict ? ButtonTone.Warn : ButtonTone.Error,
                };
                p.PullButton.Click += delegate
                {
                    TriggerPullAndClose(p.RepoKey, p.RepoTitle, p.WorkingCopyPath, p.Key);
                };
                p.Controls.Add(p.PullButton);

                p.FooterLabel = MakeLabel(p, lx, footerY, contentW - btnW - S(10), btnH, fontFooter, ColTextMuted);
                p.FooterLabel.Text = string.IsNullOrEmpty(result.FullDetails) ? FormatIdleFooter(workingCopyPath) : "悬停查看详细输出";
            }

            if (!string.IsNullOrEmpty(result.FullDetails))
            {
                string detailTip = result.FullDetails.Length > 600
                    ? result.FullDetails.Substring(0, 600) + "\r\n…"
                    : result.FullDetails;
                tip.SetToolTip(p.SummaryLabel, detailTip);
                tip.SetToolTip(p.FooterLabel, detailTip);
            }
            else if (!string.IsNullOrEmpty(workingCopyPath))
            {
                tip.SetToolTip(p.FooterLabel, workingCopyPath);
            }

            p.Disposed += delegate
            {
                if (p.AutoDismissTimer != null)
                {
                    p.AutoDismissTimer.Stop();
                    p.AutoDismissTimer.Dispose();
                }
            };

            cards.Add(resultKey, p);
            cardOrder.Insert(0, p);
            viewport.Controls.Add(p);
            return p;
        }

        static Dictionary<string, object> LoadConfigRoot()
        {
            try
            {
                string cfgPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "config.json");
                if (File.Exists(cfgPath))
                {
                    var js = new JavaScriptSerializer();
                    return js.DeserializeObject(File.ReadAllText(cfgPath, Encoding.UTF8)) as Dictionary<string, object>;
                }
            }
            catch { }
            return null;
        }

        static bool IsDesktopToastEnabled()
        {
            try
            {
                var root = LoadConfigRoot();
                if (root != null && root.ContainsKey("notifications"))
                {
                    var notif = root["notifications"] as Dictionary<string, object>;
                    if (notif != null && notif.ContainsKey("toast_enabled") && notif["toast_enabled"] is bool)
                    {
                        return (bool)notif["toast_enabled"];
                    }
                }
            }
            catch { }
            return true;
        }

        static string ResolveSvnBinary()
        {
            try
            {
                var root = LoadConfigRoot();
                if (root != null && root.ContainsKey("svn"))
                {
                    var svnCfg = root["svn"] as Dictionary<string, object>;
                    if (svnCfg != null && svnCfg.ContainsKey("svn_binary"))
                    {
                        string configured = Convert.ToString(svnCfg["svn_binary"] ?? "").Trim();
                        if (!string.IsNullOrEmpty(configured) && File.Exists(configured))
                            return configured;
                    }
                }
            }
            catch { }

            string[] pathParts = (
                (Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Process) ?? "") + ";" +
                (Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.User) ?? "") + ";" +
                (Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Machine) ?? "")
            ).Split(';');

            foreach (string rawDir in pathParts)
            {
                string dir = rawDir.Trim().Trim('"');
                if (string.IsNullOrEmpty(dir)) continue;
                try
                {
                    string cand = Path.Combine(dir, "svn.exe");
                    if (File.Exists(cand)) return cand;
                }
                catch { }
            }

            string[] fallbacks = new string[]
            {
                @"C:\Program Files\TortoiseSVN\bin\svn.exe",
                @"C:\Program Files (x86)\TortoiseSVN\bin\svn.exe"
            };
            foreach (string f in fallbacks)
            {
                if (File.Exists(f)) return f;
            }
            return "svn";
        }

        static string DecodeProcessBytes(byte[] bytes)
        {
            if (bytes == null || bytes.Length == 0) return "";
            try
            {
                return new UTF8Encoding(false, true).GetString(bytes);
            }
            catch (DecoderFallbackException)
            {
                return Encoding.Default.GetString(bytes);
            }
        }

        static byte[] ReadAllBytesSafe(Stream stream)
        {
            using (var ms = new MemoryStream())
            {
                byte[] buf = new byte[4096];
                int n;
                while ((n = stream.Read(buf, 0, buf.Length)) > 0)
                    ms.Write(buf, 0, n);
                return ms.ToArray();
            }
        }

        static void AppendPullLog(string repoTitle, string workingCopyPath, SvnUpdateResult res, bool suppressed)
        {
            try
            {
                string logPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "svn_monitor.log");
                string status = res.Ok ? (res.HasConflicts ? "CONFLICT" : "OK") : "FAIL";
                string line = string.Format(
                    "{0:yyyy-MM-dd HH:mm:ss} [INFO] [WatchPull] status={1} repo={2} rev={3} changed={4} suppressed={5} msg={6} path={7}\r\n",
                    DateTime.Now,
                    status,
                    repoTitle ?? "",
                    res.Revision ?? "-",
                    res.ChangedCount,
                    suppressed,
                    res.ShortMessage ?? "",
                    workingCopyPath ?? "");
                File.AppendAllText(logPath, line, Encoding.UTF8);
            }
            catch { }
        }

        sealed class SvnUpdateResult
        {
            public bool Ok;
            public bool HasConflicts;
            public string Revision;
            public int ChangedCount;
            public string ShortMessage;
            public string FullDetails;

            public string Signature()
            {
                string kind = Ok ? (HasConflicts ? "conflict" : "ok") : "err";
                return kind + "|" + (Revision ?? "") + "|" + ChangedCount + "|" + (ShortMessage ?? "");
            }
        }

        static SvnUpdateResult ExecuteSvnUpdate(string workingCopyPath)
        {
            var res = new SvnUpdateResult();
            if (string.IsNullOrEmpty(workingCopyPath) || !Directory.Exists(workingCopyPath))
            {
                res.ShortMessage = "工作副本目录不存在";
                res.FullDetails = "未找到目录: " + (workingCopyPath ?? "(空)");
                return res;
            }

            string svnBin = ResolveSvnBinary();
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = svnBin,
                    Arguments = "update --non-interactive",
                    WorkingDirectory = workingCopyPath,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };

                using (var proc = Process.Start(psi))
                {
                    if (proc == null)
                    {
                        res.ShortMessage = "无法启动 svn 进程";
                        res.FullDetails = "启动失败: " + svnBin;
                        return res;
                    }

                    byte[] errBytes = new byte[0];
                    var errThread = new Thread(() =>
                    {
                        try { errBytes = ReadAllBytesSafe(proc.StandardError.BaseStream); } catch { }
                    }) { IsBackground = true };
                    errThread.Start();

                    byte[] outBytes = ReadAllBytesSafe(proc.StandardOutput.BaseStream);
                    bool exited = proc.WaitForExit(120000);
                    if (!exited)
                    {
                        try { proc.Kill(); } catch { }
                        res.ShortMessage = "拉取超时（超过 120 秒）";
                        res.FullDetails = "svn update 执行超时，请检查网络连接或在 IDE 中手动更新。";
                        return res;
                    }
                    errThread.Join(3000);

                    string stdout = DecodeProcessBytes(outBytes).Trim();
                    string stderr = DecodeProcessBytes(errBytes).Trim();
                    res.FullDetails = string.IsNullOrEmpty(stderr) ? stdout : (stdout + (string.IsNullOrEmpty(stdout) ? "" : "\r\n") + stderr);

                    string[] lines = stdout.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
                    int changed = 0;
                    bool conflicts = false;
                    string rev = null;

                    foreach (string raw in lines)
                    {
                        string line = raw.TrimEnd();
                        var rm = RxRevision.Match(line);
                        if (rm.Success)
                        {
                            rev = rm.Groups[1].Value;
                            continue;
                        }
                        if (RxConflictLine.IsMatch(line))
                        {
                            conflicts = true;
                        }
                        if (RxChangeLine.IsMatch(line))
                        {
                            changed++;
                        }
                    }

                    if (proc.ExitCode == 0)
                    {
                        res.Ok = true;
                        res.HasConflicts = conflicts;
                        res.Revision = rev;
                        res.ChangedCount = changed;
                        if (conflicts)
                        {
                            res.ShortMessage = string.IsNullOrEmpty(rev)
                                ? "拉取完成但存在文件冲突，请在 IDE 中处理"
                                : string.Format("已更新至 r{0}，检测到文件冲突需处理", rev);
                        }
                        else if (changed > 0)
                        {
                            res.ShortMessage = string.IsNullOrEmpty(rev)
                                ? string.Format("已拉取 {0} 个文件变更，本地已同步", changed)
                                : string.Format("已拉取 {0} 个文件变更，当前版本 r{1}", changed, rev);
                        }
                        else
                        {
                            res.ShortMessage = string.IsNullOrEmpty(rev)
                                ? "本地已是最新版本，无需更新"
                                : string.Format("本地已是最新版本 (r{0})，无需更新", rev);
                        }
                    }
                    else
                    {
                        res.Ok = false;
                        res.ShortMessage = MapSvnError(stderr, proc.ExitCode);
                    }
                    return res;
                }
            }
            catch (Exception ex)
            {
                res.Ok = false;
                res.ShortMessage = "无法执行 svn 命令";
                res.FullDetails = ex.Message;
                return res;
            }
        }

        static string MapSvnError(string stderr, int exitCode)
        {
            if (!string.IsNullOrEmpty(stderr))
            {
                var codes = RxErrorCode.Matches(stderr);
                for (int i = 0; i < codes.Count; i++)
                {
                    string c = codes[i].Value;
                    if (c == "E155004") return "工作副本已锁定，请先执行 SVN Cleanup";
                    if (c == "E155007") return "目录不是有效的 SVN 工作副本";
                    if (c == "E170001" || c == "E215004") return "SVN 认证失败，请检查登录凭据";
                    if (c == "E170013" || c == "E730060" || c == "E730061") return "无法连接 SVN 服务器，请检查网络";
                }
                string[] lines = stderr.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
                for (int i = lines.Length - 1; i >= 0; i--)
                {
                    string l = lines[i].Trim();
                    if (!string.IsNullOrEmpty(l))
                        return l.Length > 44 ? (l.Substring(0, 43) + "…") : l;
                }
            }
            return string.Format("svn update 失败 (退出码 {0})", exitCode);
        }

        static string PullHistoryFilePath()
        {
            string dir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SVN Risk Guard");
            return Path.Combine(dir, "pull_notice_state.json");
        }

        void LoadPullHistory()
        {
            try
            {
                string path = PullHistoryFilePath();
                if (!File.Exists(path)) return;
                var js = new JavaScriptSerializer();
                var raw = js.DeserializeObject(File.ReadAllText(path, Encoding.UTF8)) as Dictionary<string, object>;
                if (raw == null) return;
                DateTime now = DateTime.UtcNow;
                foreach (var kv in raw)
                {
                    var item = kv.Value as Dictionary<string, object>;
                    if (item == null) continue;
                    long ticks = item.ContainsKey("ticks") ? Convert.ToInt64(item["ticks"]) : 0;
                    if (ticks <= 0) continue;
                    var dt = new DateTime(ticks, DateTimeKind.Utc);
                    if ((now - dt).TotalSeconds > PullQuietSeconds * 4) continue;
                    pullHistory[kv.Key] = new PullNoticeState
                    {
                        LastPopUtc = dt,
                        LastSignature = item.ContainsKey("sig") ? Convert.ToString(item["sig"] ?? "") : "",
                        LastRevision = item.ContainsKey("rev") ? Convert.ToString(item["rev"] ?? "") : "",
                        LastFailed = item.ContainsKey("failed") && item["failed"] is bool && (bool)item["failed"],
                    };
                }
            }
            catch { }
        }

        void SavePullHistory()
        {
            try
            {
                string path = PullHistoryFilePath();
                string dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                var data = new Dictionary<string, object>();
                DateTime now = DateTime.UtcNow;
                foreach (var kv in pullHistory)
                {
                    if ((now - kv.Value.LastPopUtc).TotalSeconds > PullQuietSeconds * 4) continue;
                    data[kv.Key] = new Dictionary<string, object>
                    {
                        { "ticks", kv.Value.LastPopUtc.Ticks },
                        { "sig", kv.Value.LastSignature ?? "" },
                        { "rev", kv.Value.LastRevision ?? "" },
                        { "failed", kv.Value.LastFailed },
                    };
                }
                var js = new JavaScriptSerializer();
                File.WriteAllText(path, js.Serialize(data), Encoding.UTF8);
            }
            catch { }
        }

        void TriggerPullAndClose(string repoKey, string repoTitle, string workingCopyPath, string cardKeyToClose)
        {
            if (string.IsNullOrEmpty(workingCopyPath)) return;

            // Increment activePullCount BEFORE RemoveCard so auto-closing the last card keeps the process alive.
            bool started = activePullKeys.Add(repoKey);
            if (started) activePullCount++;

            if (!string.IsNullOrEmpty(cardKeyToClose))
            {
                RemoveCard(cardKeyToClose);
            }
            // Ensure same repo never holds both commit & old pull result notifications.
            string staleResultKey = ResultKeyFor(repoKey);
            if (staleResultKey != cardKeyToClose && cards.ContainsKey(staleResultKey))
            {
                RemoveCard(staleResultKey);
            }
            if (!started) return;

            ThreadPool.QueueUserWorkItem(_ =>
            {
                SvnUpdateResult result = ExecuteSvnUpdate(workingCopyPath);
                try
                {
                    if (!IsDisposed && IsHandleCreated)
                    {
                        BeginInvoke((Action)(() => CompletePull(repoKey, repoTitle, workingCopyPath, result)));
                    }
                }
                catch { }
            });
        }

        bool ShouldShowPullResult(string repoKey, SvnUpdateResult result, out bool refreshInPlaceOnly)
        {
            refreshInPlaceOnly = false;
            if (!IsDesktopToastEnabled()) return false;

            string resultKey = ResultKeyFor(repoKey);
            bool alreadyVisible = cards.ContainsKey(resultKey);
            DateTime now = DateTime.UtcNow;
            string sig = result.Signature();
            bool isFailure = !result.Ok || result.HasConflicts;

            PullNoticeState prev;
            if (pullHistory.TryGetValue(repoKey, out prev))
            {
                double elapsed = (now - prev.LastPopUtc).TotalSeconds;
                bool sameOutcome = string.Equals(prev.LastSignature, sig, StringComparison.Ordinal);
                bool newerRevision = !string.IsNullOrEmpty(result.Revision)
                    && !string.Equals(prev.LastRevision, result.Revision, StringComparison.Ordinal);
                bool stateFlipped = prev.LastFailed != isFailure;

                // Mirror commit-watch throttling: suppress duplicate noise within cooldown/quiet windows,
                // unless status flipped (error <-> success) or revision actually advanced.
                if (!stateFlipped && !newerRevision)
                {
                    if (sameOutcome && elapsed < PullQuietSeconds)
                    {
                        if (alreadyVisible)
                        {
                            refreshInPlaceOnly = true;
                            return true;
                        }
                        return false;
                    }
                    if (!isFailure && elapsed < PullCooldownSeconds)
                    {
                        if (alreadyVisible)
                        {
                            refreshInPlaceOnly = true;
                            return true;
                        }
                        return false;
                    }
                }
            }

            pullHistory[repoKey] = new PullNoticeState
            {
                LastPopUtc = now,
                LastSignature = sig,
                LastRevision = result.Revision ?? "",
                LastFailed = isFailure,
            };
            SavePullHistory();
            return true;
        }

        void TrimExcessResultCards()
        {
            int count = 0;
            for (int i = 0; i < cardOrder.Count; i++)
            {
                if (cardOrder[i].IsResultCard) count++;
            }
            while (count > MaxResultCards)
            {
                WatchCard oldest = null;
                for (int i = cardOrder.Count - 1; i >= 0; i--)
                {
                    if (cardOrder[i].IsResultCard)
                    {
                        oldest = cardOrder[i];
                        break;
                    }
                }
                if (oldest == null) break;
                cards.Remove(oldest.Key);
                cardOrder.Remove(oldest);
                viewport.Controls.Remove(oldest);
                oldest.Dispose();
                count--;
            }
        }

        void CompletePull(string repoKey, string repoTitle, string workingCopyPath, SvnUpdateResult result)
        {
            activePullKeys.Remove(repoKey);
            activePullCount = Math.Max(0, activePullCount - 1);

            bool refreshInPlaceOnly;
            bool allowShow = ShouldShowPullResult(repoKey, result, out refreshInPlaceOnly);
            AppendPullLog(repoTitle, workingCopyPath, result, !allowShow);

            if (!allowShow)
            {
                MaybeExitIfIdle();
                return;
            }

            string resultKey = ResultKeyFor(repoKey);
            if (cards.ContainsKey(resultKey))
            {
                WatchCard oldCard = cards[resultKey];
                cards.Remove(resultKey);
                cardOrder.Remove(oldCard);
                viewport.Controls.Remove(oldCard);
                oldCard.Dispose();
            }

            // Never show both commit card and pull-result card for the same repo.
            if (result.Ok && !result.HasConflicts && cards.ContainsKey(repoKey))
            {
                WatchCard commitCard = cards[repoKey];
                cards.Remove(repoKey);
                cardOrder.Remove(commitCard);
                viewport.Controls.Remove(commitCard);
                commitCard.Dispose();
            }

            CreateResultCard(resultKey, repoKey, repoTitle, workingCopyPath, result);
            TrimExcessResultCards();

            if (!refreshInPlaceOnly)
            {
                scrollOffset = 0;
            }
            ArrangeCards();
        }

        bool Accept(string[] fields)
        {
            string action = fields[0];
            string key = fields[1];
            string workingCopy = fields.Length >= 5 ? fields[4].Trim() : "";

            WatchCard p;
            if (!cards.TryGetValue(key, out p))
            {
                if (action != "show") return true;
                // New commit supersedes any stale pull-result notification for the same repo.
                string staleResultKey = ResultKeyFor(key);
                if (cards.ContainsKey(staleResultKey))
                {
                    WatchCard oldRes = cards[staleResultKey];
                    cards.Remove(staleResultKey);
                    cardOrder.Remove(oldRes);
                    viewport.Controls.Remove(oldRes);
                    oldRes.Dispose();
                }
                p = CreateCommitCard(key);
                if (p == null) return false;
            }

            if (!string.IsNullOrEmpty(workingCopy))
            {
                p.WorkingCopyPath = workingCopy;
            }

            bool synced = action == "sync";
            if (synced)
            {
                p.AccentColor = ColAccentSync;
                p.StatusLabel.ForeColor = ColAccentSyncText;
                p.StatusLabel.Text = "已同步此提交";
                p.FooterLabel.ForeColor = ColAccentSyncText;
                p.FooterLabel.Text = "本地工作副本已更新";
                p.PullButton.Visible = false;
                int availW = cardWidth - p.ContentLeft - p.RightPad;
                p.FooterLabel.Width = Math.Max(S(60), availW);
            }
            else
            {
                string[] body = fields[3].Split(new char[] { '\n' }, 2);
                p.RepoTitle = fields[2];
                p.RepoLabel.Text = fields[2];
                p.AuthorLabel.Text = body[0];
                p.SummaryLabel.Text = body.Length > 1 ? body[1] : "";

                p.AccentColor = ColAccentNew;
                p.StatusLabel.ForeColor = ColAccentNew;
                p.StatusLabel.Text = "SVN 有新提交";
                p.FooterLabel.ForeColor = ColTextMuted;
                p.FooterLabel.Text = FormatIdleFooter(p.WorkingCopyPath);
                p.PullButton.Tone = ButtonTone.Primary;
                p.PullButton.Text = "拉取最新代码";
                UpdateCardFooterLayout(p);
            }

            if (!string.IsNullOrEmpty(p.WorkingCopyPath))
            {
                tip.SetToolTip(p.FooterLabel, p.WorkingCopyPath);
                tip.SetToolTip(p.PullButton, "点击直接拉取最新代码并关闭本通知:\r\n" + p.WorkingCopyPath);
            }
            else
            {
                tip.SetToolTip(p.FooterLabel, "请在「提交提醒」中绑定本地工作副本以启用一键拉取");
            }

            if (action == "show")
            {
                cardOrder.Remove(p);
                cardOrder.Insert(0, p);
                scrollOffset = 0;
                ArrangeCards();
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
                        if (fields.Length != 4 && fields.Length != 5) break;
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
                        MaybeExitIfIdle();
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
