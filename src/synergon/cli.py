"""Synergon CLI — a federation of machines."""

from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from synergon import __version__
from synergon.config import FederationConfig, MachineSpec, get_local_capabilities
from synergon.executor import execute_task
from synergon.ssh import probe_sync
from synergon.tasks import TaskStore


console = Console()


@click.group()
@click.version_option(__version__, prog_name="synergon")
def main() -> None:
    """Synergon — a federation of machines."""


@main.command()
def info() -> None:
    """Show local machine capabilities."""
    caps = get_local_capabilities()
    table = Table(title="Local Machine", show_header=False, border_style="dim")
    table.add_column("Key", style="bold")
    table.add_column("Value")
    for k, v in caps.items():
        table.add_row(k, str(v))
    console.print(table)


@main.command()
def machines() -> None:
    """List all machines in the federation."""
    config = FederationConfig.load()
    if not config.machines:
        console.print("[dim]No machines configured. Run [bold]synergon add[/bold] to add one.[/dim]")
        return

    table = Table(title=f"Federation: {config.name}", border_style="dim")
    table.add_column("Name", style="bold cyan")
    table.add_column("Host")
    table.add_column("Role", style="dim")
    table.add_column("Tags")
    table.add_column("RAM", justify="right")
    table.add_column("GPU")

    for m in config.machines:
        caps = m.capabilities
        table.add_row(
            m.name,
            f"{m.user}@{m.host}:{m.port}",
            m.role or "-",
            ", ".join(m.tags) if m.tags else "-",
            f"{caps.get('ram_gb', '?')} GB" if caps else "?",
            caps.get("gpu", "?") if caps else "?",
        )

    console.print(table)


@main.command()
@click.argument("name")
@click.argument("host")
@click.option("--user", "-u", default="ghost", help="SSH username")
@click.option("--port", "-p", default=22, type=int, help="SSH port")
@click.option("--key", "-k", help="Path to SSH private key")
@click.option("--role", "-r", default="", help="Machine role (e.g. server, voice, coding)")
@click.option("--tag", "-t", multiple=True, help="Tags for routing")
@click.option("--probe/--no-probe", default=True, help="Probe machine capabilities via SSH")
def add(name: str, host: str, user: str, port: int, key: str | None, role: str, tag: tuple, probe: bool) -> None:
    """Add a machine to the federation."""
    config = FederationConfig.load()

    if config.get_machine(name):
        console.print(f"[red]Machine '{name}' already exists.[/red]")
        raise SystemExit(1)

    machine = MachineSpec(
        name=name,
        host=host,
        user=user,
        port=port,
        ssh_key=key,
        role=role,
        tags=list(tag),
    )

    if probe:
        console.print(f"[dim]Probing {name}...[/dim]")
        caps = probe_sync(machine)
        if caps:
            machine.capabilities = caps
            console.print(f"[green]Connected.[/green] {caps.get('os')} {caps.get('arch')}, "
                          f"{caps.get('ram_gb')} GB RAM, GPU: {caps.get('gpu', 'none')}")
        else:
            console.print("[yellow]Probe failed — machine added without capabilities.[/yellow]")

    config.machines.append(machine)
    config.save()
    console.print(f"[green]Added {name} to federation.[/green]")


@main.command()
@click.argument("name")
def remove(name: str) -> None:
    """Remove a machine from the federation."""
    config = FederationConfig.load()
    machine = config.get_machine(name)
    if not machine:
        console.print(f"[red]Machine '{name}' not found.[/red]")
        raise SystemExit(1)
    config.machines = [m for m in config.machines if m.name != name]
    config.save()
    console.print(f"[green]Removed {name}.[/green]")


@main.command()
@click.argument("command")
@click.option("--to", "target", help="Target machine name (auto-select if omitted)")
@click.option("--type", "task_type", default="", help="Task type for routing (coding, monitoring, backup...)")
@click.option("--timeout", default=30.0, type=float, help="Timeout in seconds")
def send(command: str, target: str | None, task_type: str, timeout: float) -> None:
    """Send a command to a machine."""
    config = FederationConfig.load()
    store = TaskStore()

    try:
        result = execute_task(
            config, store, command, target=target, task_type=task_type, timeout=timeout,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise SystemExit(1)
    except Exception as exc:
        console.print(f"[red]Execution failed: {exc}[/red]")
        raise SystemExit(1)

    header_style = "green" if result.ok else "red"
    console.print(f"[{header_style}][{result.machine}] exit={result.exit_code}[/{header_style}]")
    if result.stdout.strip():
        console.print(result.stdout.strip())
    if result.stderr.strip():
        console.print(f"[dim]{result.stderr.strip()}[/dim]")

    store.close()


@main.command()
@click.option("--limit", "-n", default=20, type=int, help="Number of tasks to show")
def history(limit: int) -> None:
    """Show recent task history."""
    store = TaskStore()
    tasks = store.list_recent(limit)

    if not tasks:
        console.print("[dim]No tasks yet.[/dim]")
        return

    table = Table(title="Task History", border_style="dim")
    table.add_column("ID", style="dim")
    table.add_column("Target", style="cyan")
    table.add_column("Command")
    table.add_column("Status")
    table.add_column("Exit")
    table.add_column("Time", style="dim")

    status_colors = {
        "done": "green",
        "failed": "red",
        "running": "yellow",
        "pending": "dim",
    }

    for t in tasks:
        color = status_colors.get(t.status.value, "white")
        table.add_row(
            t.id,
            t.target,
            t.command[:50] + ("..." if len(t.command) > 50 else ""),
            f"[{color}]{t.status.value}[/{color}]",
            str(t.exit_code) if t.exit_code is not None else "-",
            t.created_at[:19] if t.created_at else "",
        )

    console.print(table)
    store.close()


@main.command()
@click.argument("name")
def ping(name: str) -> None:
    """Probe a machine and update its capabilities."""
    config = FederationConfig.load()
    machine = config.get_machine(name)
    if not machine:
        console.print(f"[red]Machine '{name}' not found.[/red]")
        raise SystemExit(1)

    console.print(f"[dim]Probing {name}...[/dim]")
    caps = probe_sync(machine)
    if caps:
        machine.capabilities = caps
        config.save()
        console.print(f"[green]OK[/green] — {caps.get('os')} {caps.get('arch')}, "
                      f"{caps.get('ram_gb')} GB RAM, GPU: {caps.get('gpu', 'none')}, "
                      f"disk free: {caps.get('disk_free_gb')} GB")
    else:
        console.print(f"[red]Failed to reach {name}[/red]")
        raise SystemExit(1)


@main.command()
def status() -> None:
    """Quick federation health check — ping all machines."""
    config = FederationConfig.load()
    if not config.machines:
        console.print("[dim]No machines configured.[/dim]")
        return

    table = Table(title="Federation Status", border_style="dim")
    table.add_column("Machine", style="bold cyan")
    table.add_column("Status")
    table.add_column("OS")
    table.add_column("RAM", justify="right")
    table.add_column("Disk Free", justify="right")

    for m in config.machines:
        console.print(f"[dim]Pinging {m.name}...[/dim]", end=" ")
        caps = probe_sync(m)
        if caps:
            m.capabilities = caps
            table.add_row(
                m.name,
                "[green]online[/green]",
                f"{caps.get('os', '?')} {caps.get('arch', '?')}",
                f"{caps.get('ram_gb', '?')} GB",
                f"{caps.get('disk_free_gb', '?')} GB",
            )
            console.print("[green]ok[/green]")
        else:
            table.add_row(m.name, "[red]offline[/red]", "-", "-", "-")
            console.print("[red]unreachable[/red]")

    config.save()
    console.print(table)
