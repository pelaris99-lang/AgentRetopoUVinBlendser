param(
  [string]$BlenderVersion = "5.1"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Resolve-Path (Join-Path $ScriptDir "..")
$Source = Join-Path $Root "addon\grace_agent_retopo"
$AddonDir = Join-Path $env:APPDATA "Blender Foundation\Blender\$BlenderVersion\scripts\addons"
$Target = Join-Path $AddonDir "grace_agent_retopo"

if (-not (Test-Path -LiteralPath $Source)) {
  throw "Cannot find addon source: $Source"
}

New-Item -ItemType Directory -Force -Path $AddonDir | Out-Null

if (Test-Path -LiteralPath $Target) {
  $Backup = $Target + ".backup_" + (Get-Date -Format "yyyyMMdd_HHmmss")
  Move-Item -LiteralPath $Target -Destination $Backup
  Write-Output "Backed up existing addon to: $Backup"
}

New-Item -ItemType Directory -Force -Path $Target | Out-Null
Get-ChildItem -LiteralPath $Source -Recurse -File |
  Where-Object {
    $_.FullName -notmatch "\\__pycache__\\" -and
    $_.Extension -ne ".pyc"
  } |
  ForEach-Object {
    $Relative = $_.FullName.Substring($Source.Length).TrimStart("\")
    $Out = Join-Path $Target $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Out) | Out-Null
    Copy-Item -LiteralPath $_.FullName -Destination $Out -Force
  }

Write-Output "Installed Grace Agent Retopo to: $Target"
