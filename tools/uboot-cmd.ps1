# Send a command batch to the box's U-Boot prompt over COM5 and capture the answers.
# The box is already sitting at "g12a_u212_v1#" (autoboot was stopped), so no break phase is needed.
param(
    [string]$PortName = 'COM5',
    [string]$LogPath  = 'D:\caogao\wp9\uboot-cmds.log',
    [string]$CommandList = 'md.l 0xff900000 4|md.l 0xff63c01bc 1|md.l 0xff63c0100 4|md.l 0xdf800000 4',
    [int]$SettleMs = 900
)
$Commands = $CommandList -split '\|'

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
        try { $chunk = $port.ReadExisting(); if ($chunk) { [void]$sb.Append($chunk) } } catch { }
        Start-Sleep -Milliseconds 25
    }
}

Pump 300
foreach ($cmd in $Commands) {
    $port.Write("$cmd`r")
    Pump $SettleMs
}
Pump 600
$port.Close()

$text = $sb.ToString()
Set-Content -Path $LogPath -Value $text -Encoding UTF8
Write-Host ("sent {0} commands, captured {1} chars -> {2}" -f $Commands.Count, $text.Length, $LogPath)
