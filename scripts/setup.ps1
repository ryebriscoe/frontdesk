<#
FrontDesk setup for a Windows computer.

Checks every tool the project needs, installs only what is missing,
then lists the steps only you can do (sign-ins and secrets).
Safe to run more than once.

Run from a normal PowerShell window (not "Run as administrator"):
    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1

Options:
    -CheckOnly   Report what is installed. Install nothing.
    -Cloud       Also install Terraform and the AWS CLI (needed from checkpoint B).
#>

param(
    [switch]$CheckOnly,
    [switch]$Cloud
)

# "Continue", not "Stop": in Windows PowerShell 5.1, a tool writing to stderr
# (like 'gh auth status' when signed out) would otherwise end the script.
# Real failures are caught with explicit checks below.
$ErrorActionPreference = "Continue"

function Write-Ok($msg)   { Write-Host "  [OK]      $msg" -ForegroundColor Green }
function Write-Miss($msg) { Write-Host "  [MISSING] $msg" -ForegroundColor Yellow }
function Write-Fix($msg)  { Write-Host "  [ACTION]  $msg" -ForegroundColor Cyan }
function Write-Bad($msg)  { Write-Host "  [PROBLEM] $msg" -ForegroundColor Red }

# Installers add folders to PATH, but this window keeps its old PATH.
# Reload it so newly installed commands are found without reopening the window.
function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user    = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user"
}

# Runs a command and returns its first line of output, or $null if it fails.
function Get-VersionLine([string]$exe, [string[]]$cmdArgs) {
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $null }
    try {
        $out = & $exe @cmdArgs 2>&1 | Select-Object -First 1
        if ($LASTEXITCODE -ne 0) { return $null }
        return "$out".Trim()
    } catch { return $null }
}

# Windows ships a fake "python" that opens the Microsoft Store.
# Only count Python if it really reports a version of 3.12 or newer.
function Test-Python {
    $line = Get-VersionLine "python" @("--version")
    if ($line -match "Python (\d+)\.(\d+)") {
        $major = [int]$Matches[1]; $minor = [int]$Matches[2]
        if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 12)) { return $line }
    }
    return $null
}

function Test-PgAdmin {
    $paths = @(
        "$env:ProgramFiles\pgAdmin 4",
        "$env:LOCALAPPDATA\Programs\pgAdmin 4"
    )
    foreach ($p in $paths) { if (Test-Path $p) { return "pgAdmin 4" } }
    return $null
}

function Install-WithWinget([string]$id) {
    winget install --id $id -e --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget could not install $id (exit code $LASTEXITCODE)" }
}

# Each tool: how to check it, and how to install it if missing.
$tools = @(
    @{ Name = "Git";            Check = { Get-VersionLine "git"    @("--version") }; Id = "Git.Git" },
    @{ Name = "Docker Desktop"; Check = { Get-VersionLine "docker" @("--version") }; Id = "Docker.DockerDesktop" },
    @{ Name = "Node.js (LTS)";  Check = { Get-VersionLine "node"   @("--version") }; Id = "OpenJS.NodeJS.LTS" },
    @{ Name = "Python 3.12+";   Check = { Test-Python };                              Id = "Python.Python.3.12" },
    @{ Name = "GitHub CLI";     Check = { Get-VersionLine "gh"     @("--version") }; Id = "GitHub.cli" },
    @{ Name = "pgAdmin 4";      Check = { Test-PgAdmin };                             Id = "PostgreSQL.pgAdmin" },
    @{ Name = "Claude Code";    Check = { Get-VersionLine "claude" @("--version") }; Id = "Anthropic.ClaudeCode" }
)

if ($Cloud) {
    $tools += @{ Name = "Terraform"; Check = { Get-VersionLine "terraform" @("-version") }; Id = "Hashicorp.Terraform" }
    $tools += @{ Name = "AWS CLI";   Check = { Get-VersionLine "aws"       @("--version") }; Id = "Amazon.AWSCLI" }
}

Write-Host ""
Write-Host "FrontDesk setup" -ForegroundColor White
Write-Host "Computer: $env:COMPUTERNAME"
Write-Host ""

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if ($isAdmin) {
    Write-Bad "This window is running as administrator. It works, but use a normal window for Claude Code later."
    Write-Host ""
}

if (-not $CheckOnly -and -not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Bad "winget is missing. Install 'App Installer' from the Microsoft Store, then run this again."
    exit 1
}

# 1. Tools
Write-Host "1. Tools" -ForegroundColor White
$installed = @()
$failed = @()
foreach ($tool in $tools) {
    $version = & $tool.Check
    if ($version) {
        Write-Ok "$($tool.Name): $version"
        continue
    }
    if ($CheckOnly) {
        Write-Miss "$($tool.Name)"
        $failed += $tool.Name
        continue
    }
    Write-Miss "$($tool.Name). Installing now. Click Yes if Windows asks for permission."
    try {
        if ($tool.Name -eq "Claude Code") {
            # The official installer keeps Claude Code updated on its own.
            Invoke-RestMethod https://claude.ai/install.ps1 -ErrorAction Stop | Invoke-Expression
        } else {
            Install-WithWinget $tool.Id
        }
        Update-SessionPath
        $installed += $tool.Name
        Write-Ok "$($tool.Name) installed"
    } catch {
        Write-Bad "$($tool.Name) did not install: $($_.Exception.Message)"
        $failed += $tool.Name
    }
}
Write-Host ""

# 2. Docker engine
Write-Host "2. Docker engine" -ForegroundColor White
$dockerReady = $false
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker info *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Docker is running"
        $dockerReady = $true
    } else {
        Write-Fix "Open Docker Desktop and wait for 'Engine running' in its bottom-left corner"
    }
} else {
    Write-Fix "Docker is not available yet. Restart the computer if the installer asked, then open Docker Desktop."
}
Write-Host ""

# 3. Git and GitHub
Write-Host "3. Git and GitHub" -ForegroundColor White
$todo = @()
if (Get-Command git -ErrorAction SilentlyContinue) {
    $gitName  = git config --global user.name
    $gitEmail = git config --global user.email
    if ($gitName)  { Write-Ok "git name: $gitName" } else {
        $todo += 'Set your git name:  git config --global user.name "Ariya Briscoe"'
    }
    if ($gitEmail) {
        if ($gitEmail -like "*@users.noreply.github.com") { Write-Ok "git email: private noreply address" }
        else { Write-Fix "git email is $gitEmail. The repo is public, so consider your GitHub noreply address." }
    } else {
        $todo += 'Set your git email to your GitHub noreply address (GitHub > Settings > Emails):  git config --global user.email "ADDRESS"'
    }
}
if (Get-Command gh -ErrorAction SilentlyContinue) {
    gh auth status *> $null
    if ($LASTEXITCODE -eq 0) { Write-Ok "Signed in to GitHub" }
    else { $todo += "Sign in to GitHub:  gh auth login  (GitHub.com > HTTPS > Login with a web browser)" }
}
Write-Host ""

# 4. Project folder
Write-Host "4. Project folder" -ForegroundColor White
$repoRoot = Split-Path -Parent $PSScriptRoot
if (Test-Path (Join-Path $repoRoot "ROADMAP.md")) {
    Write-Ok "Project found at $repoRoot"
    if ($repoRoot -like "*OneDrive*") {
        Write-Fix "This copy is inside OneDrive. Code belongs in C:\Users\ariya\dev\frontdesk, cloned from GitHub."
    }
    $envFile = Join-Path $repoRoot ".env"
    $envExample = Join-Path $repoRoot ".env.example"
    if (Test-Path $envFile) { Write-Ok ".env exists" }
    elseif (Test-Path $envExample) {
        $todo += "Create .env: copy .env.example to .env, then type in your own values. Never paste them into chat."
    } else {
        Write-Ok ".env not needed yet (.env.example arrives in task 1.2)"
    }
} else {
    Write-Fix "Run this script from inside the project folder"
}
Write-Host ""

# 5. Only you can do these
Write-Host "5. Steps only you can do" -ForegroundColor White
if (-not $dockerReady) { $todo += "Open Docker Desktop: accept the terms, skip sign-in, wait for 'Engine running'" }
if (Get-Command claude -ErrorAction SilentlyContinue) {
    $todo += "Sign in to Claude Code the first time you run 'claude' (skip if already signed in)"
}
$todo += "Neon (once, any computer): project 'frontdesk' in AWS US West 2 (Oregon), plus a 'dev' branch"
$todo += "pgAdmin: open it once and set a master password. Add database connections in task 1.2."
if ($Cloud) {
    $todo += "AWS: sign in with 'aws configure sso' when checkpoint B asks. Never paste keys into chat."
}
$i = 1
foreach ($item in $todo) { Write-Host "  $i. $item"; $i++ }
Write-Host ""

# Summary
if ($installed.Count -gt 0) {
    Write-Host "Installed this run: $($installed -join ', ')" -ForegroundColor Green
    Write-Host "Close this window and open a new one so every app sees the new tools." -ForegroundColor Green
}
if ($failed.Count -gt 0) {
    Write-Host "Still missing: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "Done. Run this again any time to check this computer." -ForegroundColor Green
