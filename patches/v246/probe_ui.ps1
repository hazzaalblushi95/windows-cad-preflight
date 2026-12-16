param([string]$Prefix = 'run', [switch]$AllowFail)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential, CharSet=CharSet.Ansi)]
public struct DEVMODE { [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmDeviceName; public short dmSpecVersion; public short dmDriverVersion; public short dmSize; public short dmDriverExtra; public int dmFields; public int dmPositionX; public int dmPositionY; public int dmDisplayOrientation; public int dmDisplayFixedOutput; public short dmColor; public short dmDuplex; public short dmYResolution; public short dmTTOption; public short dmCollate; [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmFormName; public short dmLogPixels; public int dmBitsPerPel; public int dmPelsWidth; public int dmPelsHeight; public int dmDisplayFlags; public int dmDisplayFrequency; public int dmICMMethod; public int dmICMIntent; public int dmMediaType; public int dmDitherType; public int dmReserved1; public int dmReserved2; public int dmPanningWidth; public int dmPanningHeight; }
public class D {
  [DllImport("user32.dll", CharSet=CharSet.Ansi)] public static extern int EnumDisplaySettings(string dev, int mode, ref DEVMODE dm);
  [DllImport("user32.dll", CharSet=CharSet.Ansi)] public static extern int ChangeDisplaySettings(ref DEVMODE dm, int flags);
  public static string Modes() { var l = new System.Collections.Generic.HashSet<string>(); var dm = new DEVMODE(); dm.dmSize=(short)Marshal.SizeOf(typeof(DEVMODE)); int i=0; while (EnumDisplaySettings(null,i,ref dm)!=0) { l.Add(dm.dmPelsWidth+"x"+dm.dmPelsHeight); i++; } return string.Join(",", l); }
  public static int Set(int w, int h) { var dm = new DEVMODE(); dm.dmSize=(short)Marshal.SizeOf(typeof(DEVMODE)); EnumDisplaySettings(null,-1,ref dm); dm.dmPelsWidth=w; dm.dmPelsHeight=h; dm.dmFields=0x80000|0x100000; return ChangeDisplaySettings(ref dm, 0); }
}
"@
$app = 'C:\DeltaTest'
$found = Get-ChildItem $app -Recurse -Filter FreeCAD.exe | Where-Object { $_.Directory.Name -eq 'bin' } | Select-Object -First 1
if (-not $found) { throw 'FreeCAD.exe not found under C:\DeltaTest' }
$exe = $found.FullName
New-Item -ItemType Directory -Force C:/seed | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'probe_ui.py') C:/seed/probe_ui.FCMacro -Force
"app: $exe" | Tee-Object -FilePath C:/seed/probe-$Prefix.txt
"display modes: $([D]::Modes())" | Tee-Object -FilePath C:/seed/probe-$Prefix.txt -Append
$cases = @(@(1366, 768), @(1280, 720), @(1920, 1080), @(2560, 1440), @(1024, 768))
$summary = @()
foreach ($case in $cases) {
  $w = $case[0]; $h = $case[1]; $tag = "$Prefix-$($w)x$($h)"
  Remove-Item "$env:APPDATA\FreeCAD" -Recurse -Force -ErrorAction SilentlyContinue
  $rc = [D]::Set($w, $h)
  Start-Sleep 2
  $env:PROBE_TAG = $tag
  $env:PROBE_OUT = 'C:\seed'
  $env:GALLIUM_DRIVER = 'llvmpipe'
  $env:MESA_GL_VERSION_OVERRIDE = '4.5'
  Remove-Item "C:/seed/ui-$tag.json" -ErrorAction SilentlyContinue
  $proc = Start-Process $exe -ArgumentList 'C:\seed\probe_ui.FCMacro' -WorkingDirectory $app -PassThru
  $waited = 0
  while ($waited -lt 150 -and -not (Test-Path "C:/seed/ui-$tag.json")) { Start-Sleep 2; $waited += 2 }
  Start-Sleep 3
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
  $bmp.Save("C:/seed/screen-$tag.png", [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
  Get-Process FreeCAD -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep 2
  $verdict = 'no-json'
  if (Test-Path "C:/seed/ui-$tag.json") {
    $doc = Get-Content "C:/seed/ui-$tag.json" -Raw -Encoding utf8 | ConvertFrom-Json
    if ($doc.verdict.ok) { $verdict = 'ok' } else { $verdict = 'bad:' + ($doc.verdict.bad_stages -join ',') }
  }
  $line = "case $tag requested ${w}x${h} set_rc=$rc desktop=$($b.Width)x$($b.Height) waited=${waited}s verdict=$verdict"
  $line | Tee-Object -FilePath C:/seed/probe-$Prefix.txt -Append
  $summary += $line
}
$bad = @($summary | Where-Object { $_ -notmatch 'verdict=ok' })
"SUMMARY $Prefix cases=$($summary.Count) not_ok=$($bad.Count)" | Tee-Object -FilePath C:/seed/probe-$Prefix.txt -Append
if ($bad.Count -gt 0 -and -not $AllowFail) { throw "screen fit probe failed: $($bad -join ' | ')" }
