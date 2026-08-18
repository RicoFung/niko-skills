# Export .drawio via draw.io desktop CLI (wraps export_drawio.py)
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Input,

    [Parameter(Position = 1)]
    [string]$Output,

    [ValidateSet("png", "pdf", "svg", "jpg", "xml")]
    [string]$Format = "png",

    [int]$Border = 20,

    [int]$Width = 1100,

    [int]$Height,

    [switch]$Transparent
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyScript = Join-Path $scriptDir "export_drawio.py"

if (-not (Test-Path $pyScript)) {
    Write-Error "export_drawio.py not found: $pyScript"
    exit 1
}

$pyArgs = @(
    $pyScript,
    $Input,
    "-f", $Format,
    "-b", $Border,
    "--width", $Width
)

if ($Output) { $pyArgs += @("-o", $Output) }
if ($Height) { $pyArgs += @("--height", $Height) }
if ($Transparent) { $pyArgs += "-t" }

& python @pyArgs
exit $LASTEXITCODE
