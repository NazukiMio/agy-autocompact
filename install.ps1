$ErrorActionPreference = "Stop"

function Resolve-Python {
  foreach ($candidate in @(
    @{ Exe = "py"; Prefix = @("-3") },
    @{ Exe = "python"; Prefix = @() },
    @{ Exe = "python3"; Prefix = @() }
  )) {
    $cmd = Get-Command $candidate.Exe -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    $checkArgs = @($candidate.Prefix) + @("-c", "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)")
    & $cmd.Source @checkArgs 2>$null
    if ($LASTEXITCODE -eq 0) {
      return @{ Exe = $cmd.Source; Prefix = $candidate.Prefix }
    }
  }
  throw "Python 3.10 or later is required but was not found in PATH."
}

$py = Resolve-Python
$script = Join-Path $PSScriptRoot "scripts/install.py"
$runArgs = @($py.Prefix) + @($script) + $args
& $py.Exe @runArgs
exit $LASTEXITCODE
