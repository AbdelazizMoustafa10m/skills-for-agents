<#
.SYNOPSIS
  Consult OpenAI Codex headlessly and return only its answer.

.DESCRIPTION
  Wrapper around `codex exec`. Requests a read-only shell sandbox;
  external tools retain their own permissions. It feeds the prompt via stdin so no
  shell quoting can break it, captures Codex's final message cleanly, and prints
  the Codex session id so the caller can resume the same session for an iterative
  review loop.

  Prints to stdout:
    <Codex's final answer>
    __CODEX_SESSION__:<session-id>      (last line; id is empty if it could not be parsed)

  Exit status:
    0  completed turn with a non-empty answer (a missing or mismatched session id
       is reported on stderr; the answer is still printed)
    2  usage error (missing file or directory)
    3  codex exited 0 but the turn did not complete or no answer was captured
    *  any other nonzero status is codex's own exit status
  Every failure prints codex's stderr and any error events on the error stream.

.PARAMETER Prompt        Instruction text for Codex (alternative to -PromptFile).
.PARAMETER PromptFile    File containing the instruction text.
.PARAMETER Context       Extra context (diff/plan/code) appended for Codex to judge.
.PARAMETER ContextFile   File containing that context.
.PARAMETER Cd            Working directory Codex should read from. Default: current dir.
.PARAMETER Effort        Reasoning effort: low|medium|high|xhigh|max|ultra. Default: max.
.PARAMETER Model         Codex model. Default: gpt-6-astra.
.PARAMETER ResumeId      Resume an existing Codex session (for iterative review).
#>
[CmdletBinding()]
param(
    [string]$Prompt,
    [string]$PromptFile,
    [string]$Context,
    [string]$ContextFile,
    [string]$Cd = (Get-Location).Path,
    # Canonical defaults; SKILL.md / references only describe them. max is the
    # deepest single-agent effort; ultra adds subagent delegation and is opt-in.
    [ValidateSet('low','medium','high','xhigh','max','ultra')]
    [string]$Effort = 'max',
    [string]$Model = 'gpt-6-astra',
    [string]$ResumeId
)

$ErrorActionPreference = 'Stop'

# UTF-8 on both sides of the native pipeline. Windows PowerShell 5.1 defaults to
# ANSI file reads and an ASCII stdin pipe, which turns non-ASCII text into "??".
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

# --- Resolve prompt + context into one stdin payload (no argv quoting risk) ---
if ($PromptFile) {
    if (-not (Test-Path -LiteralPath $PromptFile -PathType Leaf)) { [Console]::Error.WriteLine("PromptFile not found: $PromptFile"); exit 2 }
    $Prompt = Get-Content -Raw -LiteralPath $PromptFile -Encoding UTF8
}
if (-not $Prompt) { [Console]::Error.WriteLine("Provide -Prompt or -PromptFile."); exit 2 }

if ($ContextFile) {
    if (-not (Test-Path -LiteralPath $ContextFile -PathType Leaf)) { [Console]::Error.WriteLine("ContextFile not found: $ContextFile"); exit 2 }
    $Context = Get-Content -Raw -LiteralPath $ContextFile -Encoding UTF8
}
if (-not (Test-Path -LiteralPath $Cd -PathType Container)) { [Console]::Error.WriteLine("Working directory not found: $Cd"); exit 2 }
$Cd = (Resolve-Path -LiteralPath $Cd).ProviderPath

$payload = $Prompt
if ($Context) {
    $payload = $Prompt + "`n`n--- CONTEXT (plan / diff / code to evaluate) ---`n" + $Context
}

# --- Temp files: removed on every exit path ------------------------------------
$outFile = [System.IO.Path]::GetTempFileName()
$errFile = [System.IO.Path]::GetTempFileName()
function Remove-TempFiles {
    foreach ($f in @($outFile, $errFile)) {
        if ($f) { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }
    }
}
function Exit-Wrapper([int]$Code) {
    Remove-TempFiles
    exit $Code
}
# Any unexpected terminating error still removes the temp files before stopping.
# (A trap covers its whole scope, so it must not depend on later definitions.)
trap {
    foreach ($f in @($outFile, $errFile)) {
        if ($f) { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }
    }
    break
}

# --- Build the codex exec argument list -------------------------------------
# On resume, -s/-C are accepted only BEFORE the `resume` subcommand (after it
# they are rejected) and re-apply the sandbox mode and working root to the
# resumed thread (verified on codex-cli 0.153.4).
if ($ResumeId) {
    $cliArgs = @('exec', '-s', 'read-only', '-C', $Cd, 'resume', $ResumeId, '--json', '--skip-git-repo-check')
} else {
    $cliArgs = @('exec', '--json', '-s', 'read-only', '--skip-git-repo-check', '-C', $Cd)
}
$cliArgs += @('-c', "model_reasoning_effort=$Effort", '-o', $outFile)
if ($Model) { $cliArgs += @('-m', $Model) }
$cliArgs += '-'   # read the prompt from stdin

# --- Invoke ------------------------------------------------------------------
# Native stderr (MCP startup noise, progress) must not abort the script: Windows
# PowerShell 5.1 turns it into terminating errors while the preference is 'Stop'.
$prevEap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
try {
    $stdout = $payload | & codex @cliArgs 2>$errFile
    $exit = $LASTEXITCODE
} catch {
    # e.g. codex not found on PATH
    Add-Content -LiteralPath $errFile -Value $_.Exception.Message -Encoding UTF8
    $stdout = $null
    $exit = 127
}
$ErrorActionPreference = $prevEap
if ($null -eq $exit) { $exit = 127 }
# Empty stdout must not throw before the checks below run.
$stdoutText = if ($null -eq $stdout) { '' } else { @($stdout) -join "`n" }

# --- Parse the JSONL event stream line by line --------------------------------
# Lines that are not JSON objects (warnings, progress) are skipped.
$session = ''
$jsonMessage = $null
$turnDone = $false
$errorEvents = @()
foreach ($line in ($stdoutText -split "`r?`n")) {
    if (-not $line.Trim()) { continue }
    try { $ev = $line | ConvertFrom-Json -ErrorAction Stop } catch { continue }
    if ($null -eq $ev -or $ev -isnot [System.Management.Automation.PSCustomObject]) { continue }
    if ($ev.type -eq 'turn.completed') { $turnDone = $true }
    if ($ev.type -eq 'thread.started' -and -not $session) {
        if ($ev.thread_id)     { $session = [string]$ev.thread_id }
        elseif ($ev.thread.id) { $session = [string]$ev.thread.id }
    }
    if ($ev.type -eq 'item.completed' -and
        ($ev.item.type -eq 'agent_message' -or $ev.item.item_type -eq 'agent_message')) {
        if ($ev.item.text -is [string] -and $ev.item.text)             { $jsonMessage = $ev.item.text }
        elseif ($ev.item.content -is [string] -and $ev.item.content)   { $jsonMessage = $ev.item.content }
    }
    if ($ev.type -eq 'error' -and $ev.message)                { $errorEvents += [string]$ev.message }
    if ($ev.type -eq 'turn.failed' -and $ev.error.message)    { $errorEvents += [string]$ev.error.message }
}

# Diagnostics for every wrapper-reported failure: codex stderr + error events.
function Get-Diagnostics {
    $text = ''
    if ($errorEvents.Count -gt 0) { $text += "codex error events:`n" + ($errorEvents -join "`n") + "`n" }
    $errText = Get-Content -Raw -LiteralPath $errFile -Encoding UTF8 -ErrorAction SilentlyContinue
    if ($errText -and $errText.Trim()) { $text += "codex stderr:`n" + $errText.TrimEnd() }
    else { $text += 'codex stderr: (empty)' }
    return $text
}

if ($exit -ne 0) {
    [Console]::Error.WriteLine("codex exec failed (exit $exit).`n" + (Get-Diagnostics))
    Exit-Wrapper $exit
}

# --- Resolve the final message ----------------------------------------------
$message = $null
if (Test-Path -LiteralPath $outFile) {
    $captured = Get-Content -Raw -LiteralPath $outFile -Encoding UTF8
    if ($null -ne $captured -and $captured.Trim()) { $message = $captured.TrimEnd() }
}
if (-not $message -and $jsonMessage -and $jsonMessage.Trim()) { $message = $jsonMessage }   # resume path, or -o empty

# A zero exit without turn.completed is not a finished turn; refuse to pass it off.
if (-not $turnDone) {
    $msg = "codex exec exited 0 without a turn.completed event; treat this run as failed.`n" + (Get-Diagnostics)
    if ($message) { $msg += "`nCaptured text (not a completed answer):`n" + $message }
    [Console]::Error.WriteLine($msg)
    Exit-Wrapper 3
}
if (-not $message) {
    [Console]::Error.WriteLine("codex exec completed but no final answer was captured.`n" + (Get-Diagnostics) + "`nraw event stream:`n" + $stdoutText)
    Exit-Wrapper 3
}

if (-not $session) {
    [Console]::Error.WriteLine('warning: no session id found in the codex event stream; this answer is complete but the session cannot be resumed.')
} elseif ($ResumeId -and $session -ne $ResumeId) {
    [Console]::Error.WriteLine("warning: resumed session $ResumeId but codex reported session $session; do not rely on prior context.")
}

# --- Emit --------------------------------------------------------------------
Write-Output $message
Write-Output "__CODEX_SESSION__:$session"
Exit-Wrapper 0
