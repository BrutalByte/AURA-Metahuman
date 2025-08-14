# AURA Antivirus Exclusions Setup Script (PowerShell)
# This script adds necessary exclusions to Windows Defender for AURA development
# Run as Administrator for best results

param(
    [switch]$Verify,
    [switch]$Remove,
    [switch]$Quiet
)

# Colors for output
$Green = "Green"
$Red = "Red"
$Yellow = "Yellow"
$Cyan = "Cyan"

function Write-ColorOutput {
    param([string]$Message, [string]$Color = "White")
    if (-not $Quiet) {
        Write-Host $Message -ForegroundColor $Color
    }
}

function Test-Administrator {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Add-DefenderExclusion {
    param(
        [string]$Path,
        [string]$Type = "Path",
        [string]$Description
    )
    
    try {
        switch ($Type) {
            "Path" { Add-MpPreference -ExclusionPath $Path -ErrorAction Stop }
            "Process" { Add-MpPreference -ExclusionProcess $Path -ErrorAction Stop }
            "Extension" { Add-MpPreference -ExclusionExtension $Path -ErrorAction Stop }
        }
        Write-ColorOutput "✓ $Description" $Green
        return $true
    }
    catch {
        Write-ColorOutput "✗ Failed to add $Description`: $($_.Exception.Message)" $Red
        return $false
    }
}

function Remove-DefenderExclusion {
    param(
        [string]$Path,
        [string]$Type = "Path",
        [string]$Description
    )
    
    try {
        switch ($Type) {
            "Path" { Remove-MpPreference -ExclusionPath $Path -ErrorAction Stop }
            "Process" { Remove-MpPreference -ExclusionProcess $Path -ErrorAction Stop }
            "Extension" { Remove-MpPreference -ExclusionExtension $Path -ErrorAction Stop }
        }
        Write-ColorOutput "✓ Removed $Description" $Green
        return $true
    }
    catch {
        Write-ColorOutput "✗ Failed to remove $Description`: $($_.Exception.Message)" $Red
        return $false
    }
}

function Show-CurrentExclusions {
    Write-ColorOutput "`n========================================" $Cyan
    Write-ColorOutput "Current Windows Defender Exclusions" $Cyan
    Write-ColorOutput "========================================" $Cyan
    
    $preferences = Get-MpPreference
    
    Write-ColorOutput "`nExcluded Paths:" $Yellow
    $preferences.ExclusionPath | ForEach-Object { Write-ColorOutput "  $_" }
    
    Write-ColorOutput "`nExcluded Processes:" $Yellow
    $preferences.ExclusionProcess | ForEach-Object { Write-ColorOutput "  $_" }
    
    Write-ColorOutput "`nExcluded Extensions:" $Yellow
    $preferences.ExclusionExtension | ForEach-Object { Write-ColorOutput "  $_" }
}

# Main script
Write-ColorOutput "========================================" $Cyan
Write-ColorOutput "AURA Antivirus Exclusions Setup" $Cyan
Write-ColorOutput "========================================" $Cyan

# Check if running as administrator
if (-not (Test-Administrator)) {
    Write-ColorOutput "WARNING: Not running as Administrator" $Yellow
    Write-ColorOutput "Some exclusions may not be added properly" $Yellow
    Write-ColorOutput "Please run this script as Administrator for best results`n" $Yellow
}

# Get project directory
$ProjectDir = Split-Path -Parent $PSScriptRoot
Write-ColorOutput "Project Directory: $ProjectDir`n"

if ($Verify) {
    Show-CurrentExclusions
    exit 0
}

# Define exclusions
$PathExclusions = @(
    @{ Path = $ProjectDir; Description = "AURA project directory" }
    @{ Path = "C:\Program Files\nodejs"; Description = "Node.js installation" }
    @{ Path = "$env:APPDATA\npm"; Description = "npm global packages" }
    @{ Path = "$env:LOCALAPPDATA\npm-cache"; Description = "npm cache" }
    @{ Path = "C:\Python*"; Description = "Python installations" }
    @{ Path = "$env:LOCALAPPDATA\Programs\Python"; Description = "Python user installation" }
    @{ Path = "$ProjectDir\.venv_aura"; Description = "AURA virtual environment" }
    @{ Path = "C:\Program Files\Docker"; Description = "Docker installation" }
    @{ Path = "C:\ProgramData\Docker"; Description = "Docker data" }
    @{ Path = "$env:USERPROFILE\.docker"; Description = "Docker user data" }
    @{ Path = "$env:USERPROFILE\.vscode"; Description = "VS Code settings" }
    @{ Path = "$env:USERPROFILE\.cursor"; Description = "Cursor IDE settings" }
)

$ProcessExclusions = @(
    @{ Path = "node.exe"; Description = "Node.js process" }
    @{ Path = "npm.exe"; Description = "npm process" }
    @{ Path = "python.exe"; Description = "Python process" }
    @{ Path = "docker.exe"; Description = "Docker process" }
    @{ Path = "code.exe"; Description = "VS Code process" }
    @{ Path = "cursor.exe"; Description = "Cursor IDE process" }
)

$ExtensionExclusions = @(
    @{ Path = ".js"; Description = "JavaScript files" }
    @{ Path = ".ts"; Description = "TypeScript files" }
    @{ Path = ".tsx"; Description = "TypeScript React files" }
    @{ Path = ".jsx"; Description = "JavaScript React files" }
    @{ Path = ".py"; Description = "Python files" }
    @{ Path = ".json"; Description = "JSON files" }
    @{ Path = ".yaml"; Description = "YAML files" }
    @{ Path = ".yml"; Description = "YAML files" }
    @{ Path = ".lock"; Description = "Lock files" }
    @{ Path = ".log"; Description = "Log files" }
    @{ Path = ".cache"; Description = "Cache files" }
)

if ($Remove) {
    Write-ColorOutput "Removing Windows Defender exclusions...`n" $Yellow
    
    Write-ColorOutput "Removing path exclusions..." $Yellow
    $PathExclusions | ForEach-Object { Remove-DefenderExclusion -Path $_.Path -Type "Path" -Description $_.Description }
    
    Write-ColorOutput "`nRemoving process exclusions..." $Yellow
    $ProcessExclusions | ForEach-Object { Remove-DefenderExclusion -Path $_.Path -Type "Process" -Description $_.Description }
    
    Write-ColorOutput "`nRemoving extension exclusions..." $Yellow
    $ExtensionExclusions | ForEach-Object { Remove-DefenderExclusion -Path $_.Path -Type "Extension" -Description $_.Description }
}
else {
    Write-ColorOutput "Adding Windows Defender exclusions...`n" $Yellow
    
    Write-ColorOutput "Adding path exclusions..." $Yellow
    $PathExclusions | ForEach-Object { Add-DefenderExclusion -Path $_.Path -Type "Path" -Description $_.Description }
    
    Write-ColorOutput "`nAdding process exclusions..." $Yellow
    $ProcessExclusions | ForEach-Object { Add-DefenderExclusion -Path $_.Path -Type "Process" -Description $_.Description }
    
    Write-ColorOutput "`nAdding extension exclusions..." $Yellow
    $ExtensionExclusions | ForEach-Object { Add-DefenderExclusion -Path $_.Path -Type "Extension" -Description $_.Description }
}

Write-ColorOutput "`n========================================" $Cyan
Write-ColorOutput "Setup Complete!" $Cyan
Write-ColorOutput "========================================" $Cyan

if (-not $Remove) {
    Write-ColorOutput "`nThe following exclusions have been added to Windows Defender:" $Green
    Write-ColorOutput "- AURA project directory and development tools" $Green
    Write-ColorOutput "- Node.js, Python, and Docker installations" $Green
    Write-ColorOutput "- Development processes and file extensions" $Green
    Write-ColorOutput "`nYou can now run AURA development commands without antivirus interference." $Green
}

Write-ColorOutput "`nUseful commands:" $Cyan
Write-ColorOutput "  Verify exclusions: .\setup_antivirus_exclusions.ps1 -Verify" $Cyan
Write-ColorOutput "  Remove exclusions: .\setup_antivirus_exclusions.ps1 -Remove" $Cyan
Write-ColorOutput "  Quiet mode: .\setup_antivirus_exclusions.ps1 -Quiet" $Cyan

Write-ColorOutput "`nFor other antivirus software, refer to docs/ANTIVIRUS_EXCLUSIONS.md" $Yellow