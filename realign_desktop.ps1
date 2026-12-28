param(
    [string]$ConfigPath = '',
    [ValidateSet('auto', 'portrait', 'landscape', 'primary')]
    [string]$MonitorMode = 'auto',
    [ValidateSet('top', 'left')]
    [string]$Edge = 'top'
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class StudioIconRealigner {
    [StructLayout(LayoutKind.Sequential)]
    public struct LVITEM {
        public uint mask; public int iItem; public int iSubItem; public uint state; public uint stateMask;
        public IntPtr pszText; public int cchTextMax; public int iImage; public IntPtr lParam;
        public int iIndent; public int iGroupId; public uint cColumns; public IntPtr puColumns;
        public IntPtr piColFmt; public int iGroup;
    }

    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string title);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr parent, IntPtr childAfter, string cls, string title);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool InvalidateRect(IntPtr hWnd, IntPtr lpRect, bool bErase);
    [DllImport("kernel32.dll")] public static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")] public static extern IntPtr VirtualAllocEx(IntPtr hProc, IntPtr addr, uint size, uint allocType, uint protect);
    [DllImport("kernel32.dll")] public static extern bool VirtualFreeEx(IntPtr hProc, IntPtr addr, uint size, uint freeType);
    [DllImport("kernel32.dll")] public static extern bool WriteProcessMemory(IntPtr hProc, IntPtr baseAddr, byte[] buf, uint size, out IntPtr written);
    [DllImport("kernel32.dll")] public static extern bool ReadProcessMemory(IntPtr hProc, IntPtr baseAddr, byte[] buf, uint size, out IntPtr read);
    [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);

    public static IntPtr GetDesktopListView() {
        IntPtr progman = FindWindow("Progman", null);
        IntPtr defView = FindWindowEx(progman, IntPtr.Zero, "SHELLDLL_DefView", null);
        if (defView == IntPtr.Zero) {
            IntPtr worker = IntPtr.Zero;
            while ((worker = FindWindowEx(IntPtr.Zero, worker, "WorkerW", null)) != IntPtr.Zero) {
                defView = FindWindowEx(worker, IntPtr.Zero, "SHELLDLL_DefView", null);
                if (defView != IntPtr.Zero) break;
            }
        }
        return defView == IntPtr.Zero ? IntPtr.Zero : FindWindowEx(defView, IntPtr.Zero, "SysListView32", null);
    }

    public static List<string> GetAllIconNames(IntPtr hwnd) {
        var res = new List<string>();
        int count = (int)SendMessage(hwnd, 0x1004, IntPtr.Zero, IntPtr.Zero);
        uint pid; GetWindowThreadProcessId(hwnd, out pid);
        IntPtr hp = OpenProcess(0x0010 | 0x0020 | 0x0008, false, pid);
        int lviSize = Marshal.SizeOf(typeof(LVITEM));
        IntPtr remoteLvi = VirtualAllocEx(hp, IntPtr.Zero, (uint)lviSize, 0x3000, 0x04);
        IntPtr remoteBuf = VirtualAllocEx(hp, IntPtr.Zero, 520, 0x3000, 0x04);
        byte[] textBytes = new byte[520];
        for (int i = 0; i < count; i++) {
            LVITEM lvi = new LVITEM();
            lvi.mask = 0x0001; lvi.iItem = i; lvi.iSubItem = 0; lvi.pszText = remoteBuf; lvi.cchTextMax = 256;
            byte[] lviBytes = new byte[lviSize];
            IntPtr tmp = Marshal.AllocHGlobal(lviSize);
            Marshal.StructureToPtr(lvi, tmp, false);
            Marshal.Copy(tmp, lviBytes, 0, lviSize);
            Marshal.FreeHGlobal(tmp);
            IntPtr rw;
            WriteProcessMemory(hp, remoteLvi, lviBytes, (uint)lviSize, out rw);
            int chars = (int)SendMessage(hwnd, 0x1073, (IntPtr)i, remoteLvi);
            Array.Clear(textBytes, 0, textBytes.Length);
            ReadProcessMemory(hp, remoteBuf, textBytes, 520, out rw);
            res.Add(Encoding.Unicode.GetString(textBytes, 0, Math.Max(0, chars * 2)).TrimEnd('\0'));
        }
        VirtualFreeEx(hp, remoteLvi, 0, 0x8000);
        VirtualFreeEx(hp, remoteBuf, 0, 0x8000);
        CloseHandle(hp);
        return res;
    }

    public static void SetPositions(IntPtr hwnd, int[] indices, int[] xs, int[] ys) {
        uint pid; GetWindowThreadProcessId(hwnd, out pid);
        IntPtr hp = OpenProcess(0x0010 | 0x0020 | 0x0008, false, pid);
        IntPtr remotePt = VirtualAllocEx(hp, IntPtr.Zero, 16, 0x3000, 0x04);
        SendMessage(hwnd, 0x000B, IntPtr.Zero, IntPtr.Zero);
        for (int k = 0; k < indices.Length; k++) {
            byte[] ptBytes = new byte[8];
            Buffer.BlockCopy(BitConverter.GetBytes(xs[k]), 0, ptBytes, 0, 4);
            Buffer.BlockCopy(BitConverter.GetBytes(ys[k]), 0, ptBytes, 4, 4);
            IntPtr rw;
            WriteProcessMemory(hp, remotePt, ptBytes, 8, out rw);
            SendMessage(hwnd, 0x1031, (IntPtr)indices[k], remotePt);
        }
        SendMessage(hwnd, 0x000B, (IntPtr)1, IntPtr.Zero);
        InvalidateRect(hwnd, IntPtr.Zero, true);
        VirtualFreeEx(hp, remotePt, 0, 0x8000);
        CloseHandle(hp);
    }
}
"@

[StudioIconRealigner]::SetProcessDpiAwarenessContext([IntPtr](-4)) | Out-Null
$lv = [StudioIconRealigner]::GetDesktopListView()
if ($lv -eq [IntPtr]::Zero) { exit 1 }

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ConfigPath) {
    $c1 = Join-Path $scriptDir 'config.json'
    $c2 = Join-Path $scriptDir 'config.example.json'
    $ConfigPath = if (Test-Path $c1) { $c1 } else { $c2 }
}
$cfg = Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json

$screens = [System.Windows.Forms.Screen]::AllScreens
$target = $null
if ($MonitorMode -eq 'portrait' -or $MonitorMode -eq 'auto') {
    $target = $screens | Where-Object { $_.Bounds.Height -gt $_.Bounds.Width } | Select-Object -First 1
}
if (-not $target -and $MonitorMode -eq 'landscape') {
    $target = $screens | Where-Object { $_.Bounds.Width -ge $_.Bounds.Height } | Select-Object -First 1
}
if (-not $target) {
    $target = [System.Windows.Forms.Screen]::PrimaryScreen
}

$X0 = $target.Bounds.X + 13; $DX = 74
$Y0 = $target.Bounds.Y + 2;  $DY = 98

$names = [StudioIconRealigner]::GetAllIconNames($lv)
$nameQueues = @{}
for ($i = 0; $i -lt $names.Count; $i++) {
    $n = $names[$i]
    if (-not $nameQueues.ContainsKey($n)) { $nameQueues[$n] = New-Object System.Collections.Queue }
    $nameQueues[$n].Enqueue($i)
}

$idxList = New-Object System.Collections.Generic.List[int]
$xList   = New-Object System.Collections.Generic.List[int]
$yList   = New-Object System.Collections.Generic.List[int]
$placed  = @{}

if ($Edge -eq 'left' -or ($target.Bounds.Width -ge $target.Bounds.Height -and $MonitorMode -eq 'landscape')) {
    # Landscape left-column quick dock (2 columns x N rows on left edge)
    $row = 0; $col = 0
    for ($i = 0; $i -lt $names.Count; $i++) {
        $idxList.Add($i)
        $xList.Add($X0 + $col * $DX)
        $yList.Add($Y0 + 36 + $row * $DY)
        $col++
        if ($col -ge 3) { $col = 0; $row++ }
    }
} else {
    # Portrait / Top-Edge bay layout driven by config.json desktop_icon_bays
    foreach ($bay in $cfg.desktop_icon_bays) {
        $col = [int]$bay.start_col
        foreach ($item in $bay.items) {
            if ($nameQueues.ContainsKey($item) -and $nameQueues[$item].Count -gt 0) {
                $idx = [int]$nameQueues[$item].Dequeue()
                $idxList.Add($idx); $xList.Add($X0 + $col * $DX); $yList.Add($Y0 + ([int]$bay.row) * $DY)
                $placed[$idx] = $true; $col++
            }
        }
        if ($bay.split) {
            $col = [int]$bay.split.start_col
            foreach ($item in $bay.split.items) {
                if ($nameQueues.ContainsKey($item) -and $nameQueues[$item].Count -gt 0) {
                    $idx = [int]$nameQueues[$item].Dequeue()
                    $idxList.Add($idx); $xList.Add($X0 + $col * $DX); $yList.Add($Y0 + ([int]$bay.row) * $DY)
                    $placed[$idx] = $true; $col++
                }
            }
        }
    }
    # Place any unmapped icons cleanly in open right slots
    $maxCols = [Math]::Max(4, [int](($target.Bounds.Width - 40) / $DX))
    $ovRow = [Math]::Max(0, $cfg.desktop_icon_bays.Count - 1)
    $ovCol = $maxCols - 4
    for ($i = 0; $i -lt $names.Count; $i++) {
        if (-not $placed.ContainsKey($i)) {
            $idxList.Add($i); $xList.Add($X0 + $ovCol * $DX); $yList.Add($Y0 + $ovRow * $DY)
            $ovCol++
            if ($ovCol -ge $maxCols) { $ovCol = 2; $ovRow++ }
        }
    }
}

[StudioIconRealigner]::SetPositions($lv, $idxList.ToArray(), $xList.ToArray(), $yList.ToArray())
Write-Output ("Aligned {0} desktop icons on ({1}x{2}) [{3}]." -f $idxList.Count, $target.Bounds.Width, $target.Bounds.Height, $Edge)
