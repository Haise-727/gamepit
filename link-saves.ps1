# Run once on Windows. Each game's save folder becomes a junction to the folder
# beside this script, so Windows and Linux read and write the same files.
# Nothing is deleted: the old folder is kept as <name>.before-sync.
$ErrorActionPreference = 'Stop'
$store = $PSScriptRoot
$roots = @{
    AppData         = [Environment]::GetFolderPath('ApplicationData')
    LocalAppData    = [Environment]::GetFolderPath('LocalApplicationData')
    LocalLow        = Join-Path $env:USERPROFILE 'AppData\LocalLow'
    Documents       = [Environment]::GetFolderPath('MyDocuments')
    SavedGames      = Join-Path $env:USERPROFILE 'Saved Games'
    PublicDocuments = [Environment]::GetFolderPath('CommonDocuments')
}

foreach ($entry in (Get-Content (Join-Path $store 'saves.json') -Raw | ConvertFrom-Json)) {
    $local = Join-Path $roots[$entry.root] $entry.rel
    $shared = Join-Path $store $entry.shared
    try {
        New-Item -ItemType Directory -Force -Path $shared | Out-Null
        $item = Get-Item -LiteralPath $local -Force -ErrorAction SilentlyContinue
        if ($item -and $item.LinkType) {
            Write-Host "$($entry.game): already linked"
            continue
        }
        if ($item) {
            # Copy first (newer files win), then move the original out of the way.
            robocopy $local $shared /E /XO /R:1 /W:1 | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "copy failed (robocopy $LASTEXITCODE)" }
            $kept = "$local.before-sync"
            if (Test-Path -LiteralPath $kept) { $kept = "$kept-$(Get-Date -Format yyyyMMddHHmmss)" }
            Rename-Item -LiteralPath $local -NewName (Split-Path $kept -Leaf)
        } else {
            New-Item -ItemType Directory -Force -Path (Split-Path $local) | Out-Null
        }
        New-Item -ItemType Junction -Path $local -Target $shared | Out-Null
        Write-Host "$($entry.game): linked $local"
    } catch {
        Write-Host "$($entry.game): NOT linked, $($_.Exception.Message)" -ForegroundColor Red
    }
}
