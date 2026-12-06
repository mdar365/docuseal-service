param(
    [switch]$Deploy
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

$buildDir = Join-Path $scriptDir ".lambda_build"
$srcDir = Join-Path (Split-Path -Parent $scriptDir) "src"
$reqsFile = Join-Path $srcDir "requirements.txt"
$handlersDir = Join-Path $srcDir "handlers"

if (Test-Path $buildDir) {
    Remove-Item -Recurse -Force $buildDir
}
New-Item -ItemType Directory -Force -Path $buildDir | Out-Null

python -m pip install `
    --platform manylinux2014_x86_64 `
    --target $buildDir `
    --implementation cp `
    --python-version 3.11 `
    --only-binary=:all: `
    -r $reqsFile

Copy-Item -Recurse -Force $handlersDir (Join-Path $buildDir "handlers")

$srcInit = Join-Path $srcDir "__init__.py"
if (Test-Path $srcInit) {
    Copy-Item -Force $srcInit (Join-Path $buildDir "__init__.py")
}

Write-Host "Staged Lambda bundle at: $buildDir"

if ($Deploy) {
    cdk deploy --profile mazen-sso --force
}