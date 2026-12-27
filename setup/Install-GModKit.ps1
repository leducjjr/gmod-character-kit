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
  At the end it can write your prompt for Claude, with this PC's details already filled in.

.PARAMETER CheckOnly
  Installs and changes nothing. Shows what is ready and what is missing.
  It asks before saving a prompt for Claude.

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
    return Read-YesNo $Question
}

function Read-YesNo($Question) {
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

    if (-not (Confirm-Step 'Set up the Blender add-ons and clothing packs? (Installs what is missing, updates an older builder, skips the rest)')) {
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
        & $blender.Path --online-mode --command extension install --sync --enable mpfb | Where-Object { "$_" -notmatch '^PROGRESS' } | Out-Host
    }

    $packs = @()
    $library = Join-Path $env:APPDATA ('Blender Foundation/Blender/{0}.{1}/extensions/.user/*/mpfb/data/packs/makehuman_system_assets.json' -f $blender.Version.Major, $blender.Version.Minor)
    $assets = $null
    if (Test-Path -Path $library) { Add-Result 'MakeHuman clothes and skins' 'READY' 'already in the MPFB library' }
    elseif ($assets = Get-AssetPack) { $packs += $assets } else { Add-Result 'MakeHuman clothes and skins' 'BY HAND' 'Skipped or could not be downloaded. See part 2 of START HERE.html' }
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

# Help files must match the kit. An older one is moved into docs\old, never deleted.
function Copy-HelpFile([string]$Source, [string]$Folder) {
    $name = Split-Path $Source -Leaf
    $target = Join-Path $Folder $name
    if (-not (Test-Path -LiteralPath $target)) { return Copy-IfNew $Source $Folder }
    if ((Get-FileHash -LiteralPath $Source).Hash -eq (Get-FileHash -LiteralPath $target).Hash) { return "up to date: $name" }
    $old = Join-Path $Folder 'old'
    New-Item -ItemType Directory -Path $old -Force | Out-Null
    $stamp = '{0}_{1}' -f (Get-Date -Format 'yyyy-MM-dd_HHmmss'), $name
    Move-Item -LiteralPath $target -Destination (Join-Path $old $stamp) -ErrorAction Stop
    Copy-Item -LiteralPath $Source -Destination $target -ErrorAction Stop
    "updated $name (the older one is in docs\old)"
}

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
        foreach ($file in Get-ChildItem -LiteralPath $docs -File) { Write-Host "  $(Copy-HelpFile $file.FullName (Join-Path $Models 'docs'))" }
    }
    Add-Result 'GModModels folder' 'READY' $Models
}

# ------------------------------------------------------------ the prompt for Claude

function Get-PCDetails {
    $windows = 'Windows'; $cpu = 'unknown processor'; $memory = 'unknown memory'; $cards = @()
    if (Get-Command Get-CimInstance -ErrorAction SilentlyContinue) {
        $os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
        if ($os.Caption) { $windows = ($os.Caption -replace '^Microsoft\s+', '').Trim() }
        $chip = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($chip.Name) { $cpu = ($chip.Name -replace '\((R|TM)\)', '' -replace '\s+', ' ').Trim() }
        $computer = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
        if ($computer.TotalPhysicalMemory) { $memory = '{0} GB memory' -f [math]::Round($computer.TotalPhysicalMemory / 1GB) }
        # Windows reports at most 4 GB of graphics memory here, so the real size comes from the registry
        $sizes = @{}
        Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*' -ErrorAction SilentlyContinue |
            ForEach-Object { if ($_.DriverDesc -and $_.'HardwareInformation.qwMemorySize') { $sizes[$_.DriverDesc] = $_.'HardwareInformation.qwMemorySize' } }
        foreach ($card in Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue) {
            if (-not $card.Name -or $card.Name -match 'Basic|Remote|Virtual|Mirror') { continue }
            $size = $sizes[$card.Name]
            $cards += $(if ($size) { '{0} ({1} GB)' -f $card.Name, [math]::Round($size / 1GB) } else { $card.Name })
        }
    }
    $graphics = if ($cards) { ($cards | Select-Object -Unique) -join ' and ' } else { 'unknown graphics card' }
    return "$windows, $cpu, $memory, $graphics"
}

function Get-InstalledDetails($Blender) {
    if (-not $Blender) { return 'Blender is not installed yet.' }
    $base = Join-Path $env:APPDATA ('Blender Foundation/Blender/{0}.{1}' -f $Blender.Version.Major, $Blender.Version.Minor)
    $have = @(); $missing = @()
    $parts = @(
        @('MPFB', 'extensions/*/mpfb'), @('GMod Character Builder', 'extensions/*/gmod_character_builder'),
        @('MCP (the connection to Claude)', 'extensions/*/mcp'), @('Blender Source Tools', 'scripts/addons/io_scene_valvesource'))
    foreach ($part in $parts) {
        $folder = Get-Item -Path (Join-Path $base $part[1]) -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $folder) { $missing += $part[0]; continue }
        $version = $null
        $manifest = Join-Path $folder.FullName 'blender_manifest.toml'
        if (Test-Path -LiteralPath $manifest) { $version = Read-Version (Get-Content -LiteralPath $manifest -Raw) }
        $have += $(if ($version) { "$($part[0]) $version" } else { $part[0] })
    }
    $text = "Blender $($Blender.Version)"
    if ($have) { $text += ' with the add-ons ' + ($have -join ', ') }
    if ($missing) { $text += '. Not installed yet: ' + ($missing -join ', ') }
    return $text
}

function Read-Mouse {
    if ($Yes) { return 'not sure, please ask me' }
    Write-Host '  What do you move the pointer with?'
    Write-Host '    1  A mouse with a wheel you can press'
    Write-Host '    2  A trackball, or a mouse without a middle button'
    Write-Host '    3  A laptop touchpad'
    while ($true) {
        switch ((Read-Host '  Type 1, 2 or 3').Trim()) {
            '1' { return 'normal mouse with a wheel' }
            '2' { return 'trackball or a mouse without a middle button' }
            '3' { return 'laptop touchpad, no middle button' }
        }
    }
}

function Set-PromptPaths($Line, $Library, $Game) {
    $Line = $Line.Replace('C:\Users\[my Windows name]\GModModels', $Models)
    $Line = $Line.Replace('C:\Users\[my Windows name]\AppData\Roaming\Blender Foundation\Blender\5.3\extensions\.user\blender_org\mpfb\data', $Library)
    if ($Game) { $Line = $Line.Replace('C:\Program Files (x86)\Steam\steamapps\common\GarrysMod', $Game) }
    $Line
}

# The prompt for each new character. An existing one is kept, because people edit it.
function New-CharacterPrompt($Library, $Game) {
    $template = Join-Path $Kit 'docs/NEW_CHARACTER_PROMPT.txt'
    if (-not (Test-Path -LiteralPath $template)) { return }
    $file = Join-Path $Models 'new_character_prompt.txt'
    if (Test-Path -LiteralPath $file) { Write-Host '  Kept your own new_character_prompt.txt'; return }
    $lines = foreach ($line in Get-Content -LiteralPath $template -Encoding UTF8) { Set-PromptPaths $line $Library $Game }
    try { $lines | Set-Content -LiteralPath $file -Encoding UTF8 -ErrorAction Stop }
    catch { Write-Host "  Could not save it: $($_.Exception.Message)" -ForegroundColor Red; return }
    Write-Host "  Saved: $file" -ForegroundColor Green
    Write-Host '  Use that one later: start a new chat for each new character and paste it in.'
}

function New-ClaudePrompt {
    $template = Join-Path $Kit 'docs/CLAUDE_PROMPT.txt'
    if (-not (Test-Path -LiteralPath $template)) { return }
    Write-Step 'Your prompt for Claude'
    if (-not (Test-Path -LiteralPath $Models)) { Write-Host '  Use RUN SETUP.cmd first. It makes the folder that Claude will work in.'; return }
    if (-not (Read-YesNo 'Write your prompt for Claude, with the details of this PC filled in?')) { return }

    $mouse = Read-Mouse
    $blender = Find-Blender
    $game = Find-GarrysMod
    if ($game) { $game = (Resolve-Path -LiteralPath $game).ProviderPath }
    $library = 'not installed yet'
    if ($blender) {
        $library = Join-Path $env:APPDATA ('Blender Foundation\Blender\{0}.{1}\extensions\.user\blender_org\mpfb\data' -f $blender.Version.Major, $blender.Version.Minor)
    }
    $gameText = if ($game) { "Garry's Mod on Steam." } else { "Garry's Mod is not installed yet." }
    $lines = foreach ($line in Get-Content -LiteralPath $template -Encoding UTF8) {
        if ($line.StartsWith('- PC: ')) { '- PC: ' + (Get-PCDetails) }
        elseif ($line.StartsWith('- Mouse: ')) { "- Mouse: $mouse" }
        elseif ($line.StartsWith('- Nickname ')) { "- Nickname used in the game's folders: xmodels, unless I changed it in the GMod Character Builder's preferences" }
        elseif ($line.StartsWith('- Installed: ')) { "- Installed: $(Get-InstalledDetails $blender). $gameText" }
        else { Set-PromptPaths $line $library $game }
    }
    $file = Join-Path $Models 'my_claude_prompt.txt'
    if (Test-Path -LiteralPath $file) { $file = Join-Path $Models ('my_claude_prompt_{0}.txt' -f (Get-Date -Format 'yyyy-MM-dd_HHmmss')) }
    try { $lines | Set-Content -LiteralPath $file -Encoding UTF8 -ErrorAction Stop }
    catch { Write-Host "  Could not save it: $($_.Exception.Message)" -ForegroundColor Red; return }

    $copied = $false
    try { ($lines -join "`r`n") | Set-Clipboard -ErrorAction Stop; $copied = $true } catch { Write-Verbose 'No clipboard' }
    Write-Host "  Saved: $file" -ForegroundColor Green
    if ($copied) { Write-Host '  This one is also copied. In Claude Desktop, start a new chat, click the message box and press Ctrl+V.' -ForegroundColor Green }
    else { Write-Host '  In the window that opens, press Ctrl+A and Ctrl+C. Then paste it into a new chat in Claude Desktop.' }
    New-CharacterPrompt $library $game
    Write-Host '  Both have your Windows user name in them, so send them only to Claude.'
    try { Start-Process notepad.exe -ArgumentList ('"{0}"' -f $file) -ErrorAction Stop } catch { Write-Verbose 'Could not open Notepad' }
}

# ------------------------------------------------------------ run

Write-Host "Garry's Mod character kit setup" -ForegroundColor White
if ($CheckOnly) { Write-Host 'Check only: nothing will be installed or changed.' }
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
New-ClaudePrompt
if ($log) { Write-Host "Log: $log"; try { Stop-Transcript | Out-Null } catch { Write-Verbose 'The log was already closed' } }
