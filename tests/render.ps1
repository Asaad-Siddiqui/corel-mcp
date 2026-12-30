# Render the actual WPF control tree without opening a window or running COM.
param([string]$Exe,[string]$Png)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework
$asm=[Reflection.Assembly]::LoadFile([IO.Path]::GetFullPath($Exe))
$hostType=$asm.GetType('CorelMcp.Host')
$deskType=$asm.GetType('CorelMcp.Desk')
$service=[Activator]::CreateInstance($hostType)
$window=[Activator]::CreateInstance($deskType,@($service))
$root=$window.Content
$root.FindName('Version').Items.Add('Auto  ·  CorelDRAW v24') | Out-Null
$deskType.GetField('loading','Instance,NonPublic').SetValue($window,$true)
$root.FindName('Version').SelectedIndex=0
$root.FindName('Connection').Text='Installed'
$size=[Windows.Size]::new(674,640)
$root.Measure($size)
$root.Arrange([Windows.Rect]::new($size))
$root.UpdateLayout()
$render=[Windows.Media.Imaging.RenderTargetBitmap]::new(674,640,96,96,[Windows.Media.PixelFormats]::Pbgra32)
$render.Render($root)
$pngWriter=[Windows.Media.Imaging.PngBitmapEncoder]::new()
$pngWriter.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($render))
$stream=[IO.File]::Create([IO.Path]::GetFullPath($Png))
try { $pngWriter.Save($stream) } finally { $stream.Dispose() }
