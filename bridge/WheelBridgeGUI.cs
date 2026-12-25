// WheelBridgeGUI.cs — GUI single-app bridge: physical wheel -> vJoy Device 1.
//
// Wraps the verified steering relay and adds WheelCheck/iRacing-style filters:
//   - Deadzone: ignore tiny deviations around center (DIPROP_DEADZONE concept).
//   - Smoothing: low-pass (exponential moving average) on the relayed steering.
// Shows live wheel X -> vJoy X, wheel/vJoy/FFB status, Start/Stop, and a log.
//
// FFB self-centering is a best-effort toggle (off by default); it never blocks steering.
//
// Build (from the bridge folder):
//   csc.exe /nologo /target:exe /out:WheelBridgeGUI.exe WheelBridgeGUI.cs ^
//       /reference:SharpDX.dll /reference:SharpDX.DirectInput.dll ^
//       /reference:vJoyInterfaceWrap.dll /reference:System.Windows.Forms.dll ^
//       /reference:System.Drawing.dll
//
// Run: double-click WheelBridgeGUI.exe (needs the DLLs beside it + vJoy installed).

using System;
using System.Drawing;
using System.Threading;
using System.Windows.Forms;
using SharpDX.DirectInput;
using vJoyInterfaceWrap;

static class WheelBridgeGUI
{
    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new MainForm());
    }
}

class MainForm : Form
{
    // brWheel_my enumerates under the G29-spoof identity VID_046D&PID_C24F.
    static readonly Guid WheelProductGuid = new Guid("c24f046d-0000-0000-0000-504944564944");

    const uint VJoyDeviceId = 1;
    const int WheelXMin = 0, WheelXMax = 65535;
    const int VJoyXMin = 0, VJoyXMax = 32767;
    const int WheelCenter = (WheelXMin + WheelXMax) / 2;   // 32767
    const int LoopMs = 5;

    // --- UI controls ---------------------------------------------------------
    Label lblWheelStatus, lblVJoyStatus, lblRelayStatus;
    Label lblWheelX, lblVJoyX;
    ProgressBar barSteer;
    TrackBar trkDeadzone, trkSmoothing;
    Label lblDeadzone, lblSmoothing;
    CheckBox chkFfb;
    Button btnStartStop;
    TextBox txtLog;

    // --- Bridge state --------------------------------------------------------
    volatile bool running;
    Thread worker;
    vJoy vjoy;
    DirectInput di;
    Joystick joy;
    Effect springEffect;
    bool ffbOk;

    // Live filter values (read by the worker thread).
    volatile int deadzone = 150;      // wheel units around center
    volatile int smoothingPct = 20;   // 0..100

    public MainForm()
    {
        Text = "Wheel Bridge — wheel -> vJoy (Forza)";
        ClientSize = new Size(560, 420);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        BuildUi();
        // Auto-start once the form is shown so it is "ready" on double-click.
        Shown += (s, e) => BeginInvoke((MethodInvoker)delegate { StartStop(); });
        FormClosing += (s, e) => StopBridge();
    }

    void BuildUi()
    {
        var status = new TableLayoutPanel { Dock = DockStyle.Top, Height = 70, ColumnCount = 3, RowCount = 1, Padding = new Padding(8) };
        status.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33f));
        status.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33f));
        status.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 34f));
        lblWheelStatus = MkStatus("Wheel: …");
        lblVJoyStatus = MkStatus("vJoy: …");
        lblRelayStatus = MkStatus("Relay: stopped");
        status.Controls.Add(lblWheelStatus, 0, 0);
        status.Controls.Add(lblVJoyStatus, 1, 0);
        status.Controls.Add(lblRelayStatus, 2, 0);
        Controls.Add(status);

        // Live steering readout.
        var live = new Panel { Dock = DockStyle.Top, Height = 70, Padding = new Padding(8) };
        lblWheelX = new Label { Left = 8, Top = 8, Width = 240, Text = "wheel X: —", Font = new Font("Consolas", 12F) };
        lblVJoyX = new Label { Left = 260, Top = 8, Width = 280, Text = "vJoy X: —", Font = new Font("Consolas", 12F) };
        barSteer = new ProgressBar { Left = 8, Top = 40, Width = 536, Height = 18, Minimum = 0, Maximum = VJoyXMax - VJoyXMin, Style = ProgressBarStyle.Continuous };
        live.Controls.Add(lblWheelX); live.Controls.Add(lblVJoyX); live.Controls.Add(barSteer);
        Controls.Add(live);

        // Filters.
        var filters = new GroupBox { Dock = DockStyle.Top, Height = 96, Text = "Filters (WheelCheck / iRacing style)" };
        trkDeadzone = new TrackBar { Left = 12, Top = 24, Width = 250, Minimum = 0, Maximum = 2000, TickStyle = TickStyle.None };
        trkDeadzone.Value = deadzone;
        trkDeadzone.Scroll += (s, e) => { deadzone = trkDeadzone.Value; lblDeadzone.Text = "Deadzone: " + deadzone; };
        lblDeadzone = new Label { Left = 270, Top = 28, Width = 200, Text = "Deadzone: " + deadzone };

        trkSmoothing = new TrackBar { Left = 12, Top = 64, Width = 250, Minimum = 0, Maximum = 100, TickStyle = TickStyle.None };
        trkSmoothing.Value = smoothingPct;
        trkSmoothing.Scroll += (s, e) => { smoothingPct = trkSmoothing.Value; lblSmoothing.Text = "Smoothing: " + smoothingPct + "%"; };
        lblSmoothing = new Label { Left = 270, Top = 68, Width = 200, Text = "Smoothing: " + smoothingPct + "%" };

        filters.Controls.Add(trkDeadzone); filters.Controls.Add(lblDeadzone);
        filters.Controls.Add(trkSmoothing); filters.Controls.Add(lblSmoothing);
        Controls.Add(filters);

        // FFB (best-effort, off by default).
        var ffb = new GroupBox { Dock = DockStyle.Top, Height = 44, Text = "Force feedback (experimental)" };
        chkFfb = new CheckBox { Left = 12, Top = 18, Width = 400, Text = "Self-centering (spring/damper) — may be unavailable", Enabled = true };
        ffb.Controls.Add(chkFfb);
        Controls.Add(ffb);

        // Start/Stop + log.
        btnStartStop = new Button { Dock = DockStyle.Top, Height = 40, Text = "Stop" };
        btnStartStop.Click += (s, e) => StartStop();
        Controls.Add(btnStartStop);

        txtLog = new TextBox { Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, BackColor = Color.White, Font = new Font("Consolas", 9F) };
        Controls.Add(txtLog);
    }

    static Label MkStatus(string text)
    {
        return new Label { Text = text, AutoSize = true, Font = new Font("Segoe UI", 9F), Padding = new Padding(4) };
    }

    void Log(string msg)
    {
        if (txtLog.InvokeRequired) { txtLog.BeginInvoke((MethodInvoker)delegate { Log(msg); }); return; }
        txtLog.AppendText(msg + "\r\n");
    }

    void StartStop()
    {
        if (running) StopBridge();
        else StartBridge();
    }

    void StartBridge()
    {
        if (running) return;
        running = true;
        btnStartStop.Text = "Stop";
        worker = new Thread(new ThreadStart(Run));
        worker.IsBackground = true;
        worker.Start();
    }

    void StopBridge()
    {
        running = false;
        if (worker != null) { try { worker.Join(3000); } catch { } worker = null; }
        btnStartStop.Text = "Start";
        SetRelay("Relay: stopped");
    }

    void SetWheel(string s) { if (lblWheelStatus.InvokeRequired) lblWheelStatus.BeginInvoke((MethodInvoker)delegate { SetWheel(s); }); else lblWheelStatus.Text = s; }
    void SetVJoy(string s) { if (lblVJoyStatus.InvokeRequired) lblVJoyStatus.BeginInvoke((MethodInvoker)delegate { SetVJoy(s); }); else lblVJoyStatus.Text = s; }
    void SetRelay(string s) { if (lblRelayStatus.InvokeRequired) lblRelayStatus.BeginInvoke((MethodInvoker)delegate { SetRelay(s); }); else lblRelayStatus.Text = s; }

    void Run()
    {
        // ---- vJoy ----
        vjoy = new vJoy();
        if (!vjoy.vJoyEnabled()) { SetVJoy("vJoy: NOT enabled"); Log("ERROR: vJoy not enabled."); running = false; return; }
        VjdStat st = vjoy.GetVJDStatus(VJoyDeviceId);
        if (st == VjdStat.VJD_STAT_MISS) { SetVJoy("vJoy dev 1: missing"); Log("ERROR: vJoy Device 1 missing."); running = false; return; }
        if (!vjoy.AcquireVJD(VJoyDeviceId)) { SetVJoy("vJoy: busy"); Log("ERROR: vJoy Device 1 busy (owned by another program)."); running = false; return; }
        SetVJoy("vJoy: acquired");
        SetRelay("Relay: starting");

        // ---- wheel ----
        di = new DirectInput();
        DeviceInstance wheelInstance = null;
        int attempt = 0;
        // Retry until the wheel shows up. It can appear late at boot (HID autofix +
        // enumeration) or after a late USB plug-in, so never give up while running.
        while (wheelInstance == null && running)
        {
            attempt++;
            foreach (DeviceInstance d in di.GetDevices(DeviceClass.GameControl, DeviceEnumerationFlags.AttachedOnly))
                if (d.ProductGuid == WheelProductGuid) { wheelInstance = d; break; }
            if (wheelInstance == null) { SetWheel("Wheel: waiting (" + attempt + "s)"); Thread.Sleep(1000); }
        }
        if (wheelInstance == null) { Cleanup(); SetRelay("Relay: stopped"); return; } // user stopped while waiting

        joy = new Joystick(di, wheelInstance.InstanceGuid);
        joy.Acquire();
        SetWheel("Wheel: " + wheelInstance.InstanceName);
        SetRelay("Relay: running");
        Log("Wheel found: " + wheelInstance.InstanceName);

        // ---- FFB (best-effort) ----
        bool wantFfb = chkFfb.Checked;
        if (wantFfb)
        {
            try { springEffect = CreateConstantForce(joy); if (springEffect != null) springEffect.Start(); ffbOk = springEffect != null; }
            catch (Exception ex) { Log("FFB setup failed: " + ex.Message); ffbOk = false; }
            Log(ffbOk ? "Self-centering active." : "Self-centering unavailable.");
        }

        // ---- relay loop ----
        double filtered = WheelCenter;
        int lastPrint = 0;
        while (running)
        {
            try
            {
                joy.Poll();
                JoystickState s = joy.GetCurrentState();
                int x = s.X;
                if (x < WheelXMin) x = WheelXMin;
                if (x > WheelXMax) x = WheelXMax;

                // Deadzone filter: snap small deviations to center.
                int xf = x;
                if (Math.Abs(x - WheelCenter) < deadzone) xf = WheelCenter;

                // Smoothing filter: exponential moving average toward xf.
                double alpha = 1.0 - 0.95 * (smoothingPct / 100.0);
                filtered = filtered + alpha * (xf - filtered);
                int xs = (int)Math.Round(filtered);
                if (xs < WheelXMin) xs = WheelXMin;
                if (xs > WheelXMax) xs = WheelXMax;

                int v = VJoyXMin + (int)((long)(xs - WheelXMin) * (VJoyXMax - VJoyXMin) / (WheelXMax - WheelXMin));
                vjoy.SetAxis(v, VJoyDeviceId, HID_USAGES.HID_USAGE_X);

                // UI update (throttled ~10 Hz).
                int now = Environment.TickCount;
                if (now - lastPrint >= 100)
                {
                    lastPrint = now;
                    int wx = x, wv = v;
                    UpdateUi(wx, wv);
                }

                // Self-centering (best-effort; never blocks steering).
                if (ffbOk && springEffect != null)
                {
                    try { UpdateConstantForce(springEffect, 0); } catch { }
                }
            }
            catch (Exception ex) { Log("Read error: " + ex.Message); }
            Thread.Sleep(LoopMs);
        }

        Cleanup();
        SetRelay("Relay: stopped");
    }

    void UpdateUi(int wheelX, int vjoyX)
    {
        if (lblWheelX.InvokeRequired) { lblWheelX.BeginInvoke((MethodInvoker)delegate { UpdateUi(wheelX, vjoyX); }); return; }
        lblWheelX.Text = "wheel X: " + wheelX;
        lblVJoyX.Text = "vJoy X: " + vjoyX;
        barSteer.Value = Math.Max(0, Math.Min(VJoyXMax - VJoyXMin, vjoyX - VJoyXMin));
    }

    void Cleanup()
    {
        try { if (springEffect != null) { springEffect.Stop(); springEffect.Unload(); springEffect.Dispose(); springEffect = null; } } catch { }
        ffbOk = false;
        try { if (joy != null) { joy.Unacquire(); joy.Dispose(); joy = null; } } catch { }
        try { if (di != null) { di.Dispose(); di = null; } } catch { }
        try { if (vjoy != null) { vjoy.RelinquishVJD(VJoyDeviceId); vjoy = null; } } catch { }
    }

    // --- FFB helpers (best-effort) -------------------------------------------
    static Effect CreateConstantForce(Joystick joy)
    {
        EffectParameters ep = new EffectParameters();
        ep.Axes = new int[] { 0 };
        ep.Directions = new int[] { 1 };
        ConstantForce cf = new ConstantForce();
        cf.Magnitude = 0;
        ep.Parameters = cf;
        return new Effect(joy, EffectGuid.ConstantForce, ep);
    }

    static void UpdateConstantForce(Effect e, int force)
    {
        EffectParameters ep = e.GetParameters();
        ConstantForce cf = ep.Parameters as ConstantForce;
        if (cf == null) cf = new ConstantForce();
        cf.Magnitude = Math.Abs(force);
        ep.Parameters = cf;
        e.SetParameters(ep, EffectParameterFlags.TypeSpecificParameters | EffectParameterFlags.Direction);
    }
}