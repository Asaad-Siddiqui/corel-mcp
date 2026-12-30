# Build with the Windows .NET Framework compiler. No package restore or installer.
[CmdletBinding()]
param([switch]$Test,[string]$Output='dist')
$ErrorActionPreference = 'Stop'
$fx = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$compiler = Join-Path $fx 'csc.exe'
if (!(Test-Path -LiteralPath $compiler)) { throw 'Requires 64-bit Windows and .NET Framework 4.8.' }
$target = Join-Path $PSScriptRoot $Output
[void][IO.Directory]::CreateDirectory($target)
$refs = @('System.dll','System.Core.dll','System.Drawing.dll','System.Xaml.dll','System.Web.Extensions.dll','Microsoft.CSharp.dll','WPF\WindowsBase.dll','WPF\PresentationCore.dll','WPF\PresentationFramework.dll') | ForEach-Object { '/reference:'+(Join-Path $fx $_) }
$src = (Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'desktop') -Filter '*.cs').FullName
$out = Join-Path $target 'CorelMcp.exe'
$options = @('/nologo','/optimize+','/platform:anycpu','/target:winexe','/codepage:65001',"/out:$out")
if (Test-Path -LiteralPath "$PSScriptRoot\desktop\Desk.xaml") { $options += "/resource:$PSScriptRoot\desktop\Desk.xaml,Desk.xaml" }
if (Test-Path -LiteralPath "$PSScriptRoot\desktop\CorelMcp.ico") { $options += "/win32icon:$PSScriptRoot\desktop\CorelMcp.ico" }
$skill=Join-Path $PSScriptRoot 'coreldraw-design'
$options+="/resource:$skill\SKILL.md,guide.overview"
foreach($topic in Get-ChildItem -LiteralPath "$skill\references" -Filter '*.md'){
    $options+="/resource:$($topic.FullName),guide.$($topic.BaseName)"
}
& $compiler @options @refs @src
if ($LASTEXITCODE -ne 0) { throw 'Compile failed.' }
$files = & (Join-Path $PSScriptRoot 'scripts\portable-files.ps1')
foreach ($entry in $files.GetEnumerator()) {
    $dest = Join-Path $target $entry.Key
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $entry.Value) -Destination $dest -Force
}
Write-Output "Built $out"
if ($Test) {
    & (Join-Path $PSScriptRoot 'tests\desktop.ps1') -Exe $out
}
