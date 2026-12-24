using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace SVNRiskGuard
{
    internal sealed class WebUiWindow : Form
    {
        private const string WindowMutexName = @"Local\SVN.RiskGuard.ControlCenter";
        private const string ControlTitle = "SVN Risk Guard";
        private const string WizardTitle = "SVN Risk Guard · 安装向导";

        private const int WM_NCHITTEST = 0x0084;
        private const int WM_NCLBUTTONDOWN = 0x00A1;
        private const int WM_GETMINMAXINFO = 0x0024;
        private const int HTCAPTION = 2;
        private const int HTLEFT = 10, HTRIGHT = 11, HTTOP = 12, HTTOPLEFT = 13, HTTOPRIGHT = 14, HTBOTTOM = 15, HTBOTTOMLEFT = 16, HTBOTTOMRIGHT = 17;

        [StructLayout(LayoutKind.Sequential)]
        private struct POINT { public int X; public int Y; }

        [StructLayout(LayoutKind.Sequential)]
        private struct MINMAXINFO
        {
            public POINT ptReserved;
            public POINT ptMaxSize;
            public POINT ptMaxPosition;
            public POINT ptMinTrackSize;
            public POINT ptMaxTrackSize;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct MARGINS { public int Left, Right, Top, Bottom; }

        [DllImport("user32.dll")]
        private static extern bool ReleaseCapture();

        [DllImport("user32.dll")]
        private static extern IntPtr SendMessage(IntPtr hWnd, int msg, int wParam, int lParam);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        private static extern IntPtr FindWindow(string lpClassName, string lpWindowName);

        [DllImport("user32.dll")]
        private static extern bool IsIconic(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern bool ShowWindowAsync(IntPtr hWnd, int nCmdShow);

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        [DllImport("dwmapi.dll")]
        private static extern int DwmExtendFrameIntoClientArea(IntPtr hWnd, ref MARGINS pMarInset);

        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        private static extern int SetCurrentProcessExplicitAppUserModelID(string appId);

        private readonly string baseDir;
        private readonly string pythonExe;
        private readonly string mode;
        private readonly float dpiScale;
        private readonly WebView2 webView = new WebView2();
        private readonly JavaScriptSerializer json = new JavaScriptSerializer();
        private Process apiProcess;
        private Rectangle lastNormalBounds;
        private bool restoreMaximized;
        private bool windowReady;

        private WebUiWindow(string baseDir, string pythonExe, string mode)
        {
            this.baseDir = baseDir;
            this.pythonExe = pythonExe;
            this.mode = mode;

            using (var g = Graphics.FromHwnd(IntPtr.Zero))
                dpiScale = Math.Max(1.0f, Math.Min(2.25f, g.DpiX / 96f));

            Text = mode == "wizard" ? WizardTitle : ControlTitle;
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Color.FromArgb(11, 13, 17);
            DoubleBuffered = true;

            int minW = S(mode == "wizard" ? 640 : 880);
            int minH = S(560);
            MinimumSize = new Size(minW, minH);

            int defaultW = S(mode == "wizard" ? 720 : 1120);
            int defaultH = S(mode == "wizard" ? 680 : 730);
            var area = Screen.PrimaryScreen.WorkingArea;
            int w = Math.Min(defaultW, Math.Max(minW, area.Width - S(48)));
            int h = Math.Min(defaultH, Math.Max(minH, area.Height - S(48)));
            Rectangle initialBounds = CenterOnArea(area, w, h);

            if (mode == "control")
            {
                Rectangle savedBounds;
                bool savedMax;
                if (TryLoadWindowState(minW, minH, out savedBounds, out savedMax))
                {
                    initialBounds = savedBounds;
                    restoreMaximized = savedMax;
                }
            }

            lastNormalBounds = initialBounds;
            Bounds = initialBounds;

            string icoPath = Path.Combine(baseDir, "app_icon.ico");
            if (File.Exists(icoPath))
            {
                try { Icon = new Icon(icoPath); } catch { }
            }

            webView.Dock = DockStyle.Fill;
            webView.DefaultBackgroundColor = Color.FromArgb(11, 13, 17);
            Controls.Add(webView);

            Load += OnFormLoad;
            Shown += OnFormShown;
            LocationChanged += OnBoundsChanged;
            SizeChanged += OnBoundsChanged;
            ResizeEnd += OnResizeEnd;
            FormClosing += OnFormClosing;
            FormClosed += OnFormClosed;
        }

        private int S(int px) { return Math.Max(1, (int)Math.Round(px * dpiScale)); }

        private static Rectangle CenterOnArea(Rectangle area, int width, int height)
        {
            int w = Math.Min(width, area.Width);
            int h = Math.Min(height, area.Height);
            int x = area.Left + Math.Max(0, (area.Width - w) / 2);
            int y = area.Top + Math.Max(0, (area.Height - h) / 2);
            return new Rectangle(x, y, w, h);
        }

        private static string GetWindowStatePath()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SVN Risk Guard",
                "window_state.json"
            );
        }

        private bool IsTitlebarVisibleOnAnyScreen(Rectangle rect)
        {
            var titlebar = new Rectangle(rect.Left, rect.Top, rect.Width, Math.Min(rect.Height, S(44)));
            int minVisibleW = Math.Min(rect.Width, S(120));
            int minVisibleH = Math.Min(titlebar.Height, S(28));
            foreach (var screen in Screen.AllScreens)
            {
                var inter = Rectangle.Intersect(screen.WorkingArea, titlebar);
                if (inter.Width >= minVisibleW && inter.Height >= minVisibleH)
                    return true;
            }
            return false;
        }

        private bool TryLoadWindowState(int minW, int minH, out Rectangle bounds, out bool maximized)
        {
            bounds = Rectangle.Empty;
            maximized = false;
            try
            {
                string path = GetWindowStatePath();
                if (!File.Exists(path)) return false;
                string raw = File.ReadAllText(path, Encoding.UTF8);
                var data = json.Deserialize<Dictionary<string, object>>(raw);
                if (data == null || !data.ContainsKey("x") || !data.ContainsKey("y") ||
                    !data.ContainsKey("width") || !data.ContainsKey("height"))
                    return false;

                int x = Convert.ToInt32(data["x"]);
                int y = Convert.ToInt32(data["y"]);
                int w = Math.Max(minW, Convert.ToInt32(data["width"]));
                int h = Math.Max(minH, Convert.ToInt32(data["height"]));
                maximized = data.ContainsKey("maximized") && Convert.ToBoolean(data["maximized"]);

                var candidate = new Rectangle(x, y, w, h);
                if (!IsTitlebarVisibleOnAnyScreen(candidate))
                {
                    var area = Screen.PrimaryScreen.WorkingArea;
                    bounds = CenterOnArea(area, w, h);
                    return true;
                }

                var targetArea = Screen.FromRectangle(candidate).WorkingArea;
                w = Math.Min(w, targetArea.Width);
                h = Math.Min(h, targetArea.Height);
                bounds = new Rectangle(x, y, w, h);
                return true;
            }
            catch
            {
                return false;
            }
        }

        private void SaveWindowState()
        {
            if (mode != "control" || !windowReady) return;
            try
            {
                Rectangle normal = WindowState == FormWindowState.Normal ? Bounds : lastNormalBounds;
                if (normal.Width < MinimumSize.Width || normal.Height < MinimumSize.Height) return;

                string path = GetWindowStatePath();
                string dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);

                var payload = new Dictionary<string, object>
                {
                    { "x", normal.X },
                    { "y", normal.Y },
                    { "width", normal.Width },
                    { "height", normal.Height },
                    { "maximized", WindowState == FormWindowState.Maximized },
                };
                string tmp = path + ".tmp";
                File.WriteAllText(tmp, json.Serialize(payload), new UTF8Encoding(false));
                if (File.Exists(path)) File.Delete(path);
                File.Move(tmp, path);
            }
            catch { }
        }

        private void OnFormShown(object sender, EventArgs e)
        {
            if (WindowState == FormWindowState.Normal)
                lastNormalBounds = Bounds;
            windowReady = true;
        }

        private void OnBoundsChanged(object sender, EventArgs e)
        {
            if (!windowReady) return;
            if (WindowState == FormWindowState.Normal && Bounds.Width >= MinimumSize.Width && Bounds.Height >= MinimumSize.Height)
                lastNormalBounds = Bounds;
        }

        private void OnResizeEnd(object sender, EventArgs e)
        {
            SaveWindowState();
        }

        private void OnFormClosing(object sender, FormClosingEventArgs e)
        {
            SaveWindowState();
        }

        private void ApplyWindowChrome(bool dark)
        {
            try
            {
                int darkVal = dark ? 1 : 0;
                DwmSetWindowAttribute(Handle, 20, ref darkVal, sizeof(int));
                int round = 2; // DWMWCP_ROUND
                DwmSetWindowAttribute(Handle, 33, ref round, sizeof(int));
                var margins = new MARGINS { Left = 0, Right = 0, Top = 0, Bottom = 1 };
                DwmExtendFrameIntoClientArea(Handle, ref margins);
            }
            catch { }
        }

        private async void OnFormLoad(object sender, EventArgs e)
        {
            Bounds = lastNormalBounds;
            if (restoreMaximized)
                WindowState = FormWindowState.Maximized;
            ApplyWindowChrome(true);
            try
            {
                string url = StartApiServer();
                if (string.IsNullOrEmpty(url))
                {
                    MessageBox.Show("无法启动本地界面服务，请检查 Python 环境。", "SVN Risk Guard", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    Close();
                    return;
                }

                string userData = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "SVN Risk Guard", "WebView2"
                );
                Directory.CreateDirectory(userData);

                var options = new CoreWebView2EnvironmentOptions("--proxy-bypass-list=127.0.0.1;localhost");
                var env = await CoreWebView2Environment.CreateAsync(null, userData, options);
                await webView.EnsureCoreWebView2Async(env);

                var settings = webView.CoreWebView2.Settings;
                settings.AreDefaultContextMenusEnabled = false;
                settings.AreDevToolsEnabled = false;
                settings.IsStatusBarEnabled = false;
                settings.IsZoomControlEnabled = false;
                settings.AreDefaultScriptDialogsEnabled = true;

                webView.CoreWebView2.WebMessageReceived += OnWebMessage;
                webView.CoreWebView2.Navigate(url);
            }
            catch (Exception ex)
            {
                MessageBox.Show("界面初始化失败: " + ex.Message, "SVN Risk Guard", MessageBoxButtons.OK, MessageBoxIcon.Error);
                Close();
            }
        }

        private string StartApiServer()
        {
            string script = Path.Combine(baseDir, "ui_server.py");
            if (!File.Exists(script)) return null;

            string pyConsole = Path.Combine(Path.GetDirectoryName(pythonExe) ?? "", "python.exe");
            string exe = File.Exists(pyConsole) ? pyConsole : pythonExe;

            var psi = new ProcessStartInfo
            {
                FileName = exe,
                Arguments = string.Format("-B -X utf8 \"{0}\" --mode {1}", script, mode),
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
            };
            psi.EnvironmentVariables["PYTHONUTF8"] = "1";
            psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";

            apiProcess = Process.Start(psi);
            if (apiProcess == null) return null;

            string readyLine = null;
            var reader = new Thread(() =>
            {
                try { readyLine = apiProcess.StandardOutput.ReadLine(); } catch { }
            }) { IsBackground = true };
            reader.Start();
            if (!reader.Join(8000) || string.IsNullOrEmpty(readyLine))
            {
                StopApiServer();
                return null;
            }

            var payload = json.Deserialize<Dictionary<string, object>>(readyLine);
            if (payload == null || !payload.ContainsKey("port"))
            {
                StopApiServer();
                return null;
            }
            int port = Convert.ToInt32(payload["port"]);
            return string.Format("http://127.0.0.1:{0}/?mode={1}", port, mode);
        }

        private void StopApiServer()
        {
            if (apiProcess == null) return;
            try
            {
                if (!apiProcess.HasExited)
                {
                    apiProcess.Kill();
                    apiProcess.WaitForExit(1500);
                }
            }
            catch { }
            try { apiProcess.Dispose(); } catch { }
            apiProcess = null;
        }

        private void OnWebMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            try
            {
                var msg = json.Deserialize<Dictionary<string, object>>(e.WebMessageAsJson);
                if (msg == null || !msg.ContainsKey("type")) return;
                string type = Convert.ToString(msg["type"]);
                string id = msg.ContainsKey("id") ? Convert.ToString(msg["id"]) : null;

                switch (type)
                {
                    case "win_drag":
                        ReleaseCapture();
                        SendMessage(Handle, WM_NCLBUTTONDOWN, HTCAPTION, 0);
                        break;
                    case "win_min":
                        WindowState = FormWindowState.Minimized;
                        break;
                    case "win_max":
                        WindowState = WindowState == FormWindowState.Maximized
                            ? FormWindowState.Normal
                            : FormWindowState.Maximized;
                        SaveWindowState();
                        break;
                    case "win_close":
                        Close();
                        break;
                    case "theme_dark":
                        BackColor = Color.FromArgb(11, 13, 17);
                        webView.DefaultBackgroundColor = BackColor;
                        ApplyWindowChrome(true);
                        break;
                    case "theme_light":
                        BackColor = Color.FromArgb(243, 245, 248);
                        webView.DefaultBackgroundColor = BackColor;
                        ApplyWindowChrome(false);
                        break;
                    case "pick_folder":
                        string title = msg.ContainsKey("title") ? Convert.ToString(msg["title"]) : "选择目录";
                        string initial = msg.ContainsKey("initialPath") ? Convert.ToString(msg["initialPath"]) : "";
                        string picked = null;
                        using (var dlg = new FolderBrowserDialog())
                        {
                            dlg.Description = title;
                            dlg.ShowNewFolderButton = true;
                            if (!string.IsNullOrEmpty(initial) && Directory.Exists(initial))
                                dlg.SelectedPath = initial;
                            if (dlg.ShowDialog(this) == DialogResult.OK)
                                picked = dlg.SelectedPath;
                        }
                        var reply = new Dictionary<string, object> { { "id", id }, { "path", picked } };
                        webView.CoreWebView2.PostWebMessageAsJson(json.Serialize(reply));
                        break;
                    case "pick_file":
                        string fTitle = msg.ContainsKey("title") ? Convert.ToString(msg["title"]) : "选择文件";
                        string filter = msg.ContainsKey("filter") ? Convert.ToString(msg["filter"]) : "ZIP 发布包 (*.zip)|*.zip|所有文件 (*.*)|*.*";
                        string pickedFile = null;
                        using (var fdlg = new OpenFileDialog())
                        {
                            fdlg.Title = fTitle;
                            fdlg.Filter = filter;
                            fdlg.CheckFileExists = true;
                            if (fdlg.ShowDialog(this) == DialogResult.OK)
                                pickedFile = fdlg.FileName;
                        }
                        var fReply = new Dictionary<string, object> { { "id", id }, { "path", pickedFile } };
                        webView.CoreWebView2.PostWebMessageAsJson(json.Serialize(fReply));
                        break;
                }
            }
            catch { }
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_GETMINMAXINFO)
            {
                var info = (MINMAXINFO)Marshal.PtrToStructure(m.LParam, typeof(MINMAXINFO));
                var screen = Screen.FromHandle(Handle);
                var work = screen.WorkingArea;
                var bounds = screen.Bounds;
                info.ptMaxPosition.X = work.Left - bounds.Left;
                info.ptMaxPosition.Y = work.Top - bounds.Top;
                info.ptMaxSize.X = work.Width;
                info.ptMaxSize.Y = work.Height;
                Marshal.StructureToPtr(info, m.LParam, true);
                m.Result = IntPtr.Zero;
                return;
            }

            if (m.Msg == WM_NCHITTEST && WindowState == FormWindowState.Normal)
            {
                int x = (short)(m.LParam.ToInt64() & 0xFFFF);
                int y = (short)((m.LParam.ToInt64() >> 16) & 0xFFFF);
                Point pt = PointToClient(new Point(x, y));
                int grip = S(6);
                bool left = pt.X <= grip;
                bool right = pt.X >= ClientSize.Width - grip;
                bool top = pt.Y <= grip;
                bool bottom = pt.Y >= ClientSize.Height - grip;

                if (top && left) { m.Result = (IntPtr)HTTOPLEFT; return; }
                if (top && right) { m.Result = (IntPtr)HTTOPRIGHT; return; }
                if (bottom && left) { m.Result = (IntPtr)HTBOTTOMLEFT; return; }
                if (bottom && right) { m.Result = (IntPtr)HTBOTTOMRIGHT; return; }
                if (left) { m.Result = (IntPtr)HTLEFT; return; }
                if (right) { m.Result = (IntPtr)HTRIGHT; return; }
                if (top) { m.Result = (IntPtr)HTTOP; return; }
                if (bottom) { m.Result = (IntPtr)HTBOTTOM; return; }
            }

            base.WndProc(ref m);
        }

        private void OnFormClosed(object sender, FormClosedEventArgs e)
        {
            StopApiServer();
        }

        private static void ActivateExisting(string title)
        {
            IntPtr hwnd = FindWindow(null, title);
            if (hwnd != IntPtr.Zero)
            {
                if (IsIconic(hwnd)) ShowWindowAsync(hwnd, 9);
                SetForegroundWindow(hwnd);
            }
        }

        internal static void Run(string baseDir, string pythonExe, string mode)
        {
            try { SetCurrentProcessExplicitAppUserModelID("SVN.RiskGuard"); } catch { }

            if (mode == "control")
            {
                bool createdNew;
                using (var mutex = new Mutex(true, WindowMutexName, out createdNew))
                {
                    bool owned = createdNew;
                    if (!owned)
                    {
                        try { owned = mutex.WaitOne(0, false); }
                        catch (AbandonedMutexException) { owned = true; }
                    }
                    if (!owned)
                    {
                        ActivateExisting(ControlTitle);
                        return;
                    }
                    try
                    {
                        Application.Run(new WebUiWindow(baseDir, pythonExe, mode));
                    }
                    finally
                    {
                        try { mutex.ReleaseMutex(); } catch { }
                    }
                }
            }
            else
            {
                Application.Run(new WebUiWindow(baseDir, pythonExe, mode));
            }
        }
    }
}
