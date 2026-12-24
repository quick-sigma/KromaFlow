#!/usr/bin/env python3
"""Instala la skill y registra el servidor MCP de KromaFlow en OpenCode.

Hace dos cosas (idempotente):
1. Copia `skills/iniciar-kromaflow/` a la carpeta de skills de OpenCode
   (`~/.config/opencode/skills/` por defecto).
2. Registra el servidor MCP remoto `kromaflow` (`http://127.0.0.1:55558/mcp`)
   en `opencode.json`, respaldando la configuración antes de escribir.

El backend (con MCP montado en /mcp) debe estar iniciado para que OpenCode
pueda usar las herramientas. Usa `scripts/start_system.py` o la skill
`iniciar-kromaflow`.

Uso:
    python3 scripts/install_opencode.py
    python3 scripts/install_opencode.py --dry-run
    python3 scripts/install_opencode.py --config ~/.config/opencode/opencode.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_KEY = "kromaflow"
DEFAULT_URL = "http://127.0.0.1:55558/mcp"


def install_skills(skills_dir: Path, dry_run: bool = False) -> list[str]:
    src_root = ROOT / "skills"
    installed: list[str] = []
    if not src_root.is_dir():
        print("No existe la carpeta skills/ en el repositorio.")
        return installed
    for skill_dir in sorted(p for p in src_root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        dst = skills_dir / skill_dir.name
        installed.append(skill_dir.name)
        if dry_run:
            print(f"[dry-run] copiar skill {skill_dir.name} -> {dst}")
            continue
        skills_dir.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            skill_dir,
            dst,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        print(f"skill instalada: {skill_dir.name} -> {dst}")
    return installed


def update_opencode_config(config_path: Path, url: str, dry_run: bool = False) -> dict:
    cfg: dict = {}
    if config_path.is_file():
        raw = config_path.read_text(encoding="utf-8")
        try:
            cfg = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError as exc:
            raise SystemExit(f"No se pudo leer {config_path}: {exc}. Corrígelo o usa --config con otro archivo.")
    if not isinstance(cfg, dict):
        raise SystemExit(f"Configuración inesperada en {config_path}: se esperaba un objeto JSON.")

    entry = {
        "type": "remote",
        "url": url,
        "enabled": True,
    }
    mcp_block = cfg.setdefault("mcp", {})
    if not isinstance(mcp_block, dict):
        raise SystemExit("La sección 'mcp' de opencode.json no es un objeto.")
    if "servers" not in mcp_block and mcp_block and not any(
        isinstance(v, dict) and ("url" in v or "command" in v) for v in mcp_block.values()
    ):
        mcp_block["servers"] = {}
    servers = mcp_block.setdefault("servers", {})
    if not isinstance(servers, dict):
        raise SystemExit("La sección 'mcp.servers' de opencode.json no es un objeto.")
    servers[SERVER_KEY] = entry

    if dry_run:
        print(f"[dry-run] actualizar {config_path} -> mcp.servers.{SERVER_KEY}")
        print(json.dumps(entry, ensure_ascii=False, indent=2))
        return entry

    config_path.parent.mkdir(parents=True, exist_ok=True)
    if config_path.is_file():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = config_path.with_name(f"{config_path.name}.bak-{stamp}")
        n = 2
        while backup.exists():
            backup = config_path.with_name(f"{config_path.name}.bak-{stamp}-{n}")
            n += 1
        shutil.copy2(config_path, backup)
        print(f"respaldo de configuración: {backup}")
    config_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(config_path, 0o600)
    except OSError:
        pass
    print(f"MCP '{SERVER_KEY}' registrado en {config_path} ({url})")
    return entry


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Instala la skill y el MCP de KromaFlow en OpenCode")
    ap.add_argument("--skills-dir", default="~/.config/opencode/skills", help="Carpeta de skills de OpenCode")
    ap.add_argument("--config", default="~/.config/opencode/opencode.json", help="Archivo opencode.json")
    ap.add_argument("--url", default=os.environ.get("KROMAFLOW_MCP_URL", DEFAULT_URL), help="URL MCP Streamable HTTP")
    ap.add_argument("--no-skills", action="store_true", help="No copiar skills")
    ap.add_argument("--no-mcp", action="store_true", help="No modificar opencode.json")
    ap.add_argument("--dry-run", action="store_true", help="Mostrar qué se haría sin escribir")
    args = ap.parse_args(argv)

    config_path = Path(args.config).expanduser()
    skills_dir = Path(args.skills_dir).expanduser()
    print("KromaFlow · instalador para OpenCode")
    print(f"  repositorio : {ROOT}")
    print(f"  skills dir  : {skills_dir}")
    print(f"  opencode    : {config_path}")
    print(f"  MCP url     : {args.url}")
    if not args.no_skills:
        installed = install_skills(skills_dir, args.dry_run)
        print(f"  skills      : {len(installed)} ({', '.join(installed) if installed else 'ninguna'})")
    if not args.no_mcp:
        update_opencode_config(config_path, args.url, args.dry_run)
    print("\nListo. Inicia KromaFlow (skill iniciar-kromaflow) y, si OpenCode ya estaba abierto,")
    print("reinícialo o recarga sus servidores MCP para ver las herramientas 'kromaflow_*'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
