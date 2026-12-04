param(
    [Parameter(Mandatory = $true)][string]$PortName,
    [int]$DurationSeconds = 25,
    [string]$LogDirectory = (Join-Path $PSScriptRoot '..\logs')
)

$ErrorActionPreference = 'Stop'
if ($DurationSeconds -lt 1 -or $DurationSeconds -gt 60) {
    throw 'DurationSeconds must be between 1 and 60.'
}
[void][System.IO.Directory]::CreateDirectory($LogDirectory)
$stamp = [DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$logPath = Join-Path $LogDirectory "light-rig-serial-$stamp.log"
$metadataPath = Join-Path $LogDirectory "light-rig-serial-$stamp.json"
$serial = [System.IO.Ports.SerialPort]::new(
    $PortName, 115200, [System.IO.Ports.Parity]::None, 8,
    [System.IO.Ports.StopBits]::One
)
$serial.Handshake = [System.IO.Ports.Handshake]::None
$serial.DtrEnable = $true
$serial.RtsEnable = $false
$serial.ReadTimeout = 100
$serial.NewLine = "`n"
$serial.Encoding = [System.Text.Encoding]::ASCII
$serial.ReadBufferSize = 65536
$buffer = [char[]]::new(4096)
$writer = $null
$timer = [System.Diagnostics.Stopwatch]::new()
$started = [DateTimeOffset]::UtcNow
$captureError = $null
try {
    $writer = [System.IO.StreamWriter]::new($logPath, $false, [System.Text.UTF8Encoding]::new($false))
    $writer.AutoFlush = $true
    $serial.Open()
    $timer.Start()
    while ($timer.Elapsed.TotalSeconds -lt $DurationSeconds) {
        try {
            $count = $serial.Read($buffer, 0, $buffer.Length)
            if ($count -gt 0) { $writer.Write($buffer, 0, $count) }
        } catch [System.TimeoutException] {
            # Bound idle reads while retaining partial lines byte for byte.
        }
    }
} catch {
    $captureError = $_.Exception.Message
    throw
} finally {
    $timer.Stop()
    if ($serial.IsOpen) { $serial.Close() }
    $serial.Dispose()
    if ($null -ne $writer) { $writer.Dispose() }
    [ordered]@{
        port = $PortName
        baud = 115200
        data_bits = 8
        parity = 'None'
        stop_bits = 1
        flow_control = 'None'
        dtr = $true
        started_utc = $started.ToString('o')
        requested_seconds = $DurationSeconds
        elapsed_seconds = [Math]::Round($timer.Elapsed.TotalSeconds, 3)
        log_path = [System.IO.Path]::GetFileName($logPath)
        error = $captureError
    } | ConvertTo-Json | Set-Content -LiteralPath $metadataPath -Encoding utf8
}
Write-Output "Serial log: $logPath"
Write-Output "Capture metadata: $metadataPath"
