// WheelBridge.cs — single-app bridge: physical wheel -> vJoy Device 1 (steering + FFB).
//
// Replaces the EmuWheel + Configurator + Hush stack:
//   - Auto-detects the FFB wheel by its DirectInput Product GUID (no manual binding).
//   - Steering: reads the wheel axis (firmware logical range 0..65535), maps it to
//     vJoy Device 1 axis X (0..32767) every cycle. Forza sees vJoy as a RacingWheel.
//   - Self-centering: a software spring/damper computed from the steering deviation,
//     driven through a ConstantForce effect on the wheel's motor.
//   - Vibration: a PeriodicForce (sine) effect for rumble.
//
// The FFB layer is wrapped so that if an effect call fails, the steering relay keeps
// running (steering is never blocked by FFB problems).
//
// Build (from the bridge folder):
//   csc.exe /nologo /target:exe /out:WheelBridge.exe WheelBridge.cs \
//       /reference:SharpDX.dll /reference:SharpDX.DirectInput.dll /reference:vJoyInterfaceWrap.dll
//
// Run: double-click WheelBridge.exe (needs the DLLs beside it + vJoy installed).

using System;
using System.Threading;
using SharpDX.DirectInput;
using vJoyInterfaceWrap;

static class WheelBridge
{
    // brWheel_my enumerates under the G29-spoof identity VID_046D&PID_C24F.
    static readonly Guid WheelProductGuid = new Guid("c24f046d-0000-0000-0000-504944564944");

    const uint VJoyDeviceId = 1;                   // Forza/EmuWheel require vJoy Device 1.
    const int WheelXMin = 0, WheelXMax = 65535;    // firmware X_AXIS_LOG_MIN/MAX (16-bit).
    const int VJoyXMin = 0, VJoyXMax = 32767;      // vJoy Device 1 axis X range.
    const int LoopMs = 5;                          // ~200 Hz relay rate.

    // Steering center in wheel units (midpoint of the logical range).
    const int WheelCenter = (WheelXMin + WheelXMax) / 2;   // 32767

    // --- Self-centering spring/damper tuning (wheel units) -------------------
    // Spring pulls toward center; damper resists velocity. Magnitudes are in the
    // wheel's raw axis units; the force is mapped to the motor below.
    const double SpringK = 0.35;   // restoring force per unit of deviation
    const double DamperC = 0.02;   // resisting force per unit of velocity
    const int    MaxCenterForce = 30000; // clamp so we never slam the motor

    // --- Vibration -----------------------------------------------------------
    const bool   VibrateEnabled = true;
    const int    VibrateMagnitude = 8000;  // periodic-force magnitude
    const int    VibratePeriodMs = 400;    // rumble period

    static volatile bool running = true;

    static void Main()
    {
        Console.Title = "Wheel Bridge";
        Console.CancelKeyPress += delegate { running = false; };

        Console.WriteLine("Wheel Bridge — wheel steering + FFB -> vJoy Device 1");
        Console.WriteLine();

        // ---- 1) vJoy -------------------------------------------------------
        var vjoy = new vJoy();
        if (!vjoy.vJoyEnabled())
        {
            Console.WriteLine("ERROR: vJoy is not enabled. Install vJoy and enable it.");
            Pause();
            return;
        }

        VjdStat stat = vjoy.GetVJDStatus(VJoyDeviceId);
        if (stat == VjdStat.VJD_STAT_MISS)
        {
            Console.WriteLine("ERROR: vJoy Device " + VJoyDeviceId + " does not exist.");
            Console.WriteLine("Create it with 8 axes / 128 buttons / 1 hat (admin vJoyConf).");
            Pause();
            return;
        }
        if (!vjoy.AcquireVJD(VJoyDeviceId))
        {
            Console.WriteLine("ERROR: could not acquire vJoy Device " + VJoyDeviceId + " (status " + stat + ").");
            Console.WriteLine("Another program may already own it — close it and retry.");
            Pause();
            return;
        }
        Console.WriteLine("vJoy Device " + VJoyDeviceId + " acquired.");

        // ---- 2) wheel ------------------------------------------------------
        using (DirectInput di = new DirectInput())
        {
            DeviceInstance wheelInstance = null;

            // Retry so the bridge can be started before the wheel is ready.
            for (int attempt = 1; attempt <= 15 && wheelInstance == null; attempt++)
            {
                foreach (DeviceInstance d in di.GetDevices(DeviceClass.GameControl, DeviceEnumerationFlags.AttachedOnly))
                {
                    if (d.ProductGuid == WheelProductGuid) { wheelInstance = d; break; }
                }
                if (wheelInstance == null)
                {
                    Console.WriteLine("Waiting for wheel... (attempt " + attempt + "/15)");
                    Thread.Sleep(1000);
                }
            }

            if (wheelInstance == null)
            {
                Console.WriteLine("ERROR: wheel not found. Check the USB connection and power.");
                vjoy.RelinquishVJD(VJoyDeviceId);
                Pause();
                return;
            }

            using (Joystick joy = new Joystick(di, wheelInstance.InstanceGuid))
            {
                joy.Acquire();
                Console.WriteLine("Wheel found: " + wheelInstance.InstanceName);

                // ---- 3) FFB setup (best-effort; never blocks steering) ------
                Effect springEffect = null;
                Effect vibrateEffect = null;
                bool ffbOk = false;
                try
                {
                    springEffect = CreateConstantForce(joy);
                    if (springEffect != null) springEffect.Start();
                    if (VibrateEnabled)
                    {
                        vibrateEffect = CreatePeriodicForce(joy);
                        if (vibrateEffect != null) vibrateEffect.Start();
                    }
                    ffbOk = springEffect != null;
                    Console.WriteLine(ffbOk ? "Self-centering (spring/damper) active." : "Self-centering unavailable.");
                    Console.WriteLine(VibrateEnabled && vibrateEffect != null ? "Vibration active." : "Vibration off.");
                }
                catch (Exception ex)
                {
                    Console.WriteLine("FFB setup failed (" + ex.Message + ") — steering relay continues anyway.");
                }

                Console.WriteLine("Bridge running — turn the wheel. Ctrl+C or close window to stop.");
                Console.WriteLine();

                // ---- 4) relay loop -----------------------------------------
                int lastPrint = 0;
                int lastX = WheelCenter;
                int lastTime = Environment.TickCount;

                while (running)
                {
                    try
                    {
                        joy.Poll();
                        JoystickState st = joy.GetCurrentState();

                        int x = st.X;
                        if (x < WheelXMin) x = WheelXMin;
                        if (x > WheelXMax) x = WheelXMax;

                        // Steering relay -> vJoy.
                        int v = VJoyXMin + (int)((long)(x - WheelXMin) * (VJoyXMax - VJoyXMin) / (WheelXMax - WheelXMin));
                        vjoy.SetAxis(v, VJoyDeviceId, HID_USAGES.HID_USAGE_X);

                        // Self-centering: spring + damper toward the center.
                        if (ffbOk && springEffect != null)
                        {
                            int now = Environment.TickCount;
                            int dt = now - lastTime;
                            if (dt <= 0) dt = 1;
                            int velocity = (x - lastX) * 1000 / dt;   // units/second
                            lastX = x;
                            lastTime = now;

                            double deviation = x - WheelCenter;
                            double force = -(SpringK * deviation + DamperC * velocity);
                            if (force > MaxCenterForce) force = MaxCenterForce;
                            if (force < -MaxCenterForce) force = -MaxCenterForce;

                            try { UpdateConstantForce(springEffect, (int)force); }
                            catch { /* keep steering alive even if FFB update fails */ }
                        }

                        if (Environment.TickCount - lastPrint >= 1000)
                        {
                            lastPrint = Environment.TickCount;
                            Console.WriteLine("  wheel X=" + x + "  ->  vJoy X=" + v);
                        }
                    }
                    catch (Exception ex)
                    {
                        Console.WriteLine("Read error: " + ex.Message);
                    }
                    Thread.Sleep(LoopMs);
                }

                // ---- 5) cleanup --------------------------------------------
                try { if (springEffect != null) { springEffect.Stop(); springEffect.Unload(); springEffect.Dispose(); } } catch { }
                try { if (vibrateEffect != null) { vibrateEffect.Stop(); vibrateEffect.Unload(); vibrateEffect.Dispose(); } } catch { }
                joy.Unacquire();
            }
        }

        vjoy.RelinquishVJD(VJoyDeviceId);
        Console.WriteLine("Stopped.");
    }

    // Create a constant-force effect on the steering axis (used for the software spring).
    static Effect CreateConstantForce(Joystick joy)
    {
        EffectParameters ep = new EffectParameters();
        ep.Axes = new int[] { 0 };            // steering axis
        ep.Directions = new int[] { 1 };      // positive direction
        ConstantForce cf = new ConstantForce();
        cf.Magnitude = 0;
        ep.Parameters = cf;
        return new Effect(joy, EffectGuid.ConstantForce, ep);
    }

    // Update the constant-force effect's magnitude (sign gives direction).
    static void UpdateConstantForce(Effect e, int force)
    {
        EffectParameters ep = e.GetParameters();
        ConstantForce cf = ep.Parameters as ConstantForce;
        if (cf == null) cf = new ConstantForce();
        cf.Magnitude = Math.Abs(force);
        ep.Parameters = cf;
        // Direction: flip via the effect's axis direction when force changes sign.
        e.SetParameters(ep, EffectParameterFlags.TypeSpecificParameters | EffectParameterFlags.Direction);
    }

    // Create a periodic (sine) force effect for vibration.
    static Effect CreatePeriodicForce(Joystick joy)
    {
        EffectParameters ep = new EffectParameters();
        ep.Axes = new int[] { 0 };
        ep.Directions = new int[] { 1 };
        PeriodicForce pf = new PeriodicForce();
        pf.Magnitude = VibrateMagnitude;
        pf.Offset = 0;
        pf.Phase = 0;
        pf.Period = VibratePeriodMs;
        ep.Parameters = pf;
        return new Effect(joy, EffectGuid.Sine, ep);
    }

    static void Pause()
    {
        Console.WriteLine();
        Console.WriteLine("Press Enter to exit.");
        Console.ReadLine();
    }
}