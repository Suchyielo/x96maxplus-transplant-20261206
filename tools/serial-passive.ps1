# serial-passive.ps1 - PASSIVE serial capture for the USB-power direct-boot experiment.
# GUARANTEE: this script never writes a single byte to the serial port.
# No CR, no space, no Ctrl+C, no commands. Receive-only.
param(
    [string]$PortName = "COM5",
    [int]$BaudRate = 115200,
    [string]$LogPath = "D:\caogao\serial-20261129-usb-power-boot.log",
    [string]$MetaPath = "D:\caogao\serial-20261129-usb-power-boot-meta.log",
    [string]$StopFile = "D:\caogao\usb-power-boot.stop",
    [int]$DurationSeconds = 240
)

$ErrorActionPreference = "Stop"

function Write-Meta([string]$text) {
    $line = "[{0}] {1}`r`n" -f (Get-Date -Format "HH:mm:ss.fff"), $text
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($line)
    $script:meta.Write($bytes, 0, $bytes.Length)
    $script:meta.Flush()
    Write-Host $line.TrimEnd()
}

if (Test-Path -LiteralPath $StopFile) { Remove-Item -LiteralPath $StopFile -Force }

$port = New-Object System.IO.Ports.SerialPort($PortName, $BaudRate, [System.IO.Ports.Parity]::None, 8, [System.IO.Ports.StopBits]::One)
$port.Handshake = [System.IO.Ports.Handshake]::None
$port.DtrEnable = $false
$port.RtsEnable = $false
$port.ReadTimeout = 100

$fs = [System.IO.File]::Open($LogPath, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write, [System.IO.FileShare]::Read)
$meta = [System.IO.File]::Open($MetaPath, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write, [System.IO.FileShare]::Read)

$rx = New-Object System.Text.StringBuilder
$dec = [System.Text.Encoding]::GetEncoding(28591)
$lastRx = Get-Date
$totalBytes = 0
$startTime = Get-Date

$seenHitEnter = $false
$seenBootChain = $false
$seenKernelStart = $false
$seenWarning = $false
$seenInit = $false
$quiet30Done = $false
$quiet60Done = $false
$maxKernelT = 0.0

try {
    $port.Open()
    Write-Meta ("OPEN {0} {1} 8N1 no-flow DTR/RTS off; PASSIVE (zero bytes sent); raw={2}; duration={3}s" -f $PortName, $BaudRate, $LogPath, $DurationSeconds)
    Write-Meta "READY: waiting for power-on. Do NOT send anything."
    $deadline = $startTime.AddSeconds($DurationSeconds)

    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $StopFile) {
            Write-Meta "STOP FILE SEEN - graceful stop"
            break
        }

        $count = $port.BytesToRead
        if ($count -gt 0) {
            $buf = New-Object byte[] $count
            $read = $port.Read($buf, 0, $count)
            if ($read -gt 0) {
                $fs.Write($buf, 0, $read)
                $fs.Flush()
                [void]$rx.Append($dec.GetString($buf, 0, $read))
                $lastRx = Get-Date
                $totalBytes += $read
                [Console]::Write($dec.GetString($buf, 0, $read))
                if ($rx.Length -gt 600000) { [void]$rx.Remove(0, $rx.Length - 300000) }
            }
        }

        $now = Get-Date
        $text = $rx.ToString()

        if (-not $seenHitEnter -and $text -match "Hit Enter or space or Ctrl\+C") {
            $seenHitEnter = $true
            Write-Meta "AUTOBOOT WINDOW seen (no key sent)"
        }
        if (-not $seenBootChain -and $text -match "Booting Android Image|reading cfgload|Starting kernel") {
            $seenBootChain = $true
            Write-Meta "BOOT CHAIN: autoboot proceeded without interruption"
        }
        if (-not $seenKernelStart -and $text -match "Starting kernel") {
            $seenKernelStart = $true
            Write-Meta "KERNEL START"
        }

        foreach ($m in [regex]::Matches($text, "\[\s*(\d+\.\d+)@")) {
            $v = [double]$m.Groups[1].Value
            if ($v -gt $maxKernelT) { $maxKernelT = $v }
        }

        if (-not $seenWarning -and $text -match "aml_emmc_clktree_init") {
            $seenWarning = $true
            $mt = [regex]::Match($text, "\[\s*(\d+\.\d+)@\d+\]\S*\s+WARNING[^\r\n]*aml_emmc_clktree_init[^\r\n]*")
            $line = if ($mt.Success) { $mt.Value } else { "aml_emmc_clktree_init (context not matched)" }
            Write-Meta ("WARNING MATCHED: {0}" -f $line.Trim())
        }

        if (-not $seenInit -and $text -match "Freeing unused kernel memory|Run /init as init process|init: starting service|sys\.boot_completed") {
            $seenInit = $true
            Write-Meta "USERSPACE MARKER seen (init/userspace reached)"
        }

        $quiet = ($now - $lastRx).TotalSeconds
        if ($seenKernelStart -and -not $quiet30Done -and $quiet -ge 30) {
            $quiet30Done = $true
            Write-Meta ("QUIET 30s after last byte (total {0} bytes, max kernel t={1:N3}s)" -f $totalBytes, $maxKernelT)
        }
        if ($seenKernelStart -and -not $quiet60Done -and $quiet -ge 60) {
            $quiet60Done = $true
            Write-Meta ("QUIET 60s after last byte (total {0} bytes, max kernel t={1:N3}s)" -f $totalBytes, $maxKernelT)
        }

        Start-Sleep -Milliseconds 10
    }

    Write-Meta ("CLOSE: {0} bytes captured, hitEnter={1}, bootChain={2}, kernelStart={3}, warning={4}, userspace={5}, maxKernelT={6:N3}s" -f $totalBytes, $seenHitEnter, $seenBootChain, $seenKernelStart, $seenWarning, $seenInit, $maxKernelT)
}
finally {
    if ($port.IsOpen) { $port.Close() }
    $port.Dispose()
    $fs.Close(); $fs.Dispose()
    $meta.Close(); $meta.Dispose()
}
