[CmdletBinding()]
param(
    [string]$SourceRoot,
    [ValidateSet('codex', 'claude', 'both')]
    [string]$Target = 'both',
    [string]$CodexSkillsRoot = (Join-Path $HOME '.agents\skills'),
    [string]$ClaudeSkillsRoot = (Join-Path $HOME '.claude\skills'),
    [string]$ClaudeCommandsRoot = (Join-Path $HOME '.claude\commands'),
    [string]$BackupsRoot = (Join-Path $HOME '.minecraftkit\backups'),
    [string]$Python = 'python',
    [switch]$PlanOnly
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($SourceRoot)) {
    $SourceRoot = Split-Path -Parent $PSScriptRoot
}
$CanonicalSkillName = 'minecraftkit'
$LegacySkillName = 'minecraft-rpg-kit'
# Never installed, at any depth. The same list is in scripts/validate_kit.py and npm/lib/posix-installer.js.
$ExcludedNames = @(
    'dist', 'npm', 'bot', 'bridge-plugin', 'client-mod', 'docker', 'site', 'showcase', 'tests', 'maintainers',
    'source-inventory.json', 'rbxkit', 'node_modules', '__pycache__', '.pytest_cache', '.git', '.github', '.gitignore',
    '.gitattributes', 'Dockerfile', 'glama.json', 'smithery.yaml', 'server.json'
)
$InstallCodex = $Target -eq 'codex' -or $Target -eq 'both'
$InstallClaude = $Target -eq 'claude' -or $Target -eq 'both'

function Get-FullPath {
    param([Parameter(Mandatory)][string]$Path)
    return [IO.Path]::GetFullPath($Path)
}

function Get-RelativePath {
    param(
        [Parameter(Mandatory)][string]$Root,
        [Parameter(Mandatory)][string]$Path
    )
    $rootPath = (Get-FullPath $Root).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    $rootUri = [Uri]::new($rootPath)
    $pathUri = [Uri]::new((Get-FullPath $Path))
    return [Uri]::UnescapeDataString($rootUri.MakeRelativeUri($pathUri).ToString()).Replace('/', [IO.Path]::DirectorySeparatorChar)
}

function Get-Sha256 {
    # Not Get-FileHash: Windows PowerShell cannot find it when it is started from PowerShell 7, which hands down its own module folders.
    param([Parameter(Mandatory)][string]$Path)
    $stream = [IO.File]::OpenRead($Path)
    try {
        $hasher = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-', '') }
        finally { $hasher.Dispose() }
    }
    finally { $stream.Dispose() }
}

function Test-ReparsePoint {
    param([Parameter(Mandatory)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    return [bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
}

function Test-PathsOverlap {
    param(
        [Parameter(Mandatory)][string]$First,
        [Parameter(Mandatory)][string]$Second
    )
    $firstPath = (Get-FullPath $First).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $secondPath = (Get-FullPath $Second).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if ($firstPath.Equals($secondPath, [StringComparison]::OrdinalIgnoreCase)) { return $true }
    $firstPrefix = $firstPath + [IO.Path]::DirectorySeparatorChar
    $secondPrefix = $secondPath + [IO.Path]::DirectorySeparatorChar
    return $firstPrefix.StartsWith($secondPrefix, [StringComparison]::OrdinalIgnoreCase) -or
        $secondPrefix.StartsWith($firstPrefix, [StringComparison]::OrdinalIgnoreCase)
}

function Assert-NoReparseAncestors {
    param([Parameter(Mandatory)][string]$Path)
    $current = Get-FullPath $Path
    while ($current) {
        if ((Test-Path -LiteralPath $current) -and (Test-ReparsePoint $current)) {
            throw "Reparse-point path or ancestor is not allowed: $current"
        }
        $parent = [IO.Directory]::GetParent($current)
        if ($null -eq $parent -or $parent.FullName.Equals($current, [StringComparison]::OrdinalIgnoreCase)) {
            break
        }
        $current = $parent.FullName
    }
}

function Assert-DirectChild {
    param(
        [Parameter(Mandatory)][string]$Child,
        [Parameter(Mandatory)][string]$Parent
    )
    $fullChild = Get-FullPath $Child
    $fullParent = (Get-FullPath $Parent).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $childParent = [IO.Path]::GetDirectoryName($fullChild).TrimEnd([IO.Path]::DirectorySeparatorChar)
    if (-not $childParent.Equals($fullParent, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Unsafe path is not a direct child of $fullParent`: $fullChild"
    }
}

function Assert-SafeName {
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string]$Label
    )
    if ($Name -cnotmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$') {
        throw "Unsafe $Label name: $Name"
    }
}

function Assert-PhysicalTree {
    param([Parameter(Mandatory)][string]$Root)
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        throw "Payload directory does not exist: $Root"
    }
    if (Test-ReparsePoint $Root) { throw "Reparse-point root is not allowed: $Root" }
    foreach ($item in Get-ChildItem -LiteralPath $Root -Recurse -Force) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Reparse point is not allowed in payload: $($item.FullName)"
        }
    }
}

function Get-PayloadFiles {
    param([Parameter(Mandatory)][string]$Root)
    $fullRoot = Get-FullPath $Root
    return @(
        Get-ChildItem -LiteralPath $fullRoot -Recurse -File -Force |
            Where-Object {
                $relative = Get-RelativePath -Root $fullRoot -Path $_.FullName
                $parts = $relative -split '[\\/]'
                -not ($parts | Where-Object { $ExcludedNames -contains $_ }) -and
                $_.Extension -ne '.pyc' -and
                -not ($parts | Where-Object {
                    $_ -like '.api-stage-*' -or $_ -like '.web-stage-*' -or
                    $_ -like '.minecraftkit-stage-*' -or $_ -like '.minecraftkit-commands-stage-*'
                })
            } |
            Sort-Object FullName
    )
}

function Copy-Payload {
    param(
        [Parameter(Mandatory)][string]$Source,
        [Parameter(Mandatory)][string]$Destination
    )
    $sourcePath = Get-FullPath $Source
    if (Test-Path -LiteralPath $sourcePath -PathType Leaf) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $Destination) -Force | Out-Null
        Copy-Item -LiteralPath $sourcePath -Destination $Destination -Force
        return
    }
    $files = @(Get-PayloadFiles $sourcePath)
    if (-not $files.Count) { throw "Payload has no files: $sourcePath" }
    foreach ($file in $files) {
        $relative = Get-RelativePath -Root $sourcePath -Path $file.FullName
        $candidate = Join-Path $Destination $relative
        if ((Get-FullPath $candidate).Length -ge 240) {
            throw "Destination path exceeds conservative Windows limit; choose a shorter install root: $candidate"
        }
    }
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    foreach ($file in $files) {
        $relative = Get-RelativePath -Root $sourcePath -Path $file.FullName
        $target = Join-Path $Destination $relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    }
}

function Get-ContentManifest {
    param([Parameter(Mandatory)][string]$Root)
    $fullRoot = Get-FullPath $Root
    if (Test-Path -LiteralPath $fullRoot -PathType Leaf) {
        $hash = (Get-Sha256 $fullRoot).ToLowerInvariant()
        return @("$((Get-Item -LiteralPath $fullRoot -Force).Length)|$hash")
    }
    return @(
        foreach ($file in @(Get-PayloadFiles $fullRoot)) {
            $relative = (Get-RelativePath -Root $fullRoot -Path $file.FullName).Replace('\', '/')
            $hash = (Get-Sha256 $file.FullName).ToLowerInvariant()
            "$relative|$($file.Length)|$hash"
        }
    )
}

# Most targets are folders; the /mc entry command is one file.
function Test-Payload {
    param([Parameter(Mandatory)][string]$Path, [Parameter(Mandatory)][string]$Kind)
    $pathType = if ($Kind -eq 'command') { 'Leaf' } else { 'Container' }
    return Test-Path -LiteralPath $Path -PathType $pathType
}

function Assert-PhysicalPayload {
    param([Parameter(Mandatory)][string]$Path, [Parameter(Mandatory)][string]$Kind)
    if ($Kind -ne 'command') { Assert-PhysicalTree $Path; return }
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Expected a regular file: $Path" }
    if (Test-ReparsePoint $Path) { throw "Reparse point is not allowed in payload: $Path" }
}

# Where an update keeps the previous kit: ~/.minecraftkit/backups/<date>-<version>/<place>/<name>.
# Assistants load everything in their skills and commands folders, so a backup there shows up as a second
# copy of the kit. ~/.minecraftkit also holds files of the user: only the backups folder in it is ever
# listed, read or written here. npm/lib/install-backups.js follows the same rules.
$KeptBackups = 3
$BackupScheme = 'minecraftkit-backup-1'
$BackupSetPattern = '^\d{8}-\d{6}-(?:\d+\.\d+\.\d+|unknown)(?:-\d+)?$'
$EarlierBackupPattern = '^(?:minecraftkit|mc(?:-[a-z0-9]+)*|mc\.md)\.backup-\d{8}-\d{6}-[0-9a-f]{32}$'

function Get-Fingerprint {
    param([Parameter(Mandatory)][string]$Path)
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        return @(Get-Sha256 $Path)
    }
    $fullRoot = Get-FullPath $Path
    return @(
        foreach ($item in @(Get-ChildItem -LiteralPath $fullRoot -Recurse -Force | Sort-Object FullName)) {
            $relative = (Get-RelativePath -Root $fullRoot -Path $item.FullName).Replace('\', '/')
            if ($item.PSIsContainer) { "$relative|folder" }
            else { "$relative|$(Get-Sha256 $item.FullName)" }
        }
    )
}

function Move-Payload {
    param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Destination)
    if (Test-Path -LiteralPath $Destination) { throw "Refusing to overwrite: $Destination" }
    New-Item -ItemType Directory -Path (Split-Path -Parent $Destination) -Force | Out-Null
    if (Test-Path -LiteralPath $Source -PathType Leaf) {
        [System.IO.File]::Move($Source, $Destination)
        return
    }
    try {
        [System.IO.Directory]::Move($Source, $Destination)
        return
    }
    catch [System.IO.IOException] {
        # Folders cannot be renamed to another disk. Anything else that went wrong fails again below.
        if ((Test-Path -LiteralPath $Destination) -or -not (Test-Path -LiteralPath $Source -PathType Container)) { throw }
    }
    try {
        Copy-Item -LiteralPath $Source -Destination $Destination -Recurse -Force
        if ((@(Get-Fingerprint $Source) -join "`n") -cne (@(Get-Fingerprint $Destination) -join "`n")) {
            throw "The copy differs from its source: $Source"
        }
    }
    catch {
        if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Recurse -Force }
        throw
    }
    try { Remove-Item -LiteralPath $Source -Recurse -Force -ErrorAction Stop }
    catch {
        # The copy is complete, the source may be half gone: the caller has to restore from the copy.
        $_.Exception.Data['MckitCopied'] = $true
        throw
    }
}

function Get-InstalledVersion {
    param([Parameter(Mandatory)][string]$KitFolder)
    try {
        $version = [string](Get-Content -LiteralPath (Join-Path $KitFolder 'manifest.json') -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).version
        if ($version -cmatch '^\d+\.\d+\.\d+$') { return $version }
    }
    catch { }
    return 'unknown'
}

function New-BackupSetPath {
    param([Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Name)
    $path = Join-Path $Root $Name
    for ($number = 2; Test-Path -LiteralPath $path; $number++) { $path = Join-Path $Root "$Name-$number" }
    return $path
}

function New-BackupSet {
    param([Parameter(Mandatory)][string]$Path, [Parameter(Mandatory)][string]$Version, [Parameter(Mandatory)][bool]$Keep)
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
    $info = [ordered]@{ scheme = $BackupScheme; version = $Version; keep = $Keep } | ConvertTo-Json
    [System.IO.File]::WriteAllText((Join-Path $Path 'backup.json'), "$info`n")
}

function Remove-EmptyBackupSet {
    param([Parameter(Mandatory)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return }
    foreach ($folder in @(Get-ChildItem -LiteralPath $Path -Directory -Force)) {
        if (-not @(Get-ChildItem -LiteralPath $folder.FullName -Force).Count) { [System.IO.Directory]::Delete($folder.FullName) }
    }
    if (@(Get-ChildItem -LiteralPath $Path -Force | Where-Object { $_.Name -cne 'backup.json' }).Count) { return }
    [System.IO.File]::Delete((Join-Path $Path 'backup.json'))
    [System.IO.Directory]::Delete($Path)
}

function Test-PrunableBackupSet {
    param([Parameter(Mandatory)][string]$Path)
    try {
        $info = Get-Content -LiteralPath (Join-Path $Path 'backup.json') -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
        return $info.scheme -ceq $BackupScheme -and $info.keep -is [bool] -and -not $info.keep
    }
    catch { return $false }
}

function Remove-OldBackupSets {
    param([Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Current)
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) { return }
    $allowed = if (Test-Path -LiteralPath $Current) { $KeptBackups - 1 } else { $KeptBackups }
    $sets = @(
        Get-ChildItem -LiteralPath $Root -Directory -Force |
            Where-Object {
                $_.Name -cmatch $BackupSetPattern -and $_.FullName -cne $Current -and
                -not (Test-ReparsePoint $_.FullName) -and (Test-PrunableBackupSet $_.FullName)
            } |
            Sort-Object Name -Descending
    )
    foreach ($set in @($sets | Select-Object -Skip $allowed)) {
        try { Remove-Item -LiteralPath $set.FullName -Recurse -Force -ErrorAction Stop }
        catch { Write-Output "Warning: Could not remove the old backup $($set.FullName): $($_.Exception.Message)" }
    }
}

# Move the backups that earlier installers left beside the skills. They are never deleted.
function Move-EarlierBackups {
    param([Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][object[]]$Places)
    $folder = Join-Path $Root 'earlier-installers'
    $moved = 0
    foreach ($place in $Places) {
        if (-not (Test-Path -LiteralPath $place.Root -PathType Container)) { continue }
        foreach ($item in @(Get-ChildItem -LiteralPath $place.Root -Force | Where-Object { $_.Name -cmatch $EarlierBackupPattern })) {
            try {
                if (Test-ReparsePoint $item.FullName) { throw 'it is a reparse point' }
                Move-Payload -Source $item.FullName -Destination (New-BackupSetPath -Root (Join-Path $folder $place.Name) -Name $item.Name)
                $moved++
            }
            catch { Write-Output "Warning: Could not move the earlier backup $($item.FullName): $($_.Exception.Message)" }
        }
    }
    if ($moved) { Write-Output "Moved $moved backups of earlier installers out of the skills folders to $folder" }
}

# True when a command of the user is about to be replaced, not one the kit installed.
function Test-ForeignCommand {
    param([Parameter(Mandatory)][string]$Target, [Parameter(Mandatory)][string]$InstalledCopy)
    if (-not (Test-Path -LiteralPath $Target)) { return $false }
    if (-not (Test-Path -LiteralPath $InstalledCopy)) { return $true }
    return (@(Get-Fingerprint $Target) -join "`n") -cne (@(Get-Fingerprint $InstalledCopy) -join "`n")
}

function Assert-ManifestMatch {
    param(
        [Parameter(Mandatory)][string[]]$Expected,
        [Parameter(Mandatory)][string[]]$Actual,
        [Parameter(Mandatory)][string]$Label
    )
    if (($Expected -join "`n") -cne ($Actual -join "`n")) {
        throw "Payload hash mismatch: $Label"
    }
}

function Remove-SafeTree {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Parent
    )
    if (-not (Test-Path -LiteralPath $Path)) { return }
    Assert-DirectChild -Child $Path -Parent $Parent
    if (Test-ReparsePoint $Path) { throw "Refusing to delete reparse point: $Path" }
    if (Test-Path -LiteralPath $Path -PathType Container) { Assert-PhysicalTree $Path }
    Remove-Item -LiteralPath $Path -Recurse -Force
}

function Get-InstallLockName {
    param([Parameter(Mandatory)][string]$Root)
    $normalizedRoot = (Get-FullPath $Root).TrimEnd(
        [IO.Path]::DirectorySeparatorChar,
        [IO.Path]::AltDirectorySeparatorChar
    ).ToUpperInvariant()
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($normalizedRoot)
        $hash = [BitConverter]::ToString($algorithm.ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
    }
    finally {
        $algorithm.Dispose()
    }
    return "Global\SalyyyMinecraftKitInstall-$hash"
}

function Exit-InstallLocks {
    param([object[]]$Locks)
    for ($index = $Locks.Count - 1; $index -ge 0; $index--) {
        $installLock = $Locks[$index]
        try {
            if ($installLock.Acquired) {
                $installLock.Mutex.ReleaseMutex()
                $installLock.Acquired = $false
            }
        }
        finally {
            $installLock.Mutex.Dispose()
        }
    }
}

function Enter-InstallLocks {
    param([Parameter(Mandatory)][string[]]$Roots)
    $locks = [Collections.Generic.List[object]]::new()
    $orderedRoots = @(
        $Roots |
            ForEach-Object { Get-FullPath $_ } |
            Sort-Object { $_.ToUpperInvariant() } -Unique
    )
    try {
        foreach ($root in $orderedRoots) {
            $mutex = [Threading.Mutex]::new($false, (Get-InstallLockName -Root $root))
            $acquired = $false
            try {
                try {
                    $acquired = $mutex.WaitOne(0)
                }
                catch [Threading.AbandonedMutexException] {
                    $acquired = $true
                }
                if (-not $acquired) {
                    throw "Another MCKit installation is already using root: $root"
                }
                $locks.Add([pscustomobject]@{
                    Root = $root
                    Mutex = $mutex
                    Acquired = $true
                })
                $mutex = $null
            }
            finally {
                if ($null -ne $mutex) { $mutex.Dispose() }
            }
        }
        return $locks.ToArray()
    }
    catch {
        Exit-InstallLocks -Locks $locks.ToArray()
        throw
    }
}

function Get-DomainDefinitions {
    param([Parameter(Mandatory)][string]$Root)
    $catalogPath = Join-Path $Root 'data\minecraft-domain-catalog.json'
    if (-not (Test-Path -LiteralPath $catalogPath -PathType Leaf)) {
        throw "Minecraft domain catalog is missing: $catalogPath"
    }
    $catalog = Get-Content -LiteralPath $catalogPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $domains = @($catalog.domains)
    if ($catalog.schema_version -ne 1 -or $domains.Count -lt 1) {
        throw 'Minecraft domain catalog must contain at least one schema-v1 domain.'
    }
    $definitions = @()
    $seenIds = @{}
    $seenDirectories = @{}
    foreach ($domain in $domains) {
        $id = [string]$domain.id
        $directory = [string]$domain.skill_directory
        $route = [string]$domain.route
        Assert-SafeName -Name $id -Label 'domain'
        Assert-SafeName -Name $directory -Label 'skill directory'
        if ($route -cne "mc:$id" -or $directory -cne "mc-$id") {
            throw "Domain route/directory mismatch for $id"
        }
        if ($seenIds.ContainsKey($id) -or $seenDirectories.ContainsKey($directory)) {
            throw "Duplicate Minecraft domain install name: $id / $directory"
        }
        $seenIds[$id] = $true
        $seenDirectories[$directory] = $true
        $definitions += [pscustomobject]@{ Id = $id; Directory = $directory; Route = $route }
    }
    return @($definitions | Sort-Object Id)
}

function New-InstallRecord {
    param(
        [Parameter(Mandatory)][string]$Client,
        [Parameter(Mandatory)][string]$Kind,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string]$Source,
        [Parameter(Mandatory)][string]$Root,
        [Parameter(Mandatory)][string]$Container,
        [Parameter(Mandatory)][string]$BackupSet
    )
    Assert-SafeName -Name $(if ($Kind -eq 'command') { $Name -replace '\.md$', '' } else { $Name }) -Label 'target'
    $target = Join-Path $Root $Name
    $stage = Join-Path $Container $Name
    $place = "$($Client.ToLowerInvariant())-$(if ($Kind -like 'command*') { 'commands' } else { 'skills' })"
    $backup = Join-Path (Join-Path $BackupSet $place) $Name
    Assert-DirectChild -Child $target -Parent $Root
    Assert-DirectChild -Child $stage -Parent $Container
    return [pscustomobject]@{
        Client = $Client
        Kind = $Kind
        Name = $Name
        Source = (Get-FullPath $Source)
        Root = (Get-FullPath $Root)
        Container = (Get-FullPath $Container)
        Stage = (Get-FullPath $stage)
        Target = (Get-FullPath $target)
        Backup = (Get-FullPath $backup)
        ExpectedManifest = @()
        HadTarget = $false
        HalfRemoved = $false
        Promoted = $false
    }
}

$source = Get-FullPath $SourceRoot
if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) {
    throw "Invalid MCKit source: $source"
}
Assert-NoReparseAncestors $source
Assert-PhysicalTree $source

$codexRoot = $null
$claudeRoot = $null
$commandsRoot = $null
$destinationRoots = @()
if ($InstallCodex) {
    $codexRoot = Get-FullPath $CodexSkillsRoot
    $destinationRoots += $codexRoot
}
if ($InstallClaude) {
    $claudeRoot = Get-FullPath $ClaudeSkillsRoot
    $commandsRoot = Get-FullPath $ClaudeCommandsRoot
    $destinationRoots += $claudeRoot
    $destinationRoots += $commandsRoot
}
for ($first = 0; $first -lt $destinationRoots.Count; $first++) {
    if (Test-PathsOverlap -First $source -Second $destinationRoots[$first]) {
        throw "The canonical source and destination roots must be disjoint: $source; $($destinationRoots[$first])"
    }
    Assert-NoReparseAncestors $destinationRoots[$first]
    for ($second = $first + 1; $second -lt $destinationRoots.Count; $second++) {
        if (Test-PathsOverlap -First $destinationRoots[$first] -Second $destinationRoots[$second]) {
            throw "Install roots must be disjoint physical directories: $($destinationRoots[$first]); $($destinationRoots[$second])"
        }
    }
}

$backupsFolder = Get-FullPath $BackupsRoot
Assert-NoReparseAncestors $backupsFolder
foreach ($root in @($source) + $destinationRoots) {
    if (Test-PathsOverlap -First $root -Second $backupsFolder) {
        throw "Backups must be outside the source, skills and commands folders: $backupsFolder; $root"
    }
}

$domains = @(Get-DomainDefinitions -Root $source)
$wrappersSource = Join-Path $source 'skill-wrappers'
$commandsSource = Join-Path $source 'commands\mc'
$entryCommand = Join-Path $source 'commands\mc.md'
# Releases before the entry command do not have this file.
$hasEntryCommand = Test-Path -LiteralPath $entryCommand -PathType Leaf
Assert-PhysicalTree $wrappersSource
Assert-PhysicalTree $commandsSource
if ($hasEntryCommand) { Assert-PhysicalPayload -Path $entryCommand -Kind 'command' }
foreach ($domain in $domains) {
    $wrapper = Join-Path $wrappersSource $domain.Directory
    $command = Join-Path $commandsSource "$($domain.Id).md"
    Assert-DirectChild -Child $wrapper -Parent $wrappersSource
    Assert-DirectChild -Child $command -Parent $commandsSource
    if (-not (Test-Path -LiteralPath (Join-Path $wrapper 'SKILL.md') -PathType Leaf)) {
        throw "Skill wrapper is missing SKILL.md: $wrapper"
    }
    if (-not (Test-Path -LiteralPath $command -PathType Leaf)) {
        throw "Claude command is missing: $command"
    }
}

$transaction = [guid]::NewGuid().ToString('N')
$previousVersion = 'unknown'
foreach ($root in @($claudeRoot, $codexRoot)) {
    if ($root -and $previousVersion -ceq 'unknown') {
        $previousVersion = Get-InstalledVersion (Join-Path $root $CanonicalSkillName)
    }
}
$backupSet = New-BackupSetPath -Root $backupsFolder -Name "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$previousVersion"
$codexContainer = $null
$claudeContainer = $null
$commandsContainer = $null
$containers = @()
$records = @()
if ($InstallCodex) {
    $codexContainer = Join-Path $codexRoot ".minecraftkit-stage-$transaction"
    Assert-DirectChild -Child $codexContainer -Parent $codexRoot
    $containers += $codexContainer
    $records += New-InstallRecord -Client 'Codex' -Kind 'canonical' -Name $CanonicalSkillName -Source $source -Root $codexRoot -Container $codexContainer -BackupSet $backupSet
}
if ($InstallClaude) {
    $claudeContainer = Join-Path $claudeRoot ".minecraftkit-stage-$transaction"
    $commandsContainer = Join-Path $commandsRoot ".minecraftkit-commands-stage-$transaction"
    Assert-DirectChild -Child $claudeContainer -Parent $claudeRoot
    Assert-DirectChild -Child $commandsContainer -Parent $commandsRoot
    $containers += $claudeContainer
    $containers += $commandsContainer
    $records += New-InstallRecord -Client 'Claude' -Kind 'canonical' -Name $CanonicalSkillName -Source $source -Root $claudeRoot -Container $claudeContainer -BackupSet $backupSet
}
foreach ($domain in $domains) {
    $wrapperSource = Join-Path $wrappersSource $domain.Directory
    if ($InstallCodex) {
        $records += New-InstallRecord -Client 'Codex' -Kind 'wrapper' -Name $domain.Directory -Source $wrapperSource -Root $codexRoot -Container $codexContainer -BackupSet $backupSet
    }
    if ($InstallClaude) {
        $records += New-InstallRecord -Client 'Claude' -Kind 'wrapper' -Name $domain.Directory -Source $wrapperSource -Root $claudeRoot -Container $claudeContainer -BackupSet $backupSet
    }
}
if ($InstallClaude) {
    $records += New-InstallRecord -Client 'Claude' -Kind 'commands' -Name 'mc' -Source $commandsSource -Root $commandsRoot -Container $commandsContainer -BackupSet $backupSet
    if ($hasEntryCommand) {
        $records += New-InstallRecord -Client 'Claude' -Kind 'command' -Name 'mc.md' -Source $entryCommand -Root $commandsRoot -Container $commandsContainer -BackupSet $backupSet
    }
}

$preservedLegacyTargets = @()
if ($InstallCodex) { $preservedLegacyTargets += Join-Path $codexRoot $LegacySkillName }
if ($InstallClaude) { $preservedLegacyTargets += Join-Path $claudeRoot $LegacySkillName }

if ($PlanOnly) {
    $installs = @(
        foreach ($record in $records) {
            [ordered]@{
                client = $record.Client
                kind = $record.Kind
                name = $record.Name
                source = $record.Source
                target = $record.Target
                backup = $record.Backup
            }
        }
    )
    [ordered]@{
        schemaVersion = 1
        target = $Target
        canonicalSkill = $CanonicalSkillName
        installs = $installs
        preservedLegacyTargets = $preservedLegacyTargets
    } | ConvertTo-Json -Depth 5
    return
}

$installLocks = @()
try {
    # A command the user wrote is not the kit's to throw away, so a backup that holds one is never pruned.
    $keepBackup = $false
    foreach ($record in $records | Where-Object { $_.Kind -like 'command*' }) {
        $installedCopy = Join-Path (Join-Path (Join-Path $claudeRoot $CanonicalSkillName) 'commands') $record.Name
        if (Test-ForeignCommand -Target $record.Target -InstalledCopy $installedCopy) { $keepBackup = $true }
    }

    $installLocks = @(Enter-InstallLocks -Roots (@($destinationRoots) + $backupsFolder))
    foreach ($root in $destinationRoots) {
        New-Item -ItemType Directory -Path $root -Force | Out-Null
        Assert-NoReparseAncestors $root
    }
    foreach ($container in $containers) {
        if (Test-Path -LiteralPath $container) {
            throw "Transaction staging path already exists: $container"
        }
    }

    try {
        foreach ($record in $records) {
            $record.ExpectedManifest = @(Get-ContentManifest -Root $record.Source)
            Copy-Payload -Source $record.Source -Destination $record.Stage
            Assert-PhysicalPayload -Path $record.Stage -Kind $record.Kind
            Assert-ManifestMatch -Expected $record.ExpectedManifest -Actual @(Get-ContentManifest -Root $record.Stage) -Label "$($record.Client) $($record.Name) stage"
            if ($record.Kind -eq 'canonical') {
                & $Python -B (Join-Path $record.Stage 'scripts\validate_kit.py') $record.Stage | Out-Host
                if ($LASTEXITCODE -ne 0) { throw "$($record.Client) staged canonical validation failed." }
                $nestedWrappers = Join-Path $record.Stage 'skill-wrappers'
                Assert-DirectChild -Child $nestedWrappers -Parent $record.Stage
                Remove-SafeTree -Path $nestedWrappers -Parent $record.Stage
                if (Test-Path -LiteralPath $nestedWrappers) {
                    throw "$($record.Client) canonical wrapper deduplication failed."
                }
                $record.ExpectedManifest = @(Get-ContentManifest -Root $record.Stage)
            }
        }

        foreach ($record in $records) {
            if (Test-Path -LiteralPath $record.Target) {
                if (Test-ReparsePoint $record.Target) { throw "Existing target is a reparse point: $($record.Target)" }
                if ($record.Kind -ne 'command' -and -not (Test-Path -LiteralPath $record.Target -PathType Container)) {
                    throw "Existing target is not a directory: $($record.Target)"
                }
                Assert-PhysicalPayload -Path $record.Target -Kind $record.Kind
                if (-not (Test-Path -LiteralPath $backupSet)) {
                    New-BackupSet -Path $backupSet -Version $previousVersion -Keep $keepBackup
                }
                try { Move-Payload -Source $record.Target -Destination $record.Backup }
                catch {
                    if ($_.Exception.Data['MckitCopied']) { $record.HadTarget = $true; $record.HalfRemoved = $true }
                    throw
                }
                $record.HadTarget = $true
                if ((Test-Path -LiteralPath $record.Target) -or -not (Test-Payload -Path $record.Backup -Kind $record.Kind)) {
                    throw "Target backup did not complete: $($record.Target)"
                }
            }
        }

        foreach ($record in $records) {
            if (Test-Path -LiteralPath $record.Target) {
                throw "Target appeared during transaction: $($record.Target)"
            }
            Move-Payload -Source $record.Stage -Destination $record.Target
            $record.Promoted = $true
            if (-not (Test-Payload -Path $record.Target -Kind $record.Kind)) {
                throw "Payload promotion did not complete: $($record.Target)"
            }
            Assert-PhysicalPayload -Path $record.Target -Kind $record.Kind
            Assert-ManifestMatch -Expected $record.ExpectedManifest -Actual @(Get-ContentManifest -Root $record.Target) -Label "$($record.Client) $($record.Name) install"
            if ($record.Kind -eq 'canonical') {
                & $Python -B (Join-Path $record.Target 'scripts\query_api.py') ActiveModel --plugin ModelEngine --limit 1 | Out-Host
                if ($LASTEXITCODE -ne 0) { throw "$($record.Client) canonical smoke test failed." }
            }
        }
    }
    catch {
        $installError = $_
        $rollbackErrors = @()
        for ($recordIndex = $records.Count - 1; $recordIndex -ge 0; $recordIndex--) {
            $record = $records[$recordIndex]
            try {
                if ($record.Promoted -and (Test-Path -LiteralPath $record.Target)) {
                    Assert-ManifestMatch -Expected $record.ExpectedManifest -Actual @(Get-ContentManifest -Root $record.Target) -Label "$($record.Client) $($record.Name) rollback ownership"
                    Remove-SafeTree -Path $record.Target -Parent $record.Root
                }
            }
            catch {
                $rollbackErrors += "$($record.Client) $($record.Name) cleanup failed: $($_.Exception.Message)"
            }
            try {
                if ($record.HadTarget -and (Test-Path -LiteralPath $record.Backup)) {
                    if ($record.HalfRemoved -and (Test-Path -LiteralPath $record.Target)) {
                        Remove-Item -LiteralPath $record.Target -Recurse -Force
                    }
                    if (Test-Path -LiteralPath $record.Target) {
                        throw "Cannot restore backup because target exists: $($record.Target)"
                    }
                    Move-Payload -Source $record.Backup -Destination $record.Target
                }
            }
            catch {
                $rollbackErrors += "$($record.Client) $($record.Name) restore failed: $($_.Exception.Message)"
            }
        }
        Remove-EmptyBackupSet $backupSet
        if ($rollbackErrors.Count) {
            $details = $rollbackErrors -join '; '
            throw [InvalidOperationException]::new("Installation failed: $($installError.Exception.Message). Rollback errors: $details", $installError.Exception)
        }
        $PSCmdlet.ThrowTerminatingError($installError)
    }
    finally {
        for ($index = $containers.Count - 1; $index -ge 0; $index--) {
            $container = $containers[$index]
            if (Test-Path -LiteralPath $container) {
                Remove-SafeTree -Path $container -Parent (Split-Path -Parent $container)
            }
        }
    }

    foreach ($record in $records) {
        $backupText = if ($record.HadTarget) { "; backup=$($record.Backup)" } else { '' }
        Write-Output "$($record.Client) $($record.Kind): installed physical copy at $($record.Target)$backupText"
    }
    $places = @()
    if ($InstallCodex) { $places += [pscustomobject]@{ Name = 'codex-skills'; Root = $codexRoot } }
    if ($InstallClaude) {
        $places += [pscustomobject]@{ Name = 'claude-skills'; Root = $claudeRoot }
        $places += [pscustomobject]@{ Name = 'claude-commands'; Root = $commandsRoot }
    }
    Move-EarlierBackups -Root $backupsFolder -Places $places
    Remove-OldBackupSets -Root $backupsFolder -Current $backupSet
    Write-Output "Legacy targets preserved: $($preservedLegacyTargets -join '; ')"
}
finally {
    Exit-InstallLocks -Locks $installLocks
}
