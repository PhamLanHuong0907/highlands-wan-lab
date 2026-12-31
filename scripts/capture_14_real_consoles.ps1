# Captures FULL-SIZE REAL Windows Terminal screenshots for ALL 15 scenarios on Containerlab Docker:
# Order: INIT_850 (850 stores) -> KB11 (CH-HN300) -> KB14 (+157 = 1,007 stores) -> KB01..KB10, KB12, KB13 (ALL on 1,007 stores!)
# Automatically detects if a scenario scrolled past the viewport height and captures BOTH top AND scrolled-bottom screenshots!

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

function Capture-WTWindow([IntPtr]$hwnd, [string]$outPath) {
    if ([RealWT]::IsIconic($hwnd)) {
        [RealWT]::ShowWindow($hwnd, 4) | Out-Null
        Start-Sleep -Milliseconds 350
    }
    $r = New-Object RealWT+RECT
    [RealWT]::GetWindowRect($hwnd, [ref]$r) | Out-Null
    $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
    if ($w -lt 900 -or $h -lt 500) {
        [RealWT]::ShowWindow($hwnd, 4) | Out-Null
        [RealWT]::MoveWindow($hwnd, 10, 10, 1520, 920, $true) | Out-Null
        Start-Sleep -Milliseconds 450
        [RealWT]::GetWindowRect($hwnd, [ref]$r) | Out-Null
        $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
    }
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $g.GetHdc()
    $ok = [RealWT]::PrintWindow($hwnd, $hdc, 2)
    $g.ReleaseHdc($hdc); $g.Dispose()
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    return "${w}x${h} ok=$ok"
}

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$repoRoot = Split-Path -Parent $PSScriptRoot
$outDir = Join-Path $repoRoot "screenshots\real_console"
$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logFile) | Out-Null
# Clean stale part2 screenshots before fresh full run
Get-ChildItem -Path $outDir -Filter "*_part2_real_console.png" -ErrorAction SilentlyContinue | Remove-Item -Force
"START CONTAINERLAB 850->1007 FULL SUITE (15 SCENARIOS + AUTO SCROLL CAPTURE)" | Set-Content -Path $logFile -Encoding UTF8

$drive = $repoRoot.Substring(0, 1).ToLower()
$rest  = ($repoRoot.Substring(2) -replace '\\', '/')
$wslRepo = "/mnt/$drive$rest"

# Keep WSL2 alive during the entire suite so Docker containers NEVER reset mid-run!
$keepAlive = Start-Process wsl.exe -WindowStyle Hidden -PassThru -ArgumentList '-d','Ubuntu','-u','root','--','sleep','3600'

# ALWAYS deploy & configure 40 Containerlab Docker containers fresh at start
$Host.UI.RawUI.WindowTitle = "DEPLOY-40-CONTAINERS | Highlands-WAN-1007-Docker-LIVE"
Write-Host "Deploying & configuring 40 Containerlab Docker containers (fresh clean state)..." -ForegroundColor Yellow
& wsl.exe -d Ubuntu -u root -- bash "$wslRepo/scripts/02_build_and_deploy.sh"

$plan = @(
    @{ Code="INIT_850"; Base="00_INIT_850"; Tag="CLAB-INIT-850" },
    @{ Code="KB11";     Base="KB11";        Tag="CLAB-KB11" },
    @{ Code="KB14";     Base="KB14";        Tag="CLAB-KB14" },
    @{ Code="KB01";     Base="KB01";        Tag="CLAB-KB01" },
    @{ Code="KB02";     Base="KB02";        Tag="CLAB-KB02" },
    @{ Code="KB03";     Base="KB03";        Tag="CLAB-KB03" },
    @{ Code="KB04";     Base="KB04";        Tag="CLAB-KB04" },
    @{ Code="KB05";     Base="KB05";        Tag="CLAB-KB05" },
    @{ Code="KB06";     Base="KB06";        Tag="CLAB-KB06" },
    @{ Code="KB07";     Base="KB07";        Tag="CLAB-KB07" },
    @{ Code="KB08";     Base="KB08";        Tag="CLAB-KB08" },
    @{ Code="KB09";     Base="KB09";        Tag="CLAB-KB09" },
    @{ Code="KB10";     Base="KB10";        Tag="CLAB-KB10" },
    @{ Code="KB12";     Base="KB12";        Tag="CLAB-KB12" },
    @{ Code="KB13";     Base="KB13";        Tag="CLAB-KB13" }
)

$passed = 0
foreach ($item in $plan) {
    $code = $item.Code
    $base = $item.Base
    $tag  = $item.Tag
    $Host.UI.RawUI.WindowTitle = "$tag | Highlands-WAN-1007-Docker-LIVE"
    Clear-Host

    # Capture output lines so we know exact line count and whether it scrolled past viewport
    $winH = $Host.UI.RawUI.WindowSize.Height
    $outLines = & wsl.exe -d Ubuntu -u root -- python3 -u "$wslRepo/scripts/run_clab_1007_console.py" $code 2>&1
    $rc = $LASTEXITCODE
    if ($rc -eq 0) { $passed++ }

    # Display cleanly in terminal: if output fits in 1 screen -> print all & capture 1 shot;
    # if output exceeds 1 screen -> print Part 1 (top) & capture, then print Part 2 (scrolled bottom) & capture!
    $totalLines = @($outLines).Count
    $maxPerPage = 34

    if ($totalLines -le $maxPerPage) {
        Clear-Host
        $outLines | ForEach-Object { Write-Host $_ }
        Start-Sleep -Milliseconds 550
        $hwnd = [RealWT]::FindByTitle($tag)
        if ($hwnd -ne [IntPtr]::Zero) {
            $f1 = Join-Path $outDir "${base}_real_console.png"
            $info = Capture-WTWindow $hwnd $f1
            Add-Content -Path $logFile -Value "${code}: rc=$rc LINES=$totalLines FILE=${base}_real_console.png CAPTURED=$info"
        } else {
            Add-Content -Path $logFile -Value "${code}: rc=$rc LINES=$totalLines CAPTURED=FAIL_NO_HWND"
        }
    } else {
        # Part 1: Top lines
        Clear-Host
        $outLines[0..($maxPerPage - 1)] | ForEach-Object { Write-Host $_ }
        Start-Sleep -Milliseconds 550
        $hwnd = [RealWT]::FindByTitle($tag)
        $info1 = if ($hwnd -ne [IntPtr]::Zero) { Capture-WTWindow $hwnd (Join-Path $outDir "${base}_real_console.png") } else { "FAIL_NO_HWND" }

        # Part 2: Scrolled-down bottom lines (with slight overlap for continuity)
        $start2 = [Math]::Max(0, $totalLines - $maxPerPage)
        Clear-Host
        Write-Host "--- [Tiếp theo - Lướt xuống phần cuối của $code (dòng $($start2+1)..$totalLines/$totalLines)] ---" -ForegroundColor DarkGray
        $outLines[$start2..($totalLines - 1)] | ForEach-Object { Write-Host $_ }
        Start-Sleep -Milliseconds 550
        $hwnd = [RealWT]::FindByTitle($tag)
        $info2 = if ($hwnd -ne [IntPtr]::Zero) { Capture-WTWindow $hwnd (Join-Path $outDir "${base}_part2_real_console.png") } else { "FAIL_NO_HWND" }

        Add-Content -Path $logFile -Value "${code}: rc=$rc LINES=$totalLines SCROLLED=YES P1=${base}_real_console.png ($info1) | P2=${base}_part2_real_console.png ($info2)"
    }
}
Add-Content -Path $logFile -Value "DONE: $passed/$($plan.Count) PASS"
'@

Set-Content -Path $innerPath -Value $innerCode -Encoding UTF8

Start-Process wt.exe -ArgumentList '-w','new','--size','155,48','--pos','10,10','powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',$innerPath
Write-Output "Launched full-size real Windows Terminal capture (Fresh Deploy -> INIT_850 -> KB11 -> KB14 [1007 CH] -> KB01..KB13, with auto scroll capture)..."

$logFile = Join-Path $repoRoot "logs\real_console_capture.log"
$t0 = Get-Date
while (((Get-Date) - $t0).TotalSeconds -lt 1100) {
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
