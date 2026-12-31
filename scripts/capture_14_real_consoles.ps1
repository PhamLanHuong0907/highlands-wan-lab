# Captures FULL-SIZE (1480x900) REAL Windows Terminal screenshots for ALL scenarios on Containerlab Docker:
# Order: INIT_850 (850 stores) -> KB11 (CH-HN300) -> KB14 (+157 = 1,007 stores) -> KB01..KB10, KB12, KB13 (ALL on 1,007 stores!)
# Uses SW_SHOWNOACTIVATE (4) + MoveWindow so it NEVER captures minimized windows!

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
$outDir = Join-Path $repoRoot "screenshots\real_console"
$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logFile) | Out-Null
"START CONTAINERLAB 850->1007 FULL SUITE (15 REAL TERMINAL SCREENSHOTS)" | Set-Content -Path $logFile -Encoding UTF8

$drive = $repoRoot.Substring(0, 1).ToLower()
$rest  = ($repoRoot.Substring(2) -replace '\\', '/')
$wslRepo = "/mnt/$drive$rest"

# Keep WSL2 alive during the whole suite so Docker containers never reset mid-run!
$keepAlive = Start-Process wsl.exe -WindowStyle Hidden -PassThru -ArgumentList '-d','Ubuntu','-u','root','--','sleep','1800'

# Ensure Containerlab 40 containers are freshly deployed & configured (FRR + strongSwan + VLANs)
$chk = & wsl.exe -d Ubuntu -u root -- docker exec clab-highlands-wan-EDGE1 vtysh -c "show ip ospf neighbor" 2>&1
if ($LASTEXITCODE -ne 0 -or ($chk -notmatch "Full/")) {
    $Host.UI.RawUI.WindowTitle = "DEPLOY-40-CONTAINERS | Highlands-WAN-1007-Docker-LIVE"
    Write-Host "Deploying & configuring 40 Containerlab Docker containers..." -ForegroundColor Yellow
    & wsl.exe -d Ubuntu -u root -- bash "$wslRepo/scripts/02_build_and_deploy.sh"
}

$plan = @(
    @{ Code="INIT_850"; File="00_INIT_850_real_console.png"; Tag="CLAB-INIT-850" },
    @{ Code="KB11";     File="KB11_real_console.png";        Tag="CLAB-KB11" },
    @{ Code="KB14";     File="KB14_real_console.png";        Tag="CLAB-KB14" },
    @{ Code="KB01";     File="KB01_real_console.png";        Tag="CLAB-KB01" },
    @{ Code="KB02";     File="KB02_real_console.png";        Tag="CLAB-KB02" },
    @{ Code="KB03";     File="KB03_real_console.png";        Tag="CLAB-KB03" },
    @{ Code="KB04";     File="KB04_real_console.png";        Tag="CLAB-KB04" },
    @{ Code="KB05";     File="KB05_real_console.png";        Tag="CLAB-KB05" },
    @{ Code="KB06";     File="KB06_real_console.png";        Tag="CLAB-KB06" },
    @{ Code="KB07";     File="KB07_real_console.png";        Tag="CLAB-KB07" },
    @{ Code="KB08";     File="KB08_real_console.png";        Tag="CLAB-KB08" },
    @{ Code="KB09";     File="KB09_real_console.png";        Tag="CLAB-KB09" },
    @{ Code="KB10";     File="KB10_real_console.png";        Tag="CLAB-KB10" },
    @{ Code="KB12";     File="KB12_real_console.png";        Tag="CLAB-KB12" },
    @{ Code="KB13";     File="KB13_real_console.png";        Tag="CLAB-KB13" }
)

$passed = 0
foreach ($item in $plan) {
    $code = $item.Code
    $file = $item.File
    $tag  = $item.Tag
    $Host.UI.RawUI.WindowTitle = "$tag | Highlands-WAN-1007-Docker-LIVE"
    Clear-Host

    & wsl.exe -d Ubuntu -u root -- python3 -u "$wslRepo/scripts/run_clab_1007_console.py" $code
    $rc = $LASTEXITCODE
    if ($rc -eq 0) { $passed++ }

    Start-Sleep -Milliseconds 600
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
                [RealWT]::MoveWindow($hwnd, 15, 10, 1480, 900, $true) | Out-Null
                Start-Sleep -Milliseconds 450
                [RealWT]::GetWindowRect($hwnd, [ref]$r) | Out-Null
                $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
            }
            $bmp = New-Object System.Drawing.Bitmap($w, $h)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            $hdc = $g.GetHdc()
            $ok = [RealWT]::PrintWindow($hwnd, $hdc, 2)
            $g.ReleaseHdc($hdc); $g.Dispose()
            $outPath = Join-Path $outDir $file
            $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
            $bmp.Dispose()
            Add-Content -Path $logFile -Value "${code}: rc=$rc FILE=$file CAPTURED=${w}x${h} ok=$ok"
        } else {
            Add-Content -Path $logFile -Value "${code}: rc=$rc FILE=$file CAPTURED=FAIL_NO_HWND"
        }
    } catch {
        Add-Content -Path $logFile -Value "${code}: rc=$rc FILE=$file ERR=$($_.Exception.Message)"
    }
}
Add-Content -Path $logFile -Value "DONE: $passed/$($plan.Count) PASS"
'@

Set-Content -Path $innerPath -Value $innerCode -Encoding UTF8

Start-Process wt.exe -ArgumentList '-w','new','--size','148,46','--pos','15,10','powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',$innerPath
Write-Output "Launched full-size real Windows Terminal capture (INIT_850 -> KB11 -> KB14 [1007 CH] -> KB01..KB13)..."

$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
$t0 = Get-Date
while (((Get-Date) - $t0).TotalSeconds -lt 900) {
    Start-Sleep -Seconds 4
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
