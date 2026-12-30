# Explicit allowlist. Never package raw dist contents or user designs.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Destination,[string]$BuildDir='dist')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$target=Join-Path $root $BuildDir
$zip=[IO.Path]::GetFullPath($Destination)
if ([IO.Path]::GetExtension($zip) -ne '.zip') {throw 'Specify a fresh .zip destination.'}
$files = & (Join-Path $PSScriptRoot 'portable-files.ps1')
$entries = @('CorelMcp.exe') + @($files.Keys)
foreach($entry in $entries){
    $file=Join-Path $target $entry
    if (!(Test-Path -LiteralPath $file -PathType Leaf)){throw "Missing $entry"}
    if ($entry -eq 'CorelMcp.exe'){continue}
    $source=$files[$entry]
    if ((Get-FileHash -LiteralPath $file).Hash -ne (Get-FileHash -LiteralPath (Join-Path $root $source)).Hash){throw "Stale $entry. Rebuild first."}
}
$archive=[IO.Compression.ZipFile]::Open($zip,[IO.Compression.ZipArchiveMode]::Create)
try {
    foreach($entry in $entries){
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive,(Join-Path $target $entry),$entry)
    }
} finally { $archive.Dispose() }
Get-FileHash -LiteralPath $zip -Algorithm SHA256
