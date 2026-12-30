# Local protocol contract tests. Never open, edit or activate a document.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Exe,[switch]$ThroughDesktop)
$ErrorActionPreference='Stop'
$start=[Diagnostics.ProcessStartInfo]::new()
$start.FileName=[IO.Path]::GetFullPath($Exe)
$start.Arguments=if($ThroughDesktop){'--stdio'}else{'--direct'}
$start.UseShellExecute=$false
$start.CreateNoWindow=$true
$start.RedirectStandardInput=$true
$start.RedirectStandardOutput=$true
$start.StandardOutputEncoding=[Text.UTF8Encoding]::new($false)
$process=[Diagnostics.Process]::Start($start)
$script:checks=0
$script:request=0
function Assert-CorelTest($ok,$note){
    if(!$ok){throw "Failed $note"}
    $script:checks++
}
function Request-CorelTest($method,$arguments){
    $script:request++
    $data=@{jsonrpc='2.0';id=$script:request;method=$method;params=$arguments} | ConvertTo-Json -Compress -Depth 16
    $process.StandardInput.WriteLine($data)
    $line=$process.StandardOutput.ReadLineAsync()
    if(!$line.Wait(15000)){throw "Timed out on $method"}
    $reply=$line.Result | ConvertFrom-Json
    if($reply.id -ne $script:request){throw 'Unexpected request ID'}
    return $reply
}
function Invoke-CorelTest($name,$parameters=@{}){
    $r=Request-CorelTest 'tools/call' @{name=$name;arguments=$parameters}
    if($r.error){throw $r.error.message}
    return $r.result
}
$temp=[IO.Path]::Combine([IO.Path]::GetTempPath(),[Guid]::NewGuid().ToString('N')+'.corel.json')
try {
    $hello=Request-CorelTest 'initialize' @{protocolVersion='2025-11-25';clientInfo=@{name='tests';version='1'};capabilities=@{}}
    Assert-CorelTest ($hello.result.serverInfo.name -eq 'corel-mcp') 'handshake'
    $metadata=[Diagnostics.FileVersionInfo]::GetVersionInfo($start.FileName)
    Assert-CorelTest ($hello.result.serverInfo.version -ceq $metadata.ProductVersion) 'MCP and executable versions match'
    Assert-CorelTest ($metadata.LegalCopyright -match 'Asaad-Siddiqui') 'Windows copyright credit'
    $process.StandardInput.WriteLine('{"jsonrpc":"2.0","method":"notifications/initialized"}')
    $all=(Request-CorelTest 'tools/list' @{}).result.tools
    Assert-CorelTest ($all.Count -eq 30) 'tool count'
    Assert-CorelTest (($all.name | Sort-Object -Unique).Count -eq $all.Count) 'unique tool names'
    Assert-CorelTest (($all | Where-Object name -eq 'apply_operations').inputSchema.required -contains 'expected_revision') 'revision required'
    $catalog=(Invoke-CorelTest 'get_operation_schema').content[0].text | ConvertFrom-Json
    Assert-CorelTest (@($catalog.operations.PSObject.Properties).Count -eq 55) 'operation count'
    Assert-CorelTest ((Invoke-CorelTest 'get_operation_schema' @{prefix='node.'}).content[0].text -match 'node.move') 'filtered reference'
    Assert-CorelTest ((Request-CorelTest 'unknown' @{}).error.code -eq -32601) 'missing method'
    Assert-CorelTest ((Request-CorelTest 'tools/call' @{name='unknown'}).error.code -eq -32602) 'missing tool'
    Assert-CorelTest (Invoke-CorelTest 'apply_operations' @{}).isError 'reject missing fields'
    Assert-CorelTest (Invoke-CorelTest 'list_fonts' @{bad=1}).isError 'reject unknown fields'
    Assert-CorelTest (Invoke-CorelTest 'list_fonts' @{source='online'}).isError 'reject unsupported font sources'
    Assert-CorelTest (Invoke-CorelTest 'list_fonts' @{source='windows';limit=0}).isError 'reject zero font limit'
    $fonts=(Invoke-CorelTest 'list_fonts' @{source='windows';query='arIAL';limit=1}).content[0].text | ConvertFrom-Json
    Assert-CorelTest ($fonts.source -eq 'windows' -and $fonts.fonts.Count -eq 1 -and $fonts.fonts[0] -eq 'Arial') 'Windows family search'
    Assert-CorelTest (($all | Where-Object name -eq 'inspect_table').inputSchema.required -contains 'session_id') 'table requires session'
    Assert-CorelTest ($catalog.operations.'text.set_style' -match 'expected_text') 'guard for whole story changes'
    Assert-CorelTest (Invoke-CorelTest 'inspect_reference' @{path='\\example.invalid\image.png'}).isError 'reject network files'
    $sample=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\docs\example.corel.json'))
    $valid=(Invoke-CorelTest 'validate_design' @{path=$sample}).content[0].text | ConvertFrom-Json
    Assert-CorelTest ($valid.valid -and $valid.layers -eq 4 -and $valid.texts -eq 4 -and $valid.pages -eq 2) 'sample design'
    foreach($bad in @(
        @{op='shape.delete';shape_id='1'},
        @{op='shape.import';path='C:\sample.svg'},
        @{op='shape.create_path';path='M 0 0 C 1 2 Z'},
        @{op='shape.create_path';path='M 5 6 L 0 8';fill=@(0,0,350)},
        @{op='shape.create_rectangle';bounds=@{x=0;y=0;width=1;height=-2}},
        @{op='text.create_artistic';text='Test'},
        @{op='not_registered'}
    )){
        $data=@{width_mm=20;height_mm=30;operations=@($bad)} | ConvertTo-Json -Depth 8
        [IO.File]::WriteAllText($temp,$data)
        Assert-CorelTest (Invoke-CorelTest 'validate_design' @{path=$temp}).isError "reject $($bad.op)"
    }
    $resources=(Request-CorelTest 'resources/list' @{}).result.resources
    Assert-CorelTest ($resources.Count -eq 9) 'embedded topics'
    foreach($topic in $resources) {
        $source=if($topic.uri -eq 'corel://design/overview'){'SKILL.md'}else{'references/'+$topic.uri.Split('/')[-1]+'.md'}
        $disk=[IO.File]::ReadAllText((Join-Path $PSScriptRoot "../coreldraw-design/$source"))
        $read=(Request-CorelTest 'resources/read' @{uri=$topic.uri}).result.contents[0].text
        Assert-CorelTest ($read -ceq $disk) "embedded $source"
    }
    $prompt=(Request-CorelTest 'prompts/get' @{name='coreldraw-design'}).result.messages[0].content.text
    Assert-CorelTest ($prompt -ceq (Invoke-CorelTest 'design_guide').content[0].text) 'prompt matches overview'
    Assert-CorelTest (Invoke-CorelTest 'design_guide' @{topic='../LICENSE'}).isError 'reject path traversal'
    Assert-CorelTest (!(Invoke-CorelTest 'list_fonts' @{query=''}).isError) 'allow empty query'
    $preview=Invoke-CorelTest 'font_proof' @{text='Abc';families=@('Arial','Times New Roman')}
    Assert-CorelTest ($preview.content[1].data.StartsWith('iVBOR')) 'font proof contains PNG'
    $png=$temp+'.png'
    try {
        [IO.File]::WriteAllBytes($png,[Convert]::FromBase64String($preview.content[1].data))
        $diff=(Invoke-CorelTest 'compare_images' @{reference_path=$png;proof_path=$png}).content[0].text | ConvertFrom-Json
        Assert-CorelTest ($diff.mean_absolute_rgb_error -eq 0 -and $diff.pixels_over_mean_delta_16 -eq 0) 'identical proof'
    } finally {if(Test-Path -LiteralPath $png){Remove-Item -LiteralPath $png}}
    $badPage=Get-Content -LiteralPath $sample -Raw -Encoding UTF8 | ConvertFrom-Json
    $badPage.pages[1].operations[0].op='shape.delete'
    [IO.File]::WriteAllText($temp,($badPage | ConvertTo-Json -Depth 16))
    Assert-CorelTest (Invoke-CorelTest 'validate_design' @{path=$temp}).isError 'reject invalid second page before build'
    $badStops=Get-Content -LiteralPath $sample -Raw -Encoding UTF8 | ConvertFrom-Json
    $badStops.pages[0].operations[2].gradient.stops[1].position=25
    [IO.File]::WriteAllText($temp,($badStops | ConvertTo-Json -Depth 16))
    Assert-CorelTest (Invoke-CorelTest 'validate_design' @{path=$temp}).isError 'reject unordered stops'
    Write-Output "$script:checks desktop checks passed ($($start.Arguments))"
} finally {
    $process.StandardInput.Close()
    if(!$process.WaitForExit(5000)){$process.Kill()}
    $process.Dispose()
    if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp}
}
