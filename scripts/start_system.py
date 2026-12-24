#!/usr/bin/env python3
"""Arranque verificable de KromaFlow (backend FastAPI + MCP y frontend Vite).

Solo usa la biblioteca estándar de Python, así que puede ejecutarse con
`python3` aunque las dependencias de KromaFlow vivan en otro intérprete.

Uso:
    python3 scripts/start_system.py --status     # ¿está abierto?
    python3 scripts/start_system.py              # inicia backend + frontend
    python3 scripts/start_system.py --no-frontend # solo backend/MCP
    python3 scripts/start_system.py --stop       # cierra lo iniciado por este script
    python3 scripts/start_system.py --dry-run    # muestra configuración sin lanzar nada

El backend queda en http://127.0.0.1:55558 (API docs /docs, MCP /mcp) y el
frontend en http://127.0.0.1:55559. PIDs y logs viven en --state-dir
(por defecto ~/.local/state/kromaflow).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "Backend"
FRONTEND_DIR = ROOT / "frontend"
DEFAULT_BACKEND_PORT = 55558
DEFAULT_FRONTEND_PORT = 55559
HOST = "127.0.0.1"


# ── utilidades ───────────────────────────────────────────────────────────────


def _state_dir(raw: str | None) -> Path:
    value = raw or os.environ.get("KROMAFLOW_STATE_DIR") or str(Path.home() / ".local" / "state" / "kromaflow")
    return Path(value).expanduser().resolve()


def _pid_path(state: Path, component: str) -> Path:
    return state / f"{component}.pid"


def _log_path(state: Path, component: str) -> Path:
    return state / f"{component}.log"


def _read_pid(path: Path) -> int | None:
    try:
        value = int(path.read_text(encoding="utf-8").strip())
        return value if value > 0 else None
    except (OSError, ValueError):
        return None


def _cmdline(pid: int) -> list[str]:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        return [part.decode("utf-8", "replace") for part in raw.split(b"\x00") if part]
    except OSError:
        return []


def _process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _process_matches(pid: int, cwd: Path, marker: str) -> bool:
    if not _process_alive(pid):
        return False
    try:
        proc_cwd = Path(os.readlink(f"/proc/{pid}/cwd")).resolve()
        if proc_cwd != cwd.resolve():
            return False
    except OSError:
        pass
    cmdline = " ".join(_cmdline(pid))
    return marker in cmdline


def _component_pid(state: Path, component: str, cwd: Path, marker: str) -> int | None:
    pid = _read_pid(_pid_path(state, component))
    if pid is None:
        return None
    if _process_matches(pid, cwd, marker):
        return pid
    return None


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=0.5):
            return True
    except OSError:
        return False


def _http_ok(url: str, timeout: float = 4.0) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 400, f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except Exception as exc:
        return False, str(exc)


def _backend_health(port: int) -> bool:
    ok, _ = _http_ok(f"http://{HOST}:{port}/api/steps")
    return ok


def _mcp_health(port: int) -> bool:
    """El endpoint MCP responde (GET sin sesión MCP devuelve 400/406, no 404).

    No se envía Accept de SSE para no abrir un stream que quede colgado;
    solo se comprueba que la ruta /mcp exista y responda.
    """
    url = f"http://{HOST}:{port}/mcp"
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            resp.read(64)
            return resp.status != 404
    except urllib.error.HTTPError as exc:
        return exc.code != 404
    except Exception:
        return False


def _frontend_health(port: int) -> bool:
    ok, _ = _http_ok(f"http://{HOST}:{port}/")
    return ok


def _find_backend_python(explicit: str | None) -> tuple[str | None, str]:
    candidates: list[str] = []
    env_py = explicit or os.environ.get("KROMAFLOW_PYTHON")
    if env_py:
        candidates.append(str(Path(env_py).expanduser()))
    home_venv = Path.home() / ".venvs" / "kromaflow" / "bin" / "python"
    candidates.extend([
        str(home_venv),
        str(BACKEND_DIR / ".venv" / "bin" / "python"),
        str(ROOT / ".venv" / "bin" / "python"),
        sys.executable,
        shutil.which("python3") or "",
        shutil.which("python") or "",
    ])
    seen: set[str] = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if not Path(candidate).exists():
            continue
        try:
            probe = subprocess.run(
                [candidate, "-c", "import fastapi, uvicorn, mcp; import PIL, onnxruntime"],
                cwd=str(BACKEND_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=12,
            )
        except Exception:
            continue
        if probe.returncode == 0:
            return candidate, ""
        last_error = probe.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
        error_hint = last_error[0]
    else:
        return None, (
            "No se encontró un Python con fastapi, uvicorn, mcp, Pillow y onnxruntime. "
            "Instala las dependencias: \n"
            f"  python3 -m venv {home_venv.parents[1]}\n"
            f"  {home_venv.parents[1]}/bin/pip install -r {BACKEND_DIR / 'requirements.txt'}\n"
            "o pasa --backend-python /ruta/venv/bin/python."
        )


def _node_version(node: str) -> tuple[int, int, int] | None:
    try:
        out = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=5)
        if out.returncode != 0:
            return None
        raw = out.stdout.strip().lstrip("v")
        parts = raw.split(".")
        return int(parts[0]), int(parts[1]), int(parts[2].split("-")[0])
    except Exception:
        return None


def _find_node(explicit: str | None) -> tuple[str | None, str]:
    candidates: list[str] = []
    env_bin = explicit or os.environ.get("KROMAFLOW_NODE_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        candidates.append(str(p / "node" if p.is_dir() else p))
    found = shutil.which("node")
    if found:
        candidates.append(found)
    nvm = Path.home() / ".nvm" / "versions" / "node"
    if nvm.is_dir():
        bins = sorted(nvm.glob("*/bin/node"), reverse=True)
        candidates.extend(str(p) for p in bins)
    candidates.extend(["/tmp/opencode/node24/bin/node", "/usr/local/bin/node", "/usr/bin/node"])
    seen: set[str] = set()
    errors: list[str] = []
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if not Path(candidate).is_file():
            continue
        version = _node_version(candidate)
        if version is None:
            continue
        if version[0] < 22:
            errors.append(f"{candidate} es Node {version[0]}.x (se requiere >=22)")
            continue
        vite_bin = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
        if not vite_bin.is_file():
            return None, (
                "Faltan dependencias del frontend (frontend/node_modules). Instálalas:\n"
                f"  cd {FRONTEND_DIR} && {Path(candidate).parent / 'npm'} install"
            )
        return candidate, ""
    detail = ("; ".join(errors) + ". ") if errors else ""
    return None, detail + (
        "No se encontró Node.js >=22. Usa --node-bin /ruta/a/node o instala Node 22/24 y ejecuta "
        f"'cd {FRONTEND_DIR} && npm install'."
    )


def _print_log_tail(state: Path, component: str, lines: int = 15) -> None:
    path = _log_path(state, component)
    if not path.is_file():
        return
    try:
        tail = path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:]
    except OSError:
        return
    if tail:
        print(f"--- últimas líneas de {path} ---")
        for line in tail:
            print(line)


def _free_mb(path: Path) -> int:
    try:
        return shutil.disk_usage(path).free // (1024 * 1024)
    except OSError:
        return 0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── estado ───────────────────────────────────────────────────────────────────


def get_status(args, state: Path) -> dict:
    backend_pid = _component_pid(state, "backend", BACKEND_DIR, "uvicorn")
    frontend_pid = _component_pid(state, "frontend", FRONTEND_DIR, "vite")
    backend_port = args.backend_port
    frontend_port = args.frontend_port
    return {
        "backend_pid": backend_pid,
        "frontend_pid": frontend_pid,
        "backend_listening": _port_open(backend_port),
        "frontend_listening": _port_open(frontend_port),
        "backend_healthy": _backend_health(backend_port),
        "frontend_healthy": _frontend_health(frontend_port),
        "mcp_healthy": _mcp_health(backend_port),
    }


def cmd_status(args, state: Path) -> int:
    status = get_status(args, state)
    backend = status["backend_pid"]
    frontend = status["frontend_pid"]
    any_pid = bool(backend or frontend)
    if not any_pid and not status["backend_listening"] and not status["frontend_listening"]:
        print("STOPPED")
        return 0
    parts: list[str] = []
    if backend:
        parts.append(
            f"backend pid={backend} url=http://{HOST}:{args.backend_port} "
            f"health={'ok' if status['backend_healthy'] else 'fail'} mcp={'ok' if status['mcp_healthy'] else 'fail'}"
        )
    elif status["backend_listening"]:
        parts.append(f"backend externo (puerto {args.backend_port} ocupado, sin pid de este lanzador)")
    else:
        parts.append("backend detenido")
    if frontend:
        parts.append(
            f"frontend pid={frontend} url=http://{HOST}:{args.frontend_port} "
            f"health={'ok' if status['frontend_healthy'] else 'fail'}"
        )
    elif status["frontend_listening"]:
        parts.append(f"frontend externo (puerto {args.frontend_port} ocupado, sin pid de este lanzador)")
    else:
        parts.append("frontend detenido")
    if backend and frontend:
        label = "RUNNING"
    elif backend or frontend or status["backend_listening"] or status["frontend_listening"]:
        label = "PARTIAL"
    else:
        label = "STOPPED"
    print(f"{label} " + " | ".join(parts))
    return 0


# ── arranque / parada ────────────────────────────────────────────────────────


def _tail_file(path: Path, lines: int = 15) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def _stop_component(state: Path, component: str, cwd: Path, marker: str) -> str:
    pid_file = _pid_path(state, component)
    pid = _read_pid(pid_file)
    if pid is None:
        return f"{component}: sin pid"
    if not _process_matches(pid, cwd, marker) and not _process_alive(pid):
        pid_file.unlink(missing_ok=True)
        return f"{component}: pid {pid} ya no estaba"
    if not _process_matches(pid, cwd, marker):
        pid_file.unlink(missing_ok=True)
        return f"{component}: pid {pid} pertenece a otro proceso; no se tocó"
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pid_file.unlink(missing_ok=True)
        return f"{component}: ya estaba detenido"
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if not _process_alive(pid):
            break
        time.sleep(0.15)
    if _process_alive(pid):
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.2)
    pid_file.unlink(missing_ok=True)
    return f"{component}: detenido (pid {pid})"


def cmd_stop(args, state: Path) -> int:
    print(_stop_component(state, "frontend", FRONTEND_DIR, "vite"))
    print(_stop_component(state, "backend", BACKEND_DIR, "uvicorn"))
    meta = state / "runtime.json"
    meta.unlink(missing_ok=True)
    return 0


def _open_log(state: Path, component: str):
    state.mkdir(parents=True, exist_ok=True)
    return open(_log_path(state, component), "ab", buffering=0)


def cmd_start(args, state: Path) -> int:
    backend_pid = _component_pid(state, "backend", BACKEND_DIR, "uvicorn")
    frontend_pid = _component_pid(state, "frontend", FRONTEND_DIR, "vite")
    backend_listening = _port_open(args.backend_port)
    frontend_listening = _port_open(args.frontend_port)

    python, py_err = _find_backend_python(args.backend_python)
    if python is None and not (backend_pid or backend_listening):
        print(py_err, file=sys.stderr)
        return 1
    node: str | None = None
    node_err = ""
    if not args.no_frontend and not (frontend_pid or frontend_listening):
        node, node_err = _find_node(args.node_bin)
        if node is None:
            print(node_err, file=sys.stderr)
            return 1

    if args.dry_run:
        print("KromaFlow · dry-run")
        print(f"  repo            : {ROOT}")
        print(f"  backend python  : {python}")
        print(f"  backend         : http://{HOST}:{args.backend_port} (docs /docs; MCP /mcp)")
        print(f"  frontend        : {'omitido (--no-frontend)' if args.no_frontend else f'http://{HOST}:{args.frontend_port} con node {node}'}")
        print(f"  state dir       : {state}")
        print(f"  logs            : {_log_path(state, 'backend')} · {_log_path(state, 'frontend')}")
        print(f"  libre en /      : {_free_mb(Path('/'))} MB")
        return 0

    if backend_pid and frontend_pid and not args.no_frontend:
        print(f"ALREADY_RUNNING backend pid={backend_pid} frontend pid={frontend_pid} url=http://localhost:{args.frontend_port} mcp=http://{HOST}:{args.backend_port}/mcp")
        return 0
    if backend_pid and args.no_frontend:
        print(f"ALREADY_RUNNING backend pid={backend_pid} mcp=http://{HOST}:{args.backend_port}/mcp")
        return 0

    free = _free_mb(Path("/"))
    if free < args.min_free_mb:
        print(f"Poco espacio libre en /: {free} MB (mínimo {args.min_free_mb} MB). Libera espacio o baja --min-free-mb.", file=sys.stderr)
        return 1

    state.mkdir(parents=True, exist_ok=True)
    started_backend = False
    started_frontend = False
    backend_log = None
    frontend_log = None
    try:
        if not backend_pid:
            if backend_listening:
                print(f"El puerto {args.backend_port} ya está ocupado por otro proceso; no se inicia un backend duplicado.", file=sys.stderr)
                return 1
            assert python is not None
            env = dict(os.environ)
            env["PYTHONUNBUFFERED"] = "1"
            backend_log = _open_log(state, "backend")
            backend_log.write(f"\n=== {_utc_now()} iniciando backend con {python} ===\n".encode())
            proc = subprocess.Popen(
                [python, "-m", "uvicorn", "main:app", "--host", HOST, "--port", str(args.backend_port)],
                cwd=str(BACKEND_DIR),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=backend_log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            _pid_path(state, "backend").write_text(str(proc.pid), encoding="utf-8")
            backend_pid = proc.pid
            started_backend = True

        if not args.no_frontend and not frontend_pid:
            if frontend_listening:
                print(f"El puerto {args.frontend_port} ya está ocupado por otro proceso; no se inicia un frontend duplicado.", file=sys.stderr)
                if started_backend:
                    _stop_component(state, "backend", BACKEND_DIR, "uvicorn")
                return 1
            assert node is not None
            env = dict(os.environ)
            env["PATH"] = str(Path(node).parent) + os.pathsep + env.get("PATH", "")
            env["BROWSER"] = "none"
            frontend_log = _open_log(state, "frontend")
            frontend_log.write(f"\n=== {_utc_now()} iniciando frontend con {node} ===\n".encode())
            vite_bin = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
            proc = subprocess.Popen(
                [node, str(vite_bin), "--port", str(args.frontend_port), "--strictPort", "--host", HOST],
                cwd=str(FRONTEND_DIR),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=frontend_log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            _pid_path(state, "frontend").write_text(str(proc.pid), encoding="utf-8")
            frontend_pid = proc.pid
            started_frontend = True

        # esperar salud
        deadline = time.monotonic() + args.wait
        backend_ok = backend_pid is not None and _backend_health(args.backend_port)
        frontend_ok = args.no_frontend or (frontend_pid is not None and _frontend_health(args.frontend_port))
        while time.monotonic() < deadline and not (backend_ok and frontend_ok):
            if started_backend and backend_pid is not None and not _process_alive(backend_pid):
                break
            if started_frontend and frontend_pid is not None and not _process_alive(frontend_pid):
                break
            time.sleep(0.25)
            backend_ok = backend_pid is not None and _backend_health(args.backend_port)
            frontend_ok = args.no_frontend or (frontend_pid is not None and _frontend_health(args.frontend_port))

        if not backend_ok or not frontend_ok:
            print("KromaFlow no terminó de arrancar correctamente.", file=sys.stderr)
            if not backend_ok:
                print("backend: sin respuesta sana en /api/steps", file=sys.stderr)
                _print_log_tail(state, "backend")
            if not frontend_ok:
                print("frontend: sin respuesta sana en /", file=sys.stderr)
                _print_log_tail(state, "frontend")
            if started_frontend:
                _stop_component(state, "frontend", FRONTEND_DIR, "vite")
            if started_backend:
                _stop_component(state, "backend", BACKEND_DIR, "uvicorn")
            return 1

        mcp_ok = _mcp_health(args.backend_port)
        runtime = {
            "root": str(ROOT),
            "startedAt": _utc_now(),
            "backend": {"pid": backend_pid, "url": f"http://{HOST}:{args.backend_port}", "mcp": f"http://{HOST}:{args.backend_port}/mcp", "log": str(_log_path(state, "backend")), "python": python},
            "frontend": None if args.no_frontend else {"pid": frontend_pid, "url": f"http://{HOST}:{args.frontend_port}", "log": str(_log_path(state, "frontend")), "node": node},
            "stateDir": str(state),
            "mcpHealthy": mcp_ok,
        }
        (state / "runtime.json").write_text(json.dumps(runtime, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        backend_part = f"backend pid={backend_pid} url=http://{HOST}:{args.backend_port} mcp=http://{HOST}:{args.backend_port}/mcp mcp_health={'ok' if mcp_ok else 'unverified'}"
        if args.no_frontend:
            frontend_part = "frontend=omitido(--no-frontend)"
        else:
            frontend_part = f"frontend pid={frontend_pid} url=http://localhost:{args.frontend_port}"
        print(f"STARTED {backend_part} {frontend_part} logs={state}")
        if args.open and not args.no_frontend:
            try:
                webbrowser.open(f"http://localhost:{args.frontend_port}")
            except Exception:
                pass
        return 0
    finally:
        if backend_log is not None:
            backend_log.close()
        if frontend_log is not None:
            frontend_log.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Arranque verificable de KromaFlow (backend+MCP y frontend)")
    ap.add_argument("--status", action="store_true", help="Muestra estado y sale")
    ap.add_argument("--stop", action="store_true", help="Detiene backend y frontend iniciados por este script")
    ap.add_argument("--restart", action="store_true", help="Detiene y vuelve a iniciar")
    ap.add_argument("--dry-run", action="store_true", help="Muestra configuración sin iniciar nada")
    ap.add_argument("--no-frontend", action="store_true", help="Inicia solo backend/MCP (sin Vite)")
    ap.add_argument("--open", action="store_true", help="Abre la web en el navegador si se inicia frontend")
    ap.add_argument("--wait", type=float, default=30.0, help="Segundos máximos de espera de salud (def. 30)")
    ap.add_argument("--min-free-mb", type=int, default=512, help="Espacio libre mínimo en / en MB (def. 512)")
    ap.add_argument("--backend-port", type=int, default=int(os.environ.get("KROMAFLOW_BACKEND_PORT", DEFAULT_BACKEND_PORT)))
    ap.add_argument("--frontend-port", type=int, default=int(os.environ.get("KROMAFLOW_FRONTEND_PORT", DEFAULT_FRONTEND_PORT)))
    ap.add_argument("--backend-python", default=None, help="Intérprete Python con dependencias del backend")
    ap.add_argument("--node-bin", default=None, help="Directorio de Node >=22 o ruta al binario node")
    ap.add_argument("--state-dir", default=None, help="Directorio de PIDs/logs (def. ~/.local/state/kromaflow)")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    state = _state_dir(args.state_dir)
    if args.status:
        return cmd_status(args, state)
    if args.stop:
        return cmd_stop(args, state)
    if args.restart:
        cmd_stop(args, state)
        return cmd_start(args, state)
    if args.dry_run:
        return cmd_start(args, state)
    return cmd_start(args, state)


if __name__ == "__main__":
    raise SystemExit(main())
