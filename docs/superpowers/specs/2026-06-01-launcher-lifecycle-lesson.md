# Launcher Lifecycle Lesson

## Failed assumption

Providing `start-servers.cmd` alone was not enough for a paid-service local operator flow. Relying on Ctrl+C, terminal close, or manual port cleanup left users stuck when prior dev servers kept occupying ports.

## New invariant

The user-facing launcher must be one root-level button: `start-servers.cmd`. It opens a visible terminal, starts the stack, and `Ctrl+C` in that same window stops the stack. If an old PathFinder dev stack is still occupying the ports, the same start button cleans it up before starting again.

## Regression check

Before closing launcher work, run:

```powershell
.\start-servers.cmd
# Press Ctrl+C in the launcher window.
.\start-servers.cmd
```

For non-interactive checks, launch `scripts\start-dev.ps1` in a child PowerShell process, send a console stop or call the internal cleanup helper, then verify that ports `5173`, `8080`, and `8001` are free before starting again.
