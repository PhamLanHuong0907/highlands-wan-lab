# Captures FULL-SIZE (1430x874) REAL Windows Terminal screenshots (KB01 -> KB14)
# Uses SW_SHOWNOACTIVATE (4) + MoveWindow so it NEVER captures minimized 159x27!

$repoRoot = Split-Path -Parent $PSScriptRoot
$innerPath = Join-Path $PSScriptRoot "_run_14_in_real_wt.ps1"

$innerCode = @'
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public class RealWT {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  public delegate bool P(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(P p, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int X, int Y, int W, int H, bool repaint);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);

  public static IntPtr FindByTitle(string sub) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h,l)=>{
      if (!IsWindowVisible(h)) return true;
      var s=new StringBuilder(512); GetWindowText(h,s,512);
      var c=new StringBuilder(256); GetClassName(h,c,256);
      if (c.ToString()=="CASCADIA_HOSTING_WINDOW_CLASS" && s.ToString().Contains(sub)) { found = h; return false; }
      return true;
    }, IntPtr.Zero);
    return found;
  }
}
"@

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$repoRoot = Split-Path -Parent $PSScriptRoot
$out1 = Join-Path $repoRoot "screenshots\real_console"
$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
New-Item -ItemType Directory -Force -Path $out1 | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logFile) | Out-Null
"START KB01..KB14 (FULL-SIZE)" | Set-Content -Path $logFile -Encoding UTF8

$wslRepo = (& wsl.exe -d Ubuntu -- wslpath -a $repoRoot).Trim()
$passed = 0
foreach ($i in 1..14) {
    $code = "KB$i"
    $pad  = ("KB{0:D2}" -f $i)
    $tag  = "GNS3-LIVE-$pad"
    $Host.UI.RawUI.WindowTitle = "$tag | Highlands-Coffee-850-to-1007-LIVE"
    Clear-Host

    & wsl.exe -d Ubuntu -u root -- python3 -u "$wslRepo/scripts/run_real_console_kb.py" $code
    $rc = $LASTEXITCODE
    if ($rc -eq 0) { $passed++ }

    Start-Sleep -Milliseconds 500
    try {
        $hwnd = [RealWT]::FindByTitle($tag)
        if ($hwnd -ne [IntPtr]::Zero) {
            if ([RealWT]::IsIconic($hwnd)) {
                [RealWT]::ShowWindow($hwnd, 4) | Out-Null
                Start-Sleep -Milliseconds 350
            }
            $r = New-Object RealWT+RECT
            [RealWT]::GetWindowRect($hwnd, [ref]$r) | Out-Null
            $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
            if ($w -lt 900 -or $h -lt 500) {
                [RealWT]::ShowWindow($hwnd, 4) | Out-Null
                [RealWT]::MoveWindow($hwnd, 20, 10, 1430, 874, $true) | Out-Null
                Start-Sleep -Milliseconds 450
                [RealWT]::GetWindowRect($hwnd, [ref]$r) | Out-Null
                $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
            }
            $bmp = New-Object System.Drawing.Bitmap($w, $h)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            $hdc = $g.GetHdc()
            $ok = [RealWT]::PrintWindow($hwnd, $hdc, 2)
            $g.ReleaseHdc($hdc); $g.Dispose()
            $f1 = Join-Path $out1 "${pad}_real_console.png"
            $bmp.Save($f1, [System.Drawing.Imaging.ImageFormat]::Png)
            $bmp.Dispose()
            Add-Content -Path $logFile -Value "${pad}: rc=$rc CAPTURED=${w}x${h} ok=$ok"
        } else {
            Add-Content -Path $logFile -Value "${pad}: rc=$rc CAPTURED=FAIL_NO_HWND"
        }
    } catch {
        Add-Content -Path $logFile -Value "${pad}: rc=$rc ERR=$($_.Exception.Message)"
    }
}
Add-Content -Path $logFile -Value "DONE: $passed/14 PASS"
'@

Set-Content -Path $innerPath -Value $innerCode -Encoding UTF8

Start-Process wt.exe -ArgumentList '-w','new','--size','144,44','--pos','20,10','powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',$innerPath
Write-Output "Launched full-size real Windows Terminal capture for KB01 -> KB14..."

$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
$t0 = Get-Date
while (((Get-Date) - $t0).TotalSeconds -lt 420) {
    Start-Sleep -Seconds 3
    if (Test-Path $logFile) {
        $txt = Get-Content $logFile -Raw -ErrorAction SilentlyContinue
        if ($txt -match "DONE:") {
            Write-Output $txt
            exit 0
        }
    }
}
Write-Output "TIMEOUT waiting for capture!"
Get-Content $logFile -ErrorAction SilentlyContinue
exit 1
