param([Parameter(Mandatory = $true)][string]$LogPath)
$ErrorActionPreference = 'Stop'
$raw = Get-Content -LiteralPath $LogPath -Raw
$lines = @($raw -split "`n" | ForEach-Object { $_.TrimEnd("`r") })
$header = [Array]::IndexOf($lines, 'milliseconds,state,red,green,blue,clear')
if ($header -lt 0) { throw 'No complete CSV header found; sensor startup not verified.' }
$completeEnd = $lines.Count - 1
if (-not $raw.EndsWith("`n")) { $completeEnd-- }
$body = @()
if ($completeEnd -ge ($header + 1)) { $body = @($lines[($header + 1)..$completeEnd] | Where-Object { $_ -ne '' }) }
$pattern = '^\d+,(DARK|RED|GREEN|BLUE|WHITE),\d+,\d+,\d+,\d+$'
$valid = @($body | Where-Object { $_ -match $pattern })
$invalid = @($body | Where-Object { $_ -notmatch $pattern })
$rows = @($valid | ConvertFrom-Csv -Header milliseconds,state,red,green,blue,clear)
function Get-Median($Values) {
    $sorted = @($Values | ForEach-Object { [double]$_ } | Sort-Object)
    if ($sorted.Count -eq 0) { return $null }
    $mid = [int][Math]::Floor($sorted.Count / 2)
    if ($sorted.Count % 2) { return $sorted[$mid] }
    return ($sorted[$mid - 1] + $sorted[$mid]) / 2
}
$summary = @(foreach ($state in @('DARK','RED','GREEN','BLUE','WHITE')) {
    $group = @($rows | Where-Object state -eq $state)
    [pscustomobject]@{
        state = $state
        count = $group.Count
        red = Get-Median @($group | ForEach-Object { $_.red })
        green = Get-Median @($group | ForEach-Object { $_.green })
        blue = Get-Median @($group | ForEach-Object { $_.blue })
        clear = Get-Median @($group | ForEach-Object { $_.clear })
    }
})
$analysis = [ordered]@{
    log_path = $LogPath
    startup_success = [bool]($lines -match '^# PixMob optical bench test; fixed gain (1|4|16|64)x$')
    gain_banner = @($lines | Where-Object { $_ -match '^# PixMob optical bench test; fixed gain ' })
    integration = @($lines | Where-Object { $_ -match '^# actual_integration_ms=' })
    sensor_error = [bool]($lines -match 'ERROR:')
    csv_header_line = $header + 1
    valid_rows_after_header = $rows.Count
    invalid_complete_rows_after_header = $invalid
    incomplete_final_line = -not $raw.EndsWith("`n")
    state_medians = $summary
}
$outputPath = [System.IO.Path]::ChangeExtension($LogPath, '.analysis.json')
$analysis | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $outputPath -Encoding utf8
$analysis | ConvertTo-Json -Depth 6
