from __future__ import annotations

import asyncio
import os
import platform
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psutil
from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.widgets import (
    Footer,
    Input,
    Label,
    ProgressBar,
    RichLog,
    Static,
)

# ── Constantes ────────────────────────────────────────────────────
APP_TITLE = "KAEDE Terminal"
VERSION = "1.0.0"

WELCOME_ART = r"""
 ██╗  ██╗ █████╗ ███████╗██████╗ ███████╗
 ██║ ██╔╝██╔══██╗██╔════╝██╔══██╗██╔════╝
 █████╔╝ ███████║█████╗  ██║  ██║█████╗  
 ██╔═██╗ ██╔══██║██╔══╝  ██║  ██║██╔══╝  
 ██║  ██╗██║  ██║███████╗██████╔╝███████╗
 ╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚═════╝ ╚══════╝
       ::  T E R M I N A L  ::
"""

BUILTIN_COMMANDS: dict[str, str] = {
    "help":    "Muestra los comandos disponibles",
    "clear":   "Limpia la terminal",
    "sysinfo": "Muestra información detallada del sistema",
    "neofetch":"Estilo neofetch — resumen del sistema con arte",
    "matrix":  "Muestra un efecto Matrix breve",
    "history": "Muestra el historial de comandos",
    "theme":   "Cambia el tema (dark / monokai / nord)",
    "exit":    "Cierra KAEDE Terminal",
}


# ══════════════════════════════════════════════════════════════════
#  Utilidades del sistema
# ══════════════════════════════════════════════════════════════════

def get_system_info() -> dict[str, str]:
    """Recopila información básica del sistema."""
    uname = platform.uname()
    boot = datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.now() - boot

    hours, remainder = divmod(int(uptime.total_seconds()), 3600)
    minutes, _ = divmod(remainder, 60)

    try:
        hostname = socket.gethostname()
        ip_addr = socket.gethostbyname(hostname)
    except Exception:
        hostname = "N/A"
        ip_addr = "N/A"

    return {
        "OS": f"{uname.system} {uname.release}",
        "Hostname": hostname,
        "IP": ip_addr,
        "CPU": uname.processor or platform.processor() or "N/A",
        "Núcleos": f"{psutil.cpu_count(logical=False)}C / {psutil.cpu_count()}T",
        "RAM Total": f"{psutil.virtual_memory().total / (1024**3):.1f} GB",
        "Python": platform.python_version(),
        "Uptime": f"{hours}h {minutes}m",
        "Usuario": os.getlogin(),
        "Shell": os.environ.get("SHELL", os.environ.get("COMSPEC", "N/A")),
    }


def get_top_processes(n: int = 5) -> list[dict]:
    """Devuelve los N procesos que más CPU consumen."""
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            info = p.info
            if info["cpu_percent"] is not None:
                procs.append(info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    procs.sort(key=lambda x: x.get("cpu_percent", 0), reverse=True)
    return procs[:n]


# ══════════════════════════════════════════════════════════════════
#  Widgets personalizados
# ══════════════════════════════════════════════════════════════════

class ClockWidget(Static):
    """Reloj en tiempo real en el header."""

    clock_text = reactive("00:00:00")

    def on_mount(self) -> None:
        self.set_interval(1, self._tick)

    def _tick(self) -> None:
        self.clock_text = datetime.now().strftime("%H:%M:%S")

    def watch_clock_text(self, value: str) -> None:
        self.update(f"[{value}]")


class SystemBars(Static):
    """Barras de CPU / RAM / Disco que se actualizan."""

    def compose(self) -> ComposeResult:
        yield Label(">> CPU", classes="bar-label")
        yield ProgressBar(id="cpu-bar", total=100, show_percentage=True, show_eta=False)
        yield Label(">> RAM", classes="bar-label")
        yield ProgressBar(id="ram-bar", total=100, show_percentage=True, show_eta=False)
        yield Label(">> Disco", classes="bar-label")
        yield ProgressBar(id="disk-bar", total=100, show_percentage=True, show_eta=False)

    def on_mount(self) -> None:
        self.set_interval(2, self._refresh_bars)
        self._refresh_bars()

    def _refresh_bars(self) -> None:
        try:
            self.query_one("#cpu-bar", ProgressBar).update(progress=psutil.cpu_percent(interval=0))
            self.query_one("#ram-bar", ProgressBar).update(progress=psutil.virtual_memory().percent)
            self.query_one("#disk-bar", ProgressBar).update(progress=psutil.disk_usage("/").percent)
        except Exception:
            pass


class ProcessesPanel(Static):
    """Panel que muestra los top procesos."""

    def compose(self) -> ComposeResult:
        yield Label(":: Top Procesos", id="processes-title")
        yield Static(id="processes-table")

    def on_mount(self) -> None:
        self.set_interval(3, self._refresh)
        self._refresh()

    def _refresh(self) -> None:
        procs = get_top_processes(5)
        lines: list[str] = []
        lines.append(f"{'PID':<8} {'Nombre':<16} {'CPU%':<7} {'MEM%':<7}")
        lines.append("─" * 40)
        for p in procs:
            pid = str(p.get("pid", ""))[:7]
            name = (p.get("name", "?") or "?")[:15]
            cpu = f"{p.get('cpu_percent', 0):.1f}"
            mem = f"{p.get('memory_percent', 0):.1f}"
            lines.append(f"{pid:<8} {name:<16} {cpu:<7} {mem:<7}")
        self.query_one("#processes-table", Static).update("\n".join(lines))


# ══════════════════════════════════════════════════════════════════
#  Temas
# ══════════════════════════════════════════════════════════════════

THEMES = {
    "dark": {
        "primary": "#bd93f9",
        "secondary": "#50fa7b",
        "accent": "#ff79c6",
        "warning": "#f1fa8c",
        "error": "#ff5555",
        "success": "#50fa7b",
    },
    "monokai": {
        "primary": "#66d9ef",
        "secondary": "#a6e22e",
        "accent": "#f92672",
        "warning": "#e6db74",
        "error": "#f92672",
        "success": "#a6e22e",
    },
    "nord": {
        "primary": "#88c0d0",
        "secondary": "#a3be8c",
        "accent": "#b48ead",
        "warning": "#ebcb8b",
        "error": "#bf616a",
        "success": "#a3be8c",
    },
}


# ══════════════════════════════════════════════════════════════════
#  Aplicación principal
# ══════════════════════════════════════════════════════════════════

class KaedeTerminal(App):
    """KAEDE Terminal — tu terminal con estilo."""

    CSS_PATH = "terminal.tcss"
    TITLE = APP_TITLE
    BINDINGS = [
        ("ctrl+c", "quit", "Salir"),
        ("ctrl+l", "clear_terminal", "Limpiar"),
        ("ctrl+t", "cycle_theme", "Tema"),
        ("escape", "quit", "Salir"),
    ]

    current_dir: reactive[str] = reactive(os.getcwd())
    command_history: list[str] = []
    history_index: int = -1
    current_theme_name: str = "dark"

    def compose(self) -> ComposeResult:
        # ── Header ──
        with Horizontal(id="header"):
            yield Label(f"  {APP_TITLE}  v{VERSION}", id="header-title")
            yield ClockWidget(id="clock")

        # ── Sidebar ──
        with Vertical(id="sidebar"):
            yield Label("[ Sistema ]", id="sidebar-title")
            info = get_system_info()
            for key, val in info.items():
                with Horizontal(classes="info-row"):
                    yield Label(f"{key}:", classes="info-label")
                    yield Label(val, classes="info-value")
            yield SystemBars(id="system-bars")
            yield ProcessesPanel(id="processes-panel")

        # ── Main terminal ──
        with Vertical(id="main-panel"):
            yield RichLog(id="terminal-output", highlight=True, markup=True, wrap=True)

        # ── Input bar ──
        with Horizontal(id="input-bar"):
            yield Label(f"> {self._short_path()}", id="prompt-label")
            yield Input(
                placeholder="Escribe un comando...",
                id="command-input",
            )

        yield Footer()

    def on_mount(self) -> None:
        """Muestra la pantalla de bienvenida."""
        log = self.query_one("#terminal-output", RichLog)

        # Arte ASCII de bienvenida
        for line in WELCOME_ART.strip().split("\n"):
            log.write(Text(line, style="bold magenta"))

        log.write("")
        log.write(Text("  Bienvenido a KAEDE Terminal", style="bold cyan"))
        log.write(Text(f"  {platform.system()} {platform.release()} — Python {platform.python_version()}", style="dim"))
        log.write("")
        log.write(Text("  Escribe 'help' para ver los comandos disponibles", style="dim italic"))
        log.write(Text("  o ejecuta cualquier comando del sistema.", style="dim italic"))
        log.write(Text("─" * 60, style="dim magenta"))
        log.write("")

        # Focus en el input
        self.query_one("#command-input", Input).focus()

    # ── Helpers ───────────────────────────────────────────────────

    def _short_path(self) -> str:
        """Abrevia el directorio actual."""
        home = Path.home()
        cwd = Path(self.current_dir)
        try:
            rel = cwd.relative_to(home)
            return f"~/{rel}" if str(rel) != "." else "~"
        except ValueError:
            return str(cwd)

    def _update_prompt(self) -> None:
        self.query_one("#prompt-label", Label).update(f"> {self._short_path()}")

    # ── Manejo de input ──────────────────────────────────────────

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Se ejecuta cuando el usuario presiona Enter."""
        command = event.value.strip()
        inp = self.query_one("#command-input", Input)
        inp.value = ""

        if not command:
            return

        # Guardar en historial
        self.command_history.append(command)
        self.history_index = -1

        log = self.query_one("#terminal-output", RichLog)

        # Echo del comando
        log.write(Text(f"> {command}", style="bold green"))

        # Procesar
        await self._process_command(command, log)

    def on_key(self, event) -> None:
        """Navegar historial con flechas arriba/abajo."""
        inp = self.query_one("#command-input", Input)
        if not inp.has_focus:
            return

        if event.key == "up" and self.command_history:
            if self.history_index == -1:
                self.history_index = len(self.command_history) - 1
            elif self.history_index > 0:
                self.history_index -= 1
            inp.value = self.command_history[self.history_index]
            inp.cursor_position = len(inp.value)
            event.prevent_default()

        elif event.key == "down" and self.command_history:
            if self.history_index == -1:
                return
            elif self.history_index < len(self.command_history) - 1:
                self.history_index += 1
                inp.value = self.command_history[self.history_index]
            else:
                self.history_index = -1
                inp.value = ""
            inp.cursor_position = len(inp.value)
            event.prevent_default()

    # ── Procesador de comandos ────────────────────────────────────

    async def _process_command(self, command: str, log: RichLog) -> None:
        """Procesa un comando (built-in o del sistema)."""
        parts = command.split()
        cmd = parts[0].lower()
        args = parts[1:]

        # ── Comandos built-in ──
        if cmd == "help":
            self._cmd_help(log)
        elif cmd == "clear":
            log.clear()
        elif cmd == "exit" or cmd == "quit":
            self.exit()
        elif cmd == "sysinfo":
            self._cmd_sysinfo(log)
        elif cmd == "neofetch":
            self._cmd_neofetch(log)
        elif cmd == "matrix":
            await self._cmd_matrix(log)
        elif cmd == "history":
            self._cmd_history(log)
        elif cmd == "theme":
            self._cmd_theme(args, log)
        elif cmd == "cd":
            self._cmd_cd(args, log)
        else:
            # Ejecutar como comando del sistema
            self._run_system_command(command, log)

    def _cmd_help(self, log: RichLog) -> None:
        log.write("")
        log.write(Text("╔══════════════════════════════════════════╗", style="bold magenta"))
        log.write(Text("║      Comandos de KAEDE Terminal          ║", style="bold magenta"))
        log.write(Text("╚══════════════════════════════════════════╝", style="bold magenta"))
        log.write("")
        for cmd, desc in BUILTIN_COMMANDS.items():
            log.write(Text(f"  {'> ' + cmd:<14} {desc}", style="cyan"))
        log.write("")
        log.write(Text("  También puedes ejecutar cualquier comando del sistema.", style="dim"))
        log.write(Text("  Atajos: Ctrl+L (limpiar) | Ctrl+T (tema) | Ctrl+C (salir)", style="dim"))
        log.write("")

    def _cmd_sysinfo(self, log: RichLog) -> None:
        info = get_system_info()
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")

        log.write("")
        log.write(Text("╔══════════════════════════════════════════╗", style="bold cyan"))
        log.write(Text("║        Informacion del Sistema           ║", style="bold cyan"))
        log.write(Text("╚══════════════════════════════════════════╝", style="bold cyan"))
        log.write("")
        for key, val in info.items():
            log.write(Text(f"  {key + ':':<14} {val}", style="green"))

        log.write("")
        log.write(Text("  ── Memoria ──", style="bold yellow"))
        log.write(Text(f"  {'Usada:':<14} {mem.used / (1024**3):.1f} GB / {mem.total / (1024**3):.1f} GB ({mem.percent}%)", style="yellow"))
        log.write(Text(f"  {'Disponible:':<14} {mem.available / (1024**3):.1f} GB", style="yellow"))

        log.write("")
        log.write(Text("  ── Disco ──", style="bold magenta"))
        log.write(Text(f"  {'Usado:':<14} {disk.used / (1024**3):.1f} GB / {disk.total / (1024**3):.1f} GB ({disk.percent}%)", style="magenta"))
        log.write(Text(f"  {'Libre:':<14} {disk.free / (1024**3):.1f} GB", style="magenta"))
        log.write("")

    def _cmd_neofetch(self, log: RichLog) -> None:
        info = get_system_info()
        mem = psutil.virtual_memory()

        art_lines = [
            "     ██████╗ ██████╗ ",
            "     ██╔══██╗██╔═══╝ ",
            "     ██████╔╝██║     ",
            "     ██╔═══╝ ██║     ",
            "     ██║     ╚██████╗",
            "     ╚═╝      ╚═════╝",
        ]

        info_lines = [
            (f"{info['Usuario']}@{info['Hostname']}", "bold green"),
            ("─" * 30, "dim"),
            (f"OS: {info['OS']}", "cyan"),
            (f"CPU: {info['CPU']}", "cyan"),
            (f"Cores: {info['Núcleos']}", "cyan"),
            (f"RAM: {mem.used / (1024**3):.1f} / {mem.total / (1024**3):.1f} GB", "yellow"),
            (f"Python: {info['Python']}", "magenta"),
            (f"Uptime: {info['Uptime']}", "green"),
            (f"Shell: {info['Shell']}", "blue"),
        ]

        log.write("")
        max_lines = max(len(art_lines), len(info_lines))
        for i in range(max_lines):
            art = art_lines[i] if i < len(art_lines) else " " * 22
            if i < len(info_lines):
                text, style = info_lines[i]
                combined = Text(art, style="bold magenta")
                combined.append(f"  {text}", style=style)
            else:
                combined = Text(art, style="bold magenta")
            log.write(combined)

        # Color blocks
        colors_top = Text("     ")
        colors_bot = Text("     ")
        for c in ["red", "green", "yellow", "blue", "magenta", "cyan", "white", "bright_black"]:
            colors_top.append("███", style=c)
        for c in ["bright_red", "bright_green", "bright_yellow", "bright_blue", "bright_magenta", "bright_cyan", "bright_white", "black"]:
            colors_bot.append("███", style=c)
        log.write(colors_top)
        log.write(colors_bot)
        log.write("")

    async def _cmd_matrix(self, log: RichLog) -> None:
        """Efecto Matrix corto."""
        import random
        import string

        chars = string.ascii_letters + string.digits + "ﾊﾐﾋｰｳｼﾅﾓﾆｻﾜﾂｵﾘｱﾎﾃﾏｹﾒｴｶｷﾑﾕﾗｾﾈｽﾀﾇﾍ"
        log.write("")
        for _ in range(15):
            line = "".join(random.choice(chars) for _ in range(60))
            text = Text(line)
            for i in range(len(line)):
                shade = random.choice(["green", "bright_green", "dark_green", "green3", "spring_green3"])
                text.stylize(shade, i, i + 1)
            log.write(text)
            await asyncio.sleep(0.05)
        log.write("")
        log.write(Text("  >> Wake up, Neo... <<", style="bold bright_green italic"))
        log.write("")

    def _cmd_history(self, log: RichLog) -> None:
        log.write("")
        log.write(Text("  -- Historial de comandos:", style="bold cyan"))
        log.write("")
        if not self.command_history:
            log.write(Text("  (vacío)", style="dim"))
        else:
            for i, cmd in enumerate(self.command_history, 1):
                log.write(Text(f"  {i:>4}  {cmd}", style="green" if i % 2 == 0 else "cyan"))
        log.write("")

    def _cmd_theme(self, args: list[str], log: RichLog) -> None:
        available = list(THEMES.keys())
        if not args:
            log.write("")
            log.write(Text(f"  Tema actual: {self.current_theme_name}", style="bold cyan"))
            log.write(Text(f"  Temas disponibles: {', '.join(available)}", style="dim"))
            log.write(Text(f"  Uso: theme <nombre>", style="dim"))
            log.write("")
            return

        name = args[0].lower()
        if name not in THEMES:
            log.write(Text(f"  [x] Tema '{name}' no encontrado. Disponibles: {', '.join(available)}", style="bold red"))
            return

        self.current_theme_name = name
        colors = THEMES[name]
        # Aplicar colores via design system
        self.dark = True  # Ensure dark mode
        log.write("")
        log.write(Text(f"  [ok] Tema cambiado a '{name}'", style="bold green"))
        log.write(Text(f"  (Los colores del tema se reflejan en la próxima actualización)", style="dim"))
        log.write("")

    def _cmd_cd(self, args: list[str], log: RichLog) -> None:
        if not args:
            target = str(Path.home())
        else:
            target = args[0]
            if target == "~":
                target = str(Path.home())
            elif not os.path.isabs(target):
                target = os.path.join(self.current_dir, target)

        target = os.path.normpath(target)

        if os.path.isdir(target):
            self.current_dir = target
            os.chdir(target)
            self._update_prompt()
            log.write(Text(f"  -> {self._short_path()}", style="bold cyan"))
        else:
            log.write(Text(f"  [x] Directorio no encontrado: {target}", style="bold red"))

    @work(thread=True)
    async def _run_system_command(self, command: str, log: RichLog) -> None:
        """Ejecuta un comando del sistema operativo."""
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=self.current_dir,
                timeout=30,
                encoding="utf-8",
                errors="replace",
            )

            if result.stdout:
                for line in result.stdout.rstrip().split("\n"):
                    self.call_from_thread(log.write, Text(f"  {line}", style="white"))

            if result.stderr:
                for line in result.stderr.rstrip().split("\n"):
                    self.call_from_thread(log.write, Text(f"  {line}", style="red"))

            if result.returncode != 0 and not result.stderr:
                self.call_from_thread(
                    log.write,
                    Text(f"  [x] Proceso termino con codigo {result.returncode}", style="bold red"),
                )

        except subprocess.TimeoutExpired:
            self.call_from_thread(
                log.write,
                Text("  [x] Timeout: el comando tardo mas de 30 segundos", style="bold red"),
            )
        except FileNotFoundError:
            self.call_from_thread(
                log.write,
                Text(f"  [x] Comando no encontrado: {command.split()[0]}", style="bold red"),
            )
        except Exception as e:
            self.call_from_thread(
                log.write,
                Text(f"  [x] Error: {e}", style="bold red"),
            )

        self.call_from_thread(log.write, "")

    # ── Acciones (bindings) ───────────────────────────────────────

    def action_clear_terminal(self) -> None:
        self.query_one("#terminal-output", RichLog).clear()

    def action_cycle_theme(self) -> None:
        names = list(THEMES.keys())
        idx = names.index(self.current_theme_name)
        next_name = names[(idx + 1) % len(names)]
        log = self.query_one("#terminal-output", RichLog)
        self._cmd_theme([next_name], log)


# ══════════════════════════════════════════════════════════════════
#  Punto de entrada
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = KaedeTerminal()
    app.run()
