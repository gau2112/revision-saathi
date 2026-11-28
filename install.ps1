# Copy the skill and agent into the Claude Code user folders (run after pulling changes).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$cfg = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude-account2' }
New-Item -ItemType Directory -Force "$cfg\skills\revision-saathi", "$cfg\agents" | Out-Null
Copy-Item "$root\skill\SKILL.md" "$cfg\skills\revision-saathi\SKILL.md" -Force
Copy-Item "$root\agents\revision-writer.md" "$cfg\agents\revision-writer.md" -Force
Write-Host "Installed revision-saathi skill and revision-writer agent into $cfg"
