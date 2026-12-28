param(
    [Parameter(Mandatory=$true)]
    [string]$WallpaperPath,
    [ValidateSet('portrait', 'landscape', 'primary', 'index')]
    [string]$MonitorMode = 'portrait',
    [int]$MonitorIndex = 0
)

Add-Type @"
using System;
using System.Runtime.InteropServices;

public static class PerMonitorWallpaper {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [ComImport, Guid("B92B56A9-8B55-4E14-9A89-0199BBB6F93B"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDesktopWallpaper {
        void SetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID, [MarshalAs(UnmanagedType.LPWStr)] string wallpaper);
        [return: MarshalAs(UnmanagedType.LPWStr)] string GetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID);
        [return: MarshalAs(UnmanagedType.LPWStr)] string GetMonitorDevicePathAt(uint monitorIndex);
        uint GetMonitorDevicePathCount();
        RECT GetMonitorRECT([MarshalAs(UnmanagedType.LPWStr)] string monitorID);
        void SetBackgroundColor(uint color);
        uint GetBackgroundColor();
        void SetPosition(int position);
        int GetPosition();
    }
    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);

    public static void Apply(string wpPath, string mode, int idx) {
        SetProcessDpiAwarenessContext((IntPtr)(-4));
        var wp = (IDesktopWallpaper)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("C2CF3110-460E-4fc1-B9D0-8A1C0C9CC4BD")));
        uint cnt = wp.GetMonitorDevicePathCount();
        string targetId = null;

        for (uint i = 0; i < cnt; i++) {
            try {
                string id = wp.GetMonitorDevicePathAt(i);
                RECT r = wp.GetMonitorRECT(id);
                int w = r.Right - r.Left;
                int h = r.Bottom - r.Top;
                bool match = false;
                if (mode == "portrait" && h > w) match = true;
                else if (mode == "landscape" && w >= h) match = true;
                else if (mode == "primary" && r.Left == 0 && r.Top == 0) match = true;
                else if (mode == "index" && (int)i == idx) match = true;

                if (match) {
                    targetId = id;
                    Console.WriteLine("Target monitor [{0}]: ({1},{2} {3}x{4})", i, r.Left, r.Top, w, h);
                    break;
                }
            } catch {}
        }
        if (targetId == null && cnt > 0) {
            targetId = wp.GetMonitorDevicePathAt(0);
        }
        if (targetId == null) throw new Exception("No target monitor found");
        wp.SetPosition(4); // Fill 1:1
        wp.SetWallpaper(targetId, wpPath);
        Console.WriteLine("Applied wallpaper cleanly to target monitor!");
    }
}
"@

$fullPath = (Resolve-Path $WallpaperPath).Path
[PerMonitorWallpaper]::Apply($fullPath, $MonitorMode, $MonitorIndex)
