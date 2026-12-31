# Enable or disable J.A.R.V.I.S. auto-start on Windows login (always-ready wake word).
param(
    [switch]$Disable
)

$startupDir = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startupDir "JARVIS_AI_OS.lnk"

if ($Disable) {
    if (Test-Path $shortcutPath) {
        Remove-Item $shortcutPath -Force
        Write-Host "J.A.R.V.I.S. Windows auto-start disabled."
    } else {
        Write-Host "J.A.R.V.I.S. auto-start shortcut was not installed."
    }
    exit 0
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$runScript = Join-Path $repoRoot "run.ps1"
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($shortcutPath)
$lnk.TargetPath = "powershell.exe"
$lnk.Arguments = "-ExecutionPolicy Bypass -WindowStyle Minimized -File `"$runScript`""
$lnk.WorkingDirectory = $repoRoot
$lnk.Description = "Start J.A.R.V.I.S. hands-free assistant on login"
$lnk.Save()

Write-Host "J.A.R.V.I.S. auto-start enabled at: $shortcutPath"
