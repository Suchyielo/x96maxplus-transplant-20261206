# The box is already sitting at the U-Boot prompt: paint the firmware framebuffer and read it back.
# No break phase and no reboot -- just two commands, so the screen tells us whether the OSD scanout is
# still alive before we ever boot the payload.
param(
    [string]$PortName = 'COM5',
    [string]$LogPath  = 'D:\caogao\wp9\uboot-paint2.log'
)

$ErrorActionPreference = 'Continue'
$port = New-Object System.IO.Ports.SerialPort $PortName, 115200, 'None', 8, 'One'
$port.DtrEnable = $false
$port.RtsEnable = $false
$port.ReadTimeout = 150
$port.Open()

$sb = New-Object System.Text.StringBuilder
function Pump([int]$ms) {
    $end = (Get-Date).AddMilliseconds($ms)
    while ((Get-Date) -lt $end) {
        try { $c = $port.ReadExisting(); if ($c) { [void]$sb.Append($c) } } catch { }
        Start-Sleep -Milliseconds 25
    }
}

Pump 400
$port.Write("`r")
Pump 500
$port.Write("mw.l 0xdf800000 0xffffffff 64`r")
Pump 1200
$port.Write("md.l 0xdf800000 4`r")
Pump 1200
$port.Close()

$text = $sb.ToString()
Set-Content -Path $LogPath -Value $text -Encoding UTF8
Write-Host ("captured {0} chars -> {1}" -f $text.Length, $LogPath)
