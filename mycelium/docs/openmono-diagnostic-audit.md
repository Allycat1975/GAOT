# OpenMono diagnostic audit

Run the read-only diagnostic from the workspace root in PowerShell:

```powershell
.\scripts\diagnose-openmono.ps1
```

If PowerShell blocks local scripts, invoke it for this process only:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\diagnose-openmono.ps1
```

The script checks the workspace, WSL Ubuntu state, Docker Engine availability, the configured local/private Ollama worker addresses, ACP ports `7476`–`7478`, VS Code workspace/user settings, and the `.openmono` runtime lock area. It never prints response bodies, API keys, bearer credentials, or URL query secrets. It exits `0` when there are no failures and `1` when one or more required checks fail; warnings (for example, a lock that has not yet been created) do not change the exit code.

To test a different ACP port or worker endpoint without editing the script:

```powershell
.\scripts\diagnose-openmono.ps1 -AcpPorts 7475 -OllamaUris http://127.0.0.1:11434,http://172.17.32.1:11435
```

This audit intentionally does not start, stop, install, delete, or reconfigure any service. Use the first failing check as the next repair target, then rerun the audit. The three ACP ports are expected when using the three-worker launcher; a single ACP launch may report the other ports as failures.

The supervised ACP launcher is:

```bash
bash scripts/start-openmono-acp.sh
```

Start Ollama in an Administrator PowerShell window with the repository helper:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-ollama-openmono.ps1
```

It binds ACP to localhost `7476`, uses `deepseek-v4-flash:cloud`, mounts this
workspace, and restarts the container if it exits.

Use this single-worker launcher or the three-worker launcher below, not both at
the same time, because the planner and single worker share port `7476`.

The launcher uses the WSL relay by default, so the following direct-firewall
rule is optional. It is useful if you want Docker/WSL to call Ollama directly:

```powershell
New-NetFirewallRule -DisplayName 'Ollama WSL Docker OpenMono 11435' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress 172.17.32.1 -LocalPort 11435 -RemoteAddress @('172.17.0.0/16','172.18.0.0/16','172.19.0.0/16') -Profile Any
```

If WSL still times out after that rule, add the WSL adapter explicitly:

```powershell
New-NetFirewallRule -DisplayName 'Ollama WSL Adapter OpenMono 11435' -Direction Inbound -Action Allow -Protocol TCP -InterfaceAlias 'vEthernet (WSL)' -LocalPort 11435 -RemoteAddress @('172.17.0.0/16','172.18.0.0/16','172.19.0.0/16') -Profile Any
```

On Windows 10, Hyper-V firewall cmdlets are unavailable; use this equivalent
Administrator command instead:

```powershell
netsh advfirewall firewall add rule name="OpenMono Ollama WSL 11435" dir=in action=allow protocol=TCP localip=172.17.32.1 localport=11435 remoteip=172.17.0.0/16,172.18.0.0/16,172.19.0.0/16 profile=any
```

For the requested three-worker topology (planner, builder, critic), run:

```bash
bash scripts/start-openmono-workers.sh
```

The workers use localhost ACP ports `7476`, `7477`, and `7478`, separate runtime
state directories, the same governed workspace, and Docker's `unless-stopped`
restart policy. Both launchers automatically start a WSL-to-Windows Ollama
relay on the private Docker bridge (`172.18.0.1:11436`) and perform a preflight
reachability/model check, so they do not depend on inbound Windows firewall
access to the Ollama port. The relay keeps model discovery local and forwards
`/v1/chat/completions` to authenticated Ollama Cloud, which avoids a blocked
outbound socket in the local Ollama process.

## Automatic session startup

The `OpenMono Genesis ACP` Windows logon task runs
`scripts/start-openmono-session.ps1`. It starts Ollama on `172.17.32.1:11435`,
keeps the Ubuntu WSL runtime alive, and launches the ACP agent registered to
`C:\Users\Laurien\Downloads\genesis_holdings` on port `7476`. This prevents WSL
auto-shutdown from making the agent disappear between VS Code sessions. The
wrapper is single-instance, waits for the Docker bridge and relay, and refreshes
the workspace `agent.lock` while the agent is live so VS Code discovery remains
available after startup races or Docker restarts.
