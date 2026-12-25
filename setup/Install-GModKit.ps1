<#
.SYNOPSIS
  Sets up a Windows PC to make Garry's Mod characters with Blender, with Claude's help if you want it.

.DESCRIPTION
  Installs what can be installed automatically:
    Steam, Blender, Claude Desktop and Crowbar (with winget)
    MPFB, Blender Source Tools and the GMod Character Builder (inside Blender)
    the MakeHuman and xmodels clothing packs (inside MPFB)
  Then it makes your GModModels folder and copies the starter characters there.

  It asks before installing. It skips anything you already have.
  It never deletes files and never replaces files you already have.
  Safe to run again at any time.

.PARAMETER CheckOnly
  Changes nothing. Only shows what is ready and what is missing.

.PARAMETER Yes
  Answers yes to every question.

.PARAMETER SkipAssets
  Does not download the 267 MB MakeHuman clothing pack.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\Install-GModKit.ps1 -CheckOnly
#>
[CmdletBinding()]
param([switch]$CheckOnly, [switch]$Yes, [switch]$SkipAssets)

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$Setup = $PSScriptRoot
$Kit = Split-Path -Parent $Setup
$Models = Join-Path $HOME 'GModModels'                   # the builder always uses this folder
$TestedBlender = '5.3.1'
$AssetName = 'makehuman_system_assets_cc0.zip'
$AssetUrls = @(
    'https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip',
    'https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip')
$Results = New-Object System.Collections.ArrayList

# ------------------------------------------------------------ small helpers

function Write-Step($Text) { Write-Host ''; Write-Host "== $Text" -ForegroundColor Cyan }

function Add-Result($Name, $State, $Note) {
    [void]$Results.Add([pscustomobject]@{ Item = $Name; State = $State; Note = $Note })
    $color = switch ($State) { 'READY' { 'Green' } 'BY HAND' { 'Yellow' } 'MISSING' { 'Yellow' } 'FAILED' { 'Red' } default { 'Gray' } }
    Write-Host ('  {0,-9} {1}  {2}' -f $State, $Name, $Note) -ForegroundColor $color
}

function Confirm-Step($Question) {
    if ($CheckOnly) { return $false }
    if ($Yes) { return $true }
    while ($true) {
        $answer = (Read-Host "  $Question (Y/N)").Trim().ToUpper()
        if ($answer -in 'Y', 'YES') { return $true }
        if ($answer -in 'N', 'NO') { return $false }
    }
}

function Test-Winget { return [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Test-Package($Id) {
    if (-not (Test-Winget)) { return $false }
    & winget list --id $Id --exact --accept-source-agreements | Out-Null
    return $LASTEXITCODE -eq 0
}

function Install-Package($Id, $Version) {
    $options = @('install', '--id', $Id, '--exact', '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements')
    if ($Version) {
        & winget @options --version $Version | Out-Host
        if ($LASTEXITCODE -eq 0) { return $true }
        Write-Host "  Version $Version was not available. Trying the newest one."
    }
    & winget @options | Out-Host
    return $LASTEXITCODE -eq 0
}

function Find-ClaudeDesktop {
    # winget does not always list a Claude Desktop that was installed from the website, so look in Windows too
    if (Get-Command Get-StartApps -ErrorAction SilentlyContinue) {
        if (Get-StartApps -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'Claude' }) { return $true }
    }
    if (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue) {
        if (Get-AppxPackage -Name '*Claude*' -ErrorAction SilentlyContinue) { return $true }
    }
    if ($env:LOCALAPPDATA -and (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'AnthropicClaude'))) { return $true }
    return $false
}

function Get-SteamFolders {
    $roots = @()
    foreach ($key in 'HKCU:\Software\Valve\Steam', 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam') {
        $found = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($found.SteamPath) { $roots += $found.SteamPath }
        if ($found.InstallPath) { $roots += $found.InstallPath }
    }
    if (${env:ProgramFiles(x86)}) { $roots += (Join-Path ${env:ProgramFiles(x86)} 'Steam') }
    foreach ($root in @($roots)) {
        $list = Join-Path $root 'steamapps/libraryfolders.vdf'
        if (Test-Path -LiteralPath $list) {
            foreach ($m in [regex]::Matches((Get-Content -LiteralPath $list -Raw), '"path"\s+"([^"]+)"')) {
                $roots += $m.Groups[1].Value.Replace('\\', '\')
            }
        }
    }
    return @($roots | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)
}

function Find-GarrysMod {
    foreach ($root in Get-SteamFolders) {
        $game = Join-Path $root 'steamapps/common/GarrysMod'
        if ((Test-Path -LiteralPath (Join-Path $game 'bin/studiomdl.exe')) -and
            (Test-Path -LiteralPath (Join-Path $game 'garrysmod/gameinfo.txt'))) { return $game }
    }
    return $null
}

function Get-BlenderVersion($Exe) {
    $line = & $Exe --version | Select-Object -First 1
    if ("$line" -match '(\d+)\.(\d+)\.(\d+)') { return [version]$Matches[0] }
    return $null
}

function Find-Blender {
    $spots = @()
    if ($env:ProgramFiles) {
        $spots += Get-ChildItem -Path (Join-Path $env:ProgramFiles 'Blender Foundation/Blender */blender.exe') -ErrorAction SilentlyContinue |
            ForEach-Object { $_.FullName }
    }
    foreach ($root in Get-SteamFolders) { $spots += Join-Path $root 'steamapps/common/Blender/blender.exe' }
    $command = Get-Command blender -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { $spots += $command.Source }
    $best = $null
    foreach ($exe in @($spots | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -Unique)) {
        $version = Get-BlenderVersion $exe
        if ($version -and (-not $best -or $version -gt $best.Version)) { $best = [pscustomobject]@{ Path = $exe; Version = $version } }
    }
    return $best
}

function Read-Version($Text) {
    if ("$Text" -match '(?m)^version\s*=\s*"([\d.]+)"') { return [version]$Matches[1] }
    return $null
}

function Get-KitBuilderVersion {
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $Setup 'gmod_character_builder.zip'))
        try {
            $reader = New-Object IO.StreamReader($zip.GetEntry('blender_manifest.toml').Open())
            return Read-Version $reader.ReadToEnd()
        } finally { $zip.Dispose() }
    } catch { return $null }
}

function Test-Zip($Path) {
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead($Path)
        $count = $zip.Entries.Count
        $zip.Dispose()
        return $count -gt 0
    } catch { return $false }
}

function Get-AssetPack {
    foreach ($folder in $Setup, (Join-Path $Models 'downloads'), (Join-Path $HOME 'Downloads')) {
        $file = Join-Path $folder $AssetName
        if ((Test-Path -LiteralPath $file) -and (Test-Zip $file)) { return $file }
    }
    if ($CheckOnly -or $SkipAssets) { return $null }
    if (-not (Confirm-Step 'Download the MakeHuman skins and clothes, 267 MB?')) { return $null }
    $folder = Join-Path $Models 'downloads'
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $file = Join-Path $folder $AssetName
    if (Test-Path -LiteralPath $file) { $file = Join-Path $folder ('new_' + $AssetName) }     # keep the damaged one
    foreach ($url in $AssetUrls) {
        Write-Host "  Downloading from $(([uri]$url).Host). This can take a while ..."
        $part = Join-Path $folder ('part_' + [guid]::NewGuid().ToString('N').Substring(0, 8) + '.zip')
        try {
            Invoke-WebRequest -Uri $url -OutFile $part -UseBasicParsing -ErrorAction Stop
            if ((Test-Zip $part) -and -not (Test-Path -LiteralPath $file)) {
                Move-Item -LiteralPath $part -Destination $file -ErrorAction Stop
                return $file
            }
            Write-Host '  The download was not a complete zip file.'
        } catch { Write-Host "  That did not work: $($_.Exception.Message)" }
    }
    return $null
}

function Copy-IfNew($From, $Folder) {
    New-Item -ItemType Directory -Path $Folder -Force | Out-Null
    $to = Join-Path $Folder (Split-Path -Leaf $From)
    if (Test-Path -LiteralPath $to) { return "kept your own $(Split-Path -Leaf $to)" }
    Copy-Item -LiteralPath $From -Destination $to
    return "copied $(Split-Path -Leaf $to)"
}

function Test-Bridge {
    $client = New-Object Net.Sockets.TcpClient
    try { return $client.ConnectAsync('127.0.0.1', 9876).Wait(700) -and $client.Connected } catch { return $false } finally { $client.Dispose() }
}

# ------------------------------------------------------------ programs

function Install-Programs {
    Write-Step 'Programs'
    if (-not (Test-Winget)) {
        Add-Result 'winget' 'BY HAND' 'Install "App Installer" from the Microsoft Store, then run this again'
    }

    $list = @(
        @{ Name = 'Steam'; Id = 'Valve.Steam'; Page = 'https://store.steampowered.com/about/'; Why = 'needed for Garry''s Mod' }
        @{ Name = 'Blender'; Id = 'BlenderFoundation.Blender'; Page = 'https://www.blender.org/download/'; Why = 'needed'; Version = $TestedBlender }
        @{ Name = 'Claude Desktop'; Id = 'Anthropic.Claude'; Page = 'https://claude.ai/download'; Why = 'only needed for help from Claude; accounts are 18+' }
        @{ Name = 'Crowbar'; Id = 'ZeqMacaw.Crowbar'; Page = 'https://github.com/ZeqMacaw/Crowbar/releases'; Why = 'the builder compiles without it'; Optional = $true }
    )
    foreach ($app in $list) {
        $have = switch ($app.Name) {
            'Steam' { [bool](Get-SteamFolders | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'steam.exe') }) }
            'Blender' { [bool](Find-Blender) }
            'Claude Desktop' { Find-ClaudeDesktop }
            default { $false }
        }
        if (-not $have) { $have = Test-Package $app.Id }
        if ($have) { Add-Result $app.Name 'READY' ''; continue }
        if ($CheckOnly) { Add-Result $app.Name $(if ($app.Optional) { 'OPTIONAL' } else { 'MISSING' }) $app.Why; continue }
        if (-not (Test-Winget)) { Add-Result $app.Name 'BY HAND' $app.Page; continue }
        if (-not (Confirm-Step "Install $($app.Name)? ($($app.Why))")) { Add-Result $app.Name 'SKIPPED' $app.Why; continue }
        if (Install-Package $app.Id $app.Version) { Add-Result $app.Name 'READY' 'installed' }
        elseif ($app.Optional) { Add-Result $app.Name 'OPTIONAL' "winget could not install it. If you want it: $($app.Page)" }
        else { Add-Result $app.Name 'BY HAND' "winget could not install it. Get it from $($app.Page)" }
    }

    $game = Find-GarrysMod
    if ($game) { Add-Result "Garry's Mod" 'READY' $game }
    else {
        if (Confirm-Step "Garry's Mod was not found. Ask Steam to install it? (You must own it)") { Start-Process 'steam://install/4000' }
        Add-Result "Garry's Mod" 'BY HAND' 'Install it in Steam and start it once'
    }

    # Claude Desktop needs this Windows feature to run commands on the PC
    $feature = $null
    if (Get-Command Get-CimInstance -ErrorAction SilentlyContinue) {
        $feature = Get-CimInstance -ClassName Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'" -ErrorAction SilentlyContinue
    }
    if (-not $feature) { Add-Result 'Virtual Machine Platform' 'UNKNOWN' 'Windows did not say. Only matters if Claude cannot use your folder' }
    elseif ($feature.InstallState -eq 1) { Add-Result 'Virtual Machine Platform' 'READY' '' }
    elseif (Confirm-Step 'Turn on the Windows feature "Virtual Machine Platform"? Claude Desktop uses it. Needs admin rights and a restart') {
        try {
            $run = Start-Process powershell -Verb RunAs -Wait -PassThru -ErrorAction Stop -ArgumentList '-NoProfile -Command "Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart | Out-Null; if (-not $?) { exit 1 }"'
            if ($run.ExitCode -eq 0) { Add-Result 'Virtual Machine Platform' 'READY' 'Restart Windows when this is finished' }
            else { Add-Result 'Virtual Machine Platform' 'FAILED' 'Turn it on in "Turn Windows features on or off"' }
        } catch { Add-Result 'Virtual Machine Platform' 'SKIPPED' 'Admin rights were not given' }
    }
    else { Add-Result 'Virtual Machine Platform' 'MISSING' 'Only needed for Claude to use your folder' }
}

# ------------------------------------------------------------ inside Blender

function Install-BlenderParts {
    Write-Step 'Inside Blender'
    $blender = Find-Blender
    if (-not $blender) { Add-Result 'Blender add-ons' 'MISSING' 'Install Blender first, then run this again'; return }
    Write-Host "  Using Blender $($blender.Version): $($blender.Path)"
    if ($blender.Version -lt [version]'5.1.0') {
        Add-Result 'Blender version' 'BY HAND' "Claude's connection needs 5.1 or newer. Tested with $TestedBlender"
        return
    }
    if ($blender.Version -ne [version]$TestedBlender) { Write-Host "  This kit was tested with $TestedBlender. Yours may still work." -ForegroundColor Yellow }

    if ($CheckOnly) {
        $base = Join-Path $env:APPDATA ('Blender Foundation/Blender/{0}.{1}' -f $blender.Version.Major, $blender.Version.Minor)
        $parts = @(
            @('MPFB', 'extensions/blender_org/mpfb'),
            @('Blender Source Tools', 'scripts/addons/io_scene_valvesource'),
            @('GMod Character Builder', 'extensions/user_default/gmod_character_builder'))
        foreach ($part in $parts) {
            $folder = Join-Path $base $part[1]
            if (-not (Test-Path -LiteralPath $folder)) { Add-Result $part[0] 'MISSING' ''; continue }
            $note = ''
            $manifest = Join-Path $folder 'blender_manifest.toml'
            if (Test-Path -LiteralPath $manifest) {
                $mine = Read-Version (Get-Content -LiteralPath $manifest -Raw)
                if ($mine) { $note = "version $mine" }
                if ($part[0] -eq 'GMod Character Builder') {
                    $new = Get-KitBuilderVersion
                    if ($mine -and $new -and $new -gt $mine) { $note += ". This kit has $new; RUN SETUP.cmd updates it" }
                }
            }
            Add-Result $part[0] 'READY' $note
        }
        $mcp = Get-ChildItem -Path (Join-Path $base 'extensions/*/mcp/blender_manifest.toml') -ErrorAction SilentlyContinue
        if ($mcp) { Add-Result 'Blender add-on for Claude (MCP)' 'READY' '' }
        else { Add-Result 'Blender add-on for Claude (MCP)' 'BY HAND' 'See part 4 of START HERE.html' }
        if (Get-Process -Name blender -ErrorAction SilentlyContinue) {
            if (Test-Bridge) { Add-Result 'Blender is listening for Claude' 'READY' 'port 9876' }
            else { Add-Result 'Blender is listening for Claude' 'MISSING' 'Start the MCP server in Blender' }
        }
        return
    }

    if (-not (Confirm-Step 'Install MPFB, Blender Source Tools, the GMod Character Builder and the clothing packs into Blender?')) {
        Add-Result 'Blender add-ons' 'SKIPPED' ''; return
    }
    while (Get-Process -Name blender -ErrorAction SilentlyContinue) {
        if ($Yes) { Add-Result 'Blender add-ons' 'BY HAND' 'Blender was open. Save, close it and run this again'; return }
        $answer = Read-Host '  Blender is open. Save your work and close it, then press Enter (or type S to skip)'
        if ($answer.Trim().ToUpper() -eq 'S') { Add-Result 'Blender add-ons' 'SKIPPED' 'Blender was open'; return }
    }

    $have = Test-Path -LiteralPath (Join-Path $env:APPDATA ('Blender Foundation/Blender/{0}.{1}/extensions/blender_org/mpfb' -f $blender.Version.Major, $blender.Version.Minor))
    if (-not $have) {
        Write-Host '  Getting MPFB from extensions.blender.org ...'
        & $blender.Path --online-mode --command extension install --sync --enable mpfb | Out-Host
    }

    $packs = @()
    $assets = Get-AssetPack
    if ($assets) { $packs += $assets } else { Add-Result 'MakeHuman clothes and skins' 'BY HAND' 'Skipped or could not be downloaded. See part 2 of START HERE.html' }
    $own = Join-Path $Setup 'xmodels_freak_pack.zip'
    if (Test-Path -LiteralPath $own) { $packs += $own } else { Add-Result 'xmodels clothes' 'BY HAND' 'xmodels_freak_pack.zip is not in the setup folder' }

    $options = @('--background', '--python-exit-code', '1', '--python', (Join-Path $Setup 'blender_setup.py'), '--', $Setup) + $packs
    $output = & $blender.Path @options
    $seen = 0
    foreach ($line in $output) {
        if ("$line" -match '^RESULT\|(.+?)\|(OK|SKIP|FAIL)\|(.*)$') {
            $seen++
            $state = if ($Matches[2] -eq 'FAIL') { 'FAILED' } else { 'READY' }
            Add-Result $Matches[1] $state $Matches[3]
        }
    }
    if ($seen -eq 0) {
        Add-Result 'Blender add-ons' 'FAILED' 'Blender stopped early. The log has the details'
        $output | Out-Host
    }
}

# ------------------------------------------------------------ your folder

function Initialize-Folder {
    Write-Step 'Your GModModels folder'
    if ($CheckOnly) {
        if (Test-Path -LiteralPath $Models) { Add-Result 'GModModels folder' 'READY' $Models } else { Add-Result 'GModModels folder' 'MISSING' $Models }
        return
    }
    New-Item -ItemType Directory -Path $Models -Force | Out-Null
    $characters = Join-Path $Kit 'characters'
    if (Test-Path -LiteralPath $characters) {
        foreach ($file in Get-ChildItem -LiteralPath $characters -Filter *.blend) {
            Write-Host "  $(Copy-IfNew $file.FullName (Join-Path $Models $file.BaseName))"
        }
    }
    $pieces = Join-Path $Kit 'pieces'
    if (Test-Path -LiteralPath $pieces) {
        foreach ($file in Get-ChildItem -LiteralPath $pieces -Filter *.blend) { Write-Host "  $(Copy-IfNew $file.FullName (Join-Path $Models 'pieces'))" }
    }
    $docs = Join-Path $Kit 'docs'
    if (Test-Path -LiteralPath $docs) {
        foreach ($file in Get-ChildItem -LiteralPath $docs -File) { Write-Host "  $(Copy-IfNew $file.FullName (Join-Path $Models 'docs'))" }
    }
    Add-Result 'GModModels folder' 'READY' $Models
}

# ------------------------------------------------------------ run

Write-Host "Garry's Mod character kit setup" -ForegroundColor White
if ($CheckOnly) { Write-Host 'Check only: nothing will be changed.' }
else { Write-Host 'I ask before installing. Nothing is deleted, and files you already have are kept.' }

$log = $null
if (-not $CheckOnly) {
    New-Item -ItemType Directory -Path $Models -Force | Out-Null
    $log = Join-Path $Models ('setup_log_{0}.txt' -f (Get-Date -Format 'yyyy-MM-dd_HHmmss'))
    try { Start-Transcript -Path $log | Out-Null } catch { $log = $null }
}

Install-Programs
Install-BlenderParts
Initialize-Folder

Write-Step 'Summary'
($Results | Format-Table -AutoSize -Wrap | Out-String -Width 160).TrimEnd() | Out-Host
$left = @($Results | Where-Object { $_.State -in 'BY HAND', 'MISSING', 'FAILED' })
Write-Host ''
if ($left.Count) { Write-Host "$($left.Count) item(s) still need attention. START HERE.html explains each one." -ForegroundColor Yellow }
else { Write-Host 'Everything this script can do is done. Continue with part 3 of START HERE.html.' -ForegroundColor Green }
if ($log) { Write-Host "Log: $log"; try { Stop-Transcript | Out-Null } catch { Write-Verbose 'The log was already closed' } }
