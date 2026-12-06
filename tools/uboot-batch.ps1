# Wait for COM5, break U-Boot autoboot, then run a command batch -- logging every chunk as it arrives.
# The box is power-cycled by unplugging its USB cable, so the serial device can disappear; this waits for
# it, stops hammering as soon as the U-Boot prompt shows, and flushes output continuously so a hang on the
# last command still leaves the earlier answers on disk.
param(
    [string]$PortName = 'COM5',
    [string]$LogPath  = 'D:\caogao\wp9\uboot-batch.log',
    [int]$WaitSeconds = 90,
    [int]$BreakSeconds = 25,
    [string]$CommandList = 'help|md.l 0xff63c0000 2|md.l 0xff63c01bc 1|md.l 0xffd01004 4|mw.l 0xffd01004 0x2020|md.l 0xffd01004 1|md.l 0xff900000 4',
    [int]$SettleMs = 1300
)

$ErrorActionPreference = 'Continue'
Set-Content -Path $LogPath -Value '' -Encoding UTF8

function Append([string]$s) {
    if ($s) { [IO.File]::AppendAllText($LogPath, $s) }
}

# --- wait for the port to exist and open (USB replug can remove it) ---
$port = $null
$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
    try {
        $p = New-Object System.IO.Ports.SerialPort $PortName, 115200, 'None', 8, 'One'
        $p.DtrEnable = $false
        $p.RtsEnable = $false
        $p.ReadTimeout = 150
        $p.Open()
        $port = $p
        break
    } catch {
        Start-Sleep -Milliseconds 400
    }
}
if (-not $port) { Write-Host "COM5 never became available"; exit 1 }
Write-Host ("[{0:HH:mm:ss}] COM5 open" -f (Get-Date))

function Pump([int]$ms) {
    $end = (Get-Date).AddMilliseconds($ms)
    while ((Get-Date) -lt $end) {
        try {
            $chunk = $port.ReadExisting()
            if ($chunk) { Append $chunk }
        } catch { }
        Start-Sleep -Milliseconds 25
    }
}

# --- break autoboot until the prompt is visible ---
$end = (Get-Date).AddSeconds($BreakSeconds)
while ((Get-Date) -lt $end) {
    $port.Write([string][char]3)
    Start-Sleep -Milliseconds 110
    $port.Write("`r")
    Pump 70
    $so_far = [IO.File]::ReadAllText($LogPath)
    if ($so_far -match 'g12a_u212_v1#') { break }
}
Append "`r`n### batch start`r`n"

# --- run the batch ---
foreach ($cmd in ($CommandList -split '\|')) {
    Append ("`r`n### > " + $cmd + "`r`n")
    $port.Write("$cmd`r")
    Pump $SettleMs
}
Pump 800
try { $port.Close() } catch { }
Write-Host ("done -> {0} ({1} bytes)" -f $LogPath, (Get-Item $LogPath).Length)
