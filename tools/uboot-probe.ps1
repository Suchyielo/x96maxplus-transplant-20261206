# Drive the box's U-Boot prompt over COM5: no card swap, no kernel change.
# Phase 1 hammers Ctrl+C / Enter to break autoboot; phase 2 types the reset-controller reads.
param(
    [string]$PortName = 'COM5',
    [string]$LogPath  = 'D:\caogao\wp9\uboot-probe.log',
    [int]$BreakSeconds = 12,
    [int]$ProbeSeconds = 20
)

$ErrorActionPreference = 'Stop'
$port = New-Object System.IO.Ports.SerialPort $PortName, 115200, 'None', 8, 'One'
$port.DtrEnable = $false
$port.RtsEnable = $false
$port.ReadTimeout = 200
$port.Open()

$sb = New-Object System.Text.StringBuilder
function Pump([int]$ms) {
    $deadline = (Get-Date).AddMilliseconds($ms)
    while ((Get-Date) -lt $deadline) {
        try {
            $chunk = $port.ReadExisting()
            if ($chunk) { [void]$sb.Append($chunk) }
        } catch { }
        Start-Sleep -Milliseconds 30
    }
}

$start = Get-Date
Write-Host ("[{0:HH:mm:ss}] phase 1: breaking autoboot for {1}s" -f $start, $BreakSeconds)
$deadline = (Get-Date).AddSeconds($BreakSeconds)
while ((Get-Date) -lt $deadline) {
    $port.Write([string][char]3)      # Ctrl+C
    Start-Sleep -Milliseconds 120
    $port.Write("`r")
    Pump 80
}

Write-Host ("[{0:HH:mm:ss}] phase 2: sending probes for {1}s" -f (Get-Date), $ProbeSeconds)
$cmds = @('md.l 0xffd01004 5', 'md.l 0xffd01008 2', 'md.l 0xffd0100c 2',
          'md.l 0xff63c01bc 1', 'md.l 0xff63c0100 1')
$deadline = (Get-Date).AddSeconds($ProbeSeconds)
$i = 0
while ((Get-Date) -lt $deadline) {
    $port.Write($cmds[$i % $cmds.Count] + "`r")
    $i++
    Pump 1500
}

Pump 2000
$text = $sb.ToString()
Set-Content -Path $LogPath -Value $text -Encoding UTF8
$port.Close()
Write-Host ("captured {0} chars -> {1}" -f $text.Length, $LogPath)
