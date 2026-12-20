$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$path = Join-Path $PWD 'work'
New-Item -ItemType Directory -Path $path -Force | Out-Null
$pkg = Join-Path $path 'webview.nupkg'
if (!(Test-Path -LiteralPath $pkg)) {
    Invoke-WebRequest -Uri 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.3537.50/microsoft.web.webview2.1.0.3537.50.nupkg' -OutFile $pkg
}
if ((Get-FileHash -LiteralPath $pkg).Hash -ne '5ea526bbd728adda0da4d31219267e96460494a427e4894c4e09d9f320f4b9aa') { throw 'WebView2 package hash mismatch' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($pkg)
try {
 foreach ($entry in @('lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.WinForms.dll','runtimes/win-x64/native/WebView2Loader.dll')) {
  $dst = Join-Path "$PWD\app\desktop" ([IO.Path]::GetFileName($entry))
  [IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry($entry),$dst,$true)
 }
} finally { $zip.Dispose() }
& .\app\desktop\build.cmd
if ($LASTEXITCODE) {throw 'Desktop compile failed'}
$csc="$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319"
$refs='Foundation','Globalization','Graphics','Media','Storage'|ForEach-Object {"/reference:$env:SystemRoot\System32\WinMetadata\Windows.$_.winmd"}
& "$csc\csc.exe" /nologo /target:exe /platform:x64 /optimize+ /reference:System.Web.Extensions.dll /reference:System.Runtime.dll /reference:System.Runtime.InteropServices.WindowsRuntime.dll /reference:System.ObjectModel.dll /reference:System.Collections.dll "/reference:$csc\System.Runtime.WindowsRuntime.dll" @refs /out:app\desktop\SlideRead.exe app\desktop\SlideRead.cs
if($LASTEXITCODE){throw 'compile failed'}
