using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace SVNRiskGuard
{
    // Carbon & Emerald Aegis Studio renderer for system tray context menu
    internal sealed class AegisColorTable : ProfessionalColorTable
    {
        static readonly Color Surface = Color.FromArgb(22, 26, 35);      // #161A23
        static readonly Color Hover = Color.FromArgb(30, 36, 48);        // #1E2430
        static readonly Color Border = Color.FromArgb(40, 47, 61);       // #282F3D
        static readonly Color Sep = Color.FromArgb(33, 39, 52);          // #212734

        public override Color ToolStripDropDownBackground { get { return Surface; } }
        public override Color ImageMarginGradientBegin { get { return Surface; } }
        public override Color ImageMarginGradientMiddle { get { return Surface; } }
        public override Color ImageMarginGradientEnd { get { return Surface; } }
        public override Color MenuBorder { get { return Border; } }
        public override Color MenuItemBorder { get { return Hover; } }
        public override Color MenuItemSelected { get { return Hover; } }
        public override Color MenuItemSelectedGradientBegin { get { return Hover; } }
        public override Color MenuItemSelectedGradientEnd { get { return Hover; } }
        public override Color SeparatorDark { get { return Sep; } }
        public override Color SeparatorLight { get { return Sep; } }
    }

    internal sealed class AegisMenuRenderer : ToolStripProfessionalRenderer
    {
        static readonly Color ColSurface = Color.FromArgb(22, 26, 35);        // #161A23
        static readonly Color ColHover = Color.FromArgb(34, 41, 56);          // #222938
        static readonly Color ColPrimaryHover = Color.FromArgb(21, 45, 40);   // #152D28
        static readonly Color ColPrimaryBorder = Color.FromArgb(31, 98, 78);  // #1F624E
        static readonly Color ColBorder = Color.FromArgb(40, 47, 61);         // #282F3D
        static readonly Color ColSep = Color.FromArgb(35, 42, 56);
        static readonly Color ColText = Color.FromArgb(243, 245, 248);
        static readonly Color ColMuted = Color.FromArgb(154, 164, 181);
        static readonly Color ColAccent = Color.FromArgb(52, 211, 153);       // #34D399 Emerald

        public AegisMenuRenderer() : base(new AegisColorTable())
        {
            RoundedEdges = true;
        }

        internal static GraphicsPath CreateRoundedPath(Rectangle r, int radius)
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

        protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e)
        {
            using (var brush = new SolidBrush(ColSurface))
            {
                e.Graphics.FillRectangle(brush, e.AffectedBounds);
            }
        }

        protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e)
        {
            // On Windows 11, DWM draws the native rounded border cleanly via DWMWA_BORDER_COLOR.
            if (e.ToolStrip != null && e.ToolStrip.Tag as string == "dwm-rounded")
                return;

            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new Rectangle(0, 0, e.AffectedBounds.Width - 1, e.AffectedBounds.Height - 1);
            using (var path = CreateRoundedPath(rect, 8))
            using (var pen = new Pen(ColBorder, 1f))
            {
                e.Graphics.DrawPath(pen, path);
            }
        }

        protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e)
        {
            var g = e.Graphics;
            using (var bg = new SolidBrush(ColSurface))
            {
                g.FillRectangle(bg, new Rectangle(Point.Empty, e.Item.Size));
            }
            if (!e.Item.Selected) return;

            g.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new Rectangle(6, 2, Math.Max(4, e.Item.Width - 13), Math.Max(4, e.Item.Height - 5));
            bool isPrimary = e.Item.Tag as string == "primary";
            using (var path = CreateRoundedPath(rect, 7))
            using (var fill = new SolidBrush(isPrimary ? ColPrimaryHover : ColHover))
            {
                g.FillPath(fill, path);
                if (isPrimary)
                {
                    using (var pen = new Pen(ColPrimaryBorder, 1f))
                    {
                        g.DrawPath(pen, path);
                    }
                }
            }
        }

        protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e)
        {
            if (e.Item.Tag as string == "primary")
                e.TextColor = ColAccent;
            else if (e.Item.Selected)
                e.TextColor = ColText;
            else if (!e.Item.Enabled)
                e.TextColor = ColMuted;
            else
                e.TextColor = ColText;
            base.OnRenderItemText(e);
        }

        protected override void OnRenderSeparator(ToolStripSeparatorRenderEventArgs e)
        {
            int y = e.Item.Height / 2;
            using (var pen = new Pen(ColSep, 1f))
            {
                e.Graphics.DrawLine(pen, 12, y, e.Item.Width - 12, y);
            }
        }

        protected override void OnRenderArrow(ToolStripArrowRenderEventArgs e)
        {
            e.ArrowColor = e.Item.Selected ? ColAccent : ColMuted;
            base.OnRenderArrow(e);
        }
    }

    static class Program
    {
        [DllImport("shcore.dll")]
        private static extern int SetProcessDpiAwareness(int value);

        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [DllImport("user32.dll")]
        private static extern int GetSystemMetrics(int nIndex);

        [DllImport("user32.dll", SetLastError = true)]
        private static extern bool DestroyIcon(IntPtr hIcon);

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern bool SetDllDirectory(string lpPathName);

        private const string MutexName = @"Global\SVN_Risk_Guard_SingleInstance_Mutex";
        private static Mutex appMutex;
        private static NotifyIcon trayIcon;
        private static Process daemonProcess;
        private static string baseDir;
        private static string pythonExe;
        private static System.Windows.Forms.Timer repoRefreshTimer;
        private static bool isExiting = false;

        private static void EnableDpiAwareness()
        {
            try { SetProcessDpiAwareness(2); }
            catch
            {
                try { SetProcessDPIAware(); } catch { }
            }
        }

        private static void SetupWebView2Resolution(string appBase)
        {
            string wvDir = Path.Combine(appBase, "webview2");
            if (Directory.Exists(wvDir))
            {
                try { SetDllDirectory(wvDir); } catch { }
                AppDomain.CurrentDomain.AssemblyResolve += (sender, args) =>
                {
                    string name = new AssemblyName(args.Name).Name + ".dll";
                    string candidate = Path.Combine(wvDir, name);
                    return File.Exists(candidate) ? Assembly.LoadFrom(candidate) : null;
                };
            }
        }

        [STAThread]
        static void Main(string[] args)
        {
            EnableDpiAwareness();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            baseDir = AppDomain.CurrentDomain.BaseDirectory;
            SetupWebView2Resolution(baseDir);

            if (args.Length == 1 && args[0] == "--watch-desktop")
            {
                WatchDesktop.RunDesktop();
                return;
            }

            pythonExe = FindPythonExecutable();

            if (args.Length == 1 && (args[0] == "--ui" || args[0] == "--wizard"))
            {
                RunWebUiEntry(args[0] == "--wizard" ? "wizard" : "control");
                return;
            }

            bool isAutostart = false;
            foreach (string arg in args)
            {
                if (arg.Equals("--autostart", StringComparison.OrdinalIgnoreCase) ||
                    arg.Equals("/autostart", StringComparison.OrdinalIgnoreCase) ||
                    arg.Equals("-s", StringComparison.OrdinalIgnoreCase) ||
                    arg.Equals("--silent", StringComparison.OrdinalIgnoreCase))
                {
                    isAutostart = true;
                    break;
                }
            }

            bool createdNew = false;
            bool isOwned = false;
            try
            {
                appMutex = new Mutex(true, MutexName, out createdNew);
                if (createdNew)
                {
                    isOwned = true;
                }
                else
                {
                    try { isOwned = appMutex.WaitOne(0, false); }
                    catch (AbandonedMutexException) { isOwned = true; }
                }
            }
            catch (Exception)
            {
                isOwned = false;
            }

            if (!isOwned)
            {
                if (!isAutostart) LaunchControlCenter();
                return;
            }

            try
            {
                InitTrayIcon();
                StartDaemonProcess(true);
                if (!isAutostart) LaunchControlCenter();

                repoRefreshTimer = new System.Windows.Forms.Timer();
                repoRefreshTimer.Interval = 30000;
                repoRefreshTimer.Tick += (s, e) =>
                {
                    CheckAndRestartDaemonIfNeeded();
                    UpdateTrayTooltip();
                };
                repoRefreshTimer.Start();

                Application.Run(new ApplicationContext());
            }
            catch (Exception ex)
            {
                string logFile = Path.Combine(baseDir, "svn_monitor.log");
                try { File.AppendAllText(logFile, string.Format("\n[FATAL] Startup crash: {0}\n", ex.ToString())); } catch { }
            }
            finally
            {
                Cleanup();
            }
        }

        // Kept in a separate non-inlined method so WebView2 assemblies load only after AssemblyResolve is registered.
        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        private static void RunWebUiEntry(string mode)
        {
            WebUiWindow.Run(baseDir, pythonExe, mode);
        }

        private static string FindPythonExecutable()
        {
            string localPythonw = Path.Combine(baseDir, "pythonw.exe");
            if (File.Exists(localPythonw)) return localPythonw;

            foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
            {
                string cleanDir = dir.Trim().Trim('"');
                if (string.IsNullOrEmpty(cleanDir)) continue;
                string candidate = Path.Combine(cleanDir, "pythonw.exe");
                if (File.Exists(candidate)) return candidate;
            }

            try
            {
                string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                string pyDir = Path.Combine(localAppData, @"Programs\Python");
                if (Directory.Exists(pyDir))
                {
                    foreach (string d in Directory.GetDirectories(pyDir, "Python*"))
                    {
                        string cand = Path.Combine(d, "pythonw.exe");
                        if (File.Exists(cand)) return cand;
                    }
                }
            }
            catch { }

            try
            {
                using (var root = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@"Software\Python\PythonCore"))
                {
                    if (root != null)
                    {
                        foreach (string subKeyName in root.GetSubKeyNames())
                        {
                            using (var installPathKey = root.OpenSubKey(subKeyName + @"\InstallPath"))
                            {
                                if (installPathKey != null)
                                {
                                    object val = installPathKey.GetValue("");
                                    if (val != null)
                                    {
                                        string p = Path.Combine(val.ToString().Trim(), "pythonw.exe");
                                        if (File.Exists(p)) return p;
                                    }
                                }
                            }
                        }
                    }
                }
            }
            catch { }

            try
            {
                string userPath = Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.User) ?? "";
                string sysPath = Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Machine) ?? "";
                string procPath = Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Process) ?? "";
                string combined = userPath + ";" + sysPath + ";" + procPath;
                foreach (string dir in combined.Split(';'))
                {
                    string cleanDir = dir.Trim().Trim('\"');
                    if (string.IsNullOrEmpty(cleanDir)) continue;
                    string candidate = Path.Combine(cleanDir, "pythonw.exe");
                    if (File.Exists(candidate)) return candidate;
                }
            }
            catch { }

            return "pythonw.exe";
        }

        private static System.ComponentModel.Container components = new System.ComponentModel.Container();

        private static Icon CreateTrayShieldIcon()
        {
            int w = 0;
            int h = 0;
            try
            {
                w = GetSystemMetrics(49); // SM_CXSMICON
                h = GetSystemMetrics(50); // SM_CYSMICON
            }
            catch { }
            int size = Math.Max(16, Math.Max(w, h));
            if (size > 64) size = 64;

            using (var bmp = new Bitmap(size, size, System.Drawing.Imaging.PixelFormat.Format32bppArgb))
            using (var g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                g.Clear(Color.Transparent);

                float s = size;
                float cx = s * 0.50f;
                float topY = s * 0.04f;
                float shoulderY = s * 0.18f;
                float midY = s * 0.52f;
                float bottomY = s * 0.96f;
                float leftX = s * 0.08f;
                float rightX = s * 0.92f;

                using (var shield = new GraphicsPath())
                {
                    shield.AddLine(cx, topY, rightX, shoulderY);
                    shield.AddLine(rightX, shoulderY, rightX, midY);
                    shield.AddBezier(rightX, midY, rightX, s * 0.76f, s * 0.74f, s * 0.90f, cx, bottomY);
                    shield.AddBezier(cx, bottomY, s * 0.26f, s * 0.90f, leftX, s * 0.76f, leftX, midY);
                    shield.AddLine(leftX, midY, leftX, shoulderY);
                    shield.CloseFigure();

                    using (var fill = new LinearGradientBrush(
                        new PointF(s * 0.12f, topY),
                        new PointF(s * 0.88f, bottomY),
                        Color.FromArgb(255, 52, 211, 153),
                        Color.FromArgb(255, 4, 120, 87)))
                    {
                        var blend = new ColorBlend(3);
                        blend.Colors = new Color[]
                        {
                            Color.FromArgb(255, 52, 211, 153),  // #34D399
                            Color.FromArgb(255, 16, 185, 129),  // #10B981
                            Color.FromArgb(255, 4, 120, 87)     // #047857
                        };
                        blend.Positions = new float[] { 0.0f, 0.52f, 1.0f };
                        fill.InterpolationColors = blend;
                        g.FillPath(fill, shield);
                    }

                    // Right-half subtle facet matching app_icon.svg
                    using (var rightHalf = new GraphicsPath())
                    {
                        rightHalf.AddLine(cx, topY, rightX, shoulderY);
                        rightHalf.AddLine(rightX, shoulderY, rightX, midY);
                        rightHalf.AddBezier(rightX, midY, rightX, s * 0.76f, s * 0.74f, s * 0.90f, cx, bottomY);
                        rightHalf.CloseFigure();
                        using (var facetBrush = new SolidBrush(Color.FromArgb(46, 2, 44, 34)))
                        {
                            g.FillPath(facetBrush, rightHalf);
                        }
                    }

                    // Subtle rim for sharp contrast on both dark and light taskbars
                    using (var rimPen = new Pen(Color.FromArgb(145, 6, 78, 59), Math.Max(1f, s * 0.045f)))
                    {
                        rimPen.LineJoin = LineJoin.Round;
                        g.DrawPath(rimPen, shield);
                    }
                }

                // Bold crisp white checkmark
                float penW = Math.Max(2.0f, s * 0.135f);
                using (var checkPen = new Pen(Color.White, penW))
                {
                    checkPen.StartCap = LineCap.Round;
                    checkPen.EndCap = LineCap.Round;
                    checkPen.LineJoin = LineJoin.Round;
                    g.DrawLines(checkPen, new PointF[]
                    {
                        new PointF(s * 0.29f, s * 0.51f),
                        new PointF(s * 0.44f, s * 0.67f),
                        new PointF(s * 0.73f, s * 0.35f)
                    });
                }

                IntPtr hIcon = bmp.GetHicon();
                try
                {
                    using (var temp = Icon.FromHandle(hIcon))
                    {
                        return (Icon)temp.Clone();
                    }
                }
                finally
                {
                    DestroyIcon(hIcon);
                }
            }
        }

        private static void InitTrayIcon()
        {
            if (trayIcon != null)
            {
                try { trayIcon.Visible = false; trayIcon.Dispose(); } catch { }
            }

            trayIcon = new NotifyIcon(components);

            try
            {
                trayIcon.Icon = CreateTrayShieldIcon();
            }
            catch
            {
                string icoPath = Path.Combine(baseDir, "app_icon.ico");
                if (File.Exists(icoPath))
                {
                    try { trayIcon.Icon = new Icon(icoPath, SystemInformation.SmallIconSize); }
                    catch { trayIcon.Icon = SystemIcons.Shield; }
                }
                else
                {
                    trayIcon.Icon = SystemIcons.Shield;
                }
            }

            trayIcon.Text = "SVN Risk Guard · 实时守护中";
            trayIcon.Visible = true;

            trayIcon.MouseClick += (s, e) =>
            {
                if (e.Button == MouseButtons.Left)
                {
                    LaunchControlCenter();
                }
            };

            RebuildContextMenu();
        }

        private static void UpdateTrayTooltip()
        {
            if (trayIcon == null) return;
            int count = GetRepoCount();
            bool running = daemonProcess != null && !daemonProcess.HasExited;
            string status = running ? string.Format("实时守护中 ({0} 仓库)", count) : "守护进程未运行";
            string text = "SVN Risk Guard\n" + status;
            trayIcon.Text = text.Substring(0, Math.Min(63, text.Length));
        }

        private static int GetRepoCount()
        {
            try
            {
                string stateFile = Path.Combine(baseDir, "repo_states.json");
                if (File.Exists(stateFile))
                {
                    string content = File.ReadAllText(stateFile);
                    int matches = 0;
                    int idx = 0;
                    while ((idx = content.IndexOf("\":", idx)) != -1)
                    {
                        matches++;
                        idx += 2;
                    }
                    return matches > 0 ? matches : 1;
                }
            }
            catch { }
            return 0;
        }

        private static List<string> LoadMonitoredRepos()
        {
            List<string> repos = new List<string>();
            try
            {
                string stateFile = Path.Combine(baseDir, "repo_states.json");
                if (File.Exists(stateFile))
                {
                    string json = File.ReadAllText(stateFile, Encoding.UTF8);
                    string[] lines = json.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
                    foreach (string rawLine in lines)
                    {
                        string line = rawLine.Trim();
                        if (line.StartsWith("\"") && line.Contains("\":"))
                        {
                            int endIdx = line.IndexOf("\":", 1);
                            if (endIdx > 1)
                            {
                                string repoPath = line.Substring(1, endIdx - 1).Replace("\\\\", "\\");
                                if (Directory.Exists(repoPath))
                                {
                                    repos.Add(repoPath);
                                }
                            }
                        }
                    }
                }
            }
            catch { }
            return repos;
        }

        private static ToolStripMenuItem StyledItem(string text, EventHandler onClick = null, bool primary = false)
        {
            var item = new ToolStripMenuItem(text);
            item.Font = WatchDesktop.CreateAppFont(9f, primary);
            item.Padding = new Padding(10, 6, 18, 6);
            if (primary) item.Tag = "primary";
            if (onClick != null) item.Click += onClick;
            return item;
        }

        private static void ApplyDropDownRoundedChrome(ToolStripDropDown dropDown)
        {
            if (dropDown == null || !dropDown.IsHandleCreated) return;
            try
            {
                int dark = 1;
                DwmSetWindowAttribute(dropDown.Handle, 20, ref dark, sizeof(int));
                int round = 2; // DWMWCP_ROUND
                int hr = DwmSetWindowAttribute(dropDown.Handle, 33, ref round, sizeof(int));
                if (hr == 0)
                {
                    int borderRef = (61 << 16) | (47 << 8) | 40; // #282F3D
                    DwmSetWindowAttribute(dropDown.Handle, 34, ref borderRef, sizeof(int));
                    dropDown.Tag = "dwm-rounded";
                    if (dropDown.Region != null)
                    {
                        dropDown.Region.Dispose();
                        dropDown.Region = null;
                    }
                    return;
                }
            }
            catch { }

            // Windows 10 fallback: clip popup window to a rounded rectangle region.
            try
            {
                if (dropDown.Width > 4 && dropDown.Height > 4)
                {
                    using (var path = AegisMenuRenderer.CreateRoundedPath(new Rectangle(0, 0, dropDown.Width, dropDown.Height), 8))
                    {
                        var oldRegion = dropDown.Region;
                        dropDown.Region = new Region(path);
                        if (oldRegion != null) oldRegion.Dispose();
                    }
                }
            }
            catch { }
        }

        private static void StyleDropDown(ToolStripDropDown dropDown)
        {
            dropDown.Renderer = new AegisMenuRenderer();
            dropDown.BackColor = Color.FromArgb(22, 26, 35);
            dropDown.Padding = new Padding(0, 6, 0, 6);
            var menu = dropDown as ToolStripDropDownMenu;
            if (menu != null)
            {
                menu.ShowImageMargin = false;
                menu.ShowCheckMargin = false;
            }
            dropDown.HandleCreated += (s, e) => ApplyDropDownRoundedChrome(dropDown);
            dropDown.Opened += (s, e) => ApplyDropDownRoundedChrome(dropDown);
            dropDown.SizeChanged += (s, e) =>
            {
                if (dropDown.Tag as string != "dwm-rounded")
                    ApplyDropDownRoundedChrome(dropDown);
            };
        }

        private static void RebuildContextMenu()
        {
            if (trayIcon == null) return;

            ContextMenuStrip menu = new ContextMenuStrip();
            StyleDropDown(menu);

            menu.Items.Add(StyledItem("打开控制中心", (s, e) => LaunchControlCenter(), primary: true));
            menu.Items.Add(new ToolStripSeparator());

            List<string> repos = LoadMonitoredRepos();

            ToolStripMenuItem menuDiff = StyledItem(string.Format("最新改动审查  ({0})", repos.Count));
            StyleDropDown(menuDiff.DropDown);
            menu.Items.Add(menuDiff);

            ToolStripMenuItem menuAd = StyledItem(string.Format("广告专项审计  ({0})", repos.Count));
            StyleDropDown(menuAd.DropDown);
            menu.Items.Add(menuAd);

            RebuildSubmenus(menuDiff, menuAd);

            menu.Items.Add(new ToolStripSeparator());

            menu.Items.Add(StyledItem("打开审计报告目录", (s, e) =>
            {
                string rDir = Path.Combine(baseDir, "reports");
                if (!Directory.Exists(rDir)) Directory.CreateDirectory(rDir);
                Process.Start("explorer.exe", rDir);
            }));

            menu.Items.Add(StyledItem("查看运行日志", (s, e) =>
            {
                string logFile = Path.Combine(baseDir, "svn_monitor.log");
                if (File.Exists(logFile)) Process.Start("notepad.exe", logFile);
            }));

            menu.Items.Add(new ToolStripSeparator());

            menu.Items.Add(StyledItem("重启后台服务", (s, e) =>
            {
                StopDaemonProcess();
                Thread.Sleep(500);
                StartDaemonProcess();
                RebuildContextMenu();
            }));

            menu.Items.Add(StyledItem("退出 SVN Risk Guard", (s, e) =>
            {
                isExiting = true;
                Application.Exit();
            }));

            menu.Opening += (s, e) => RebuildSubmenus(menuDiff, menuAd);
            trayIcon.ContextMenuStrip = menu;
        }

        private static void RebuildSubmenus(ToolStripMenuItem menuDiff, ToolStripMenuItem menuAd)
        {
            List<string> repos = LoadMonitoredRepos();
            menuDiff.Text = string.Format("最新改动审查  ({0})", repos.Count);
            menuAd.Text = string.Format("广告专项审计  ({0})", repos.Count);

            menuDiff.DropDownItems.Clear();
            menuDiff.DropDownItems.Add(StyledItem("选择本地目录…", (s, e) => SelectFolderAndRunAudit("diff")));
            if (repos.Count > 0) menuDiff.DropDownItems.Add(new ToolStripSeparator());
            foreach (string r in repos)
            {
                string rName = Path.GetFileName(r.TrimEnd('\\', '/'));
                string targetRepo = r;
                menuDiff.DropDownItems.Add(StyledItem(rName, (s, e) => RunAuditAsync(targetRepo, "diff")));
            }

            menuAd.DropDownItems.Clear();
            menuAd.DropDownItems.Add(StyledItem("选择本地目录…", (s, e) => SelectFolderAndRunAudit("full_ad")));
            if (repos.Count > 0) menuAd.DropDownItems.Add(new ToolStripSeparator());
            foreach (string r in repos)
            {
                string rName = Path.GetFileName(r.TrimEnd('\\', '/'));
                string targetRepo = r;
                menuAd.DropDownItems.Add(StyledItem(rName, (s, e) => RunAuditAsync(targetRepo, "full_ad")));
            }
        }

        private static void SelectFolderAndRunAudit(string auditMode)
        {
            using (FolderBrowserDialog fbd = new FolderBrowserDialog())
            {
                fbd.Description = "选择要进行代码审查的本地项目目录";
                fbd.ShowNewFolderButton = false;
                if (fbd.ShowDialog() == DialogResult.OK && Directory.Exists(fbd.SelectedPath))
                {
                    RunAuditAsync(fbd.SelectedPath, auditMode);
                }
            }
        }

        private static void RunAuditAsync(string repoPath, string auditMode)
        {
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    string script = Path.Combine(baseDir, "manual_checker.py");
                    ProcessStartInfo psi = new ProcessStartInfo
                    {
                        FileName = pythonExe,
                        Arguments = string.Format("-X utf8 \"{0}\" --repo \"{1}\" --mode {2}", script, repoPath, auditMode),
                        WorkingDirectory = baseDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        WindowStyle = ProcessWindowStyle.Hidden
                    };
                    psi.EnvironmentVariables["PYTHONUTF8"] = "1";
                    psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                    Process.Start(psi);
                }
                catch (Exception ex)
                {
                    MessageBox.Show("启动审计失败: " + ex.Message, "SVN Risk Guard", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
            });
        }

        public static void StartDaemonProcess(bool isAutostart = false)
        {
            if (daemonProcess != null && !daemonProcess.HasExited) return;

            try
            {
                string mainScript = Path.Combine(baseDir, "main.py");
                string extraArgs = isAutostart ? " --autostart" : "";
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = pythonExe,
                    Arguments = string.Format("-X utf8 \"{0}\" --daemon{1}", mainScript, extraArgs),
                    WorkingDirectory = baseDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden
                };
                psi.EnvironmentVariables["PYTHONUTF8"] = "1";
                daemonProcess = Process.Start(psi);
            }
            catch (Exception ex)
            {
                string logFile = Path.Combine(baseDir, "svn_monitor.log");
                try { File.AppendAllText(logFile, string.Format("\n[ERROR] Failed to start daemonProcess: {0}\n", ex.Message)); } catch { }
            }
        }

        public static void StopDaemonProcess()
        {
            if (daemonProcess != null)
            {
                try
                {
                    if (!daemonProcess.HasExited)
                    {
                        daemonProcess.Kill();
                        daemonProcess.WaitForExit(2000);
                    }
                }
                catch { }
                daemonProcess = null;
            }

            try
            {
                string pidFile = Path.Combine(baseDir, "svn_monitor.pid");
                if (File.Exists(pidFile))
                {
                    string pidStr = File.ReadAllText(pidFile).Trim();
                    int pid;
                    if (int.TryParse(pidStr, out pid))
                    {
                        try
                        {
                            Process p = Process.GetProcessById(pid);
                            if (!p.HasExited) p.Kill();
                        }
                        catch { }
                    }
                    File.Delete(pidFile);
                }
            }
            catch { }
        }

        private static void CheckAndRestartDaemonIfNeeded()
        {
            if (isExiting) return;
            if (daemonProcess == null || daemonProcess.HasExited)
            {
                StartDaemonProcess();
            }
        }

        public static void LaunchControlCenter()
        {
            try
            {
                string selfExe = Application.ExecutablePath;
                if (File.Exists(selfExe))
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = selfExe,
                        Arguments = "--ui",
                        WorkingDirectory = baseDir,
                        UseShellExecute = false,
                    });
                    return;
                }
            }
            catch { }

            try
            {
                string script = Path.Combine(baseDir, "control_center.py");
                Process.Start(new ProcessStartInfo
                {
                    FileName = pythonExe,
                    Arguments = string.Format("-X utf8 \"{0}\"", script),
                    WorkingDirectory = baseDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                });
            }
            catch { }
        }

        private static void Cleanup()
        {
            if (repoRefreshTimer != null)
            {
                repoRefreshTimer.Stop();
                repoRefreshTimer.Dispose();
            }

            if (trayIcon != null)
            {
                trayIcon.Visible = false;
                trayIcon.Dispose();
                trayIcon = null;
            }

            StopDaemonProcess();

            if (appMutex != null)
            {
                try { appMutex.ReleaseMutex(); } catch { }
                appMutex.Dispose();
                appMutex = null;
            }
        }
    }
}
