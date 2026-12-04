# YGOMath phone setup (run once, as administrator: python tools\phone_setup.py shows how).
# 1. Tailscale's own https front door for the phone: https://<this PC>.<tailnet>.ts.net:5481/ -> YGOMath on 127.0.0.1:5481.
#    Only your own Tailscale devices can open it; the PIN still guards YGOMath. Administrator is needed because another
#    project on this PC already shares a folder through Tailscale, and then Windows lets only an admin change the list.
# 2. Removes the old "YGOMath phone page" firewall rules (the old plain-http phone page); they are not needed any more.
$ErrorActionPreference = 'Continue'
$ts = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
if (-not (Test-Path $ts)) { Write-Host 'Tailscale is not installed on this PC.'; Start-Sleep -Seconds 10; exit 1 }
& $ts serve --bg --https=5481 http://127.0.0.1:5481
$ok = $LASTEXITCODE -eq 0
Remove-NetFirewallRule -DisplayName 'YGOMath phone page' -ErrorAction SilentlyContinue
Write-Host ''
if ($ok) { Write-Host 'YGOMath phone setup: done.' } else { Write-Host 'YGOMath phone setup: Tailscale said no (see above).' }
Write-Host 'This window closes in 10 seconds.'
Start-Sleep -Seconds 10
