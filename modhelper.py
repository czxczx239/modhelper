#!/usr/bin/env python3
"""
modhelper - a helper for Godot and Minecraft mod projects.

It handles the chores that show up in every mod project:

  new-godot <name>    scaffold a Godot 4 add-on
  new-modpack <name>  scaffold a Minecraft data pack (and behaviour pack)
  scan <path>         list the mod files of a project
  verify <path>       check a project for the usual mistakes
  manifest <path>     show the metadata of a mod or add-on
  pack <path>         build a zip archive from a project folder

Everything works on plain files, so nothing has to be installed to look
at a project.

SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

GODOT_ICON = """@tool
extends EditorPlugin

const PLUGIN_NAME = "%(name)s"

var button: Button

func _enter_tree() -> void:
\tbutton = Button.new()
\tbutton.text = PLUGIN_NAME
\tbutton.pressed.connect(_on_pressed)
\tadd_control_to_dock(DOCK_SLOT_LEFT_UL, button)

func _exit_tree() -> void:
\tif button:
\t\tbutton.queue_free()

func _on_pressed() -> void:
\tprint("%(name)s: hello from the add-on")
"""

GODOT_PLUGIN_CFG = """[plugin]

name="%(name)s"
description="%(description)s"
author="%(author)s"
version="%(version)s"
script="%(script)s"
"""

GODOT_PLUGIN = """@tool
extends EditorPlugin

func _enter_tree() -> void:
\tpass

func _exit_tree() -> void:
\tpass
"""

GODOT_EXPORT = """@tool
extends EditorPlugin

func _enter_tree() -> void:
\tpass

func _exit_tree() -> void:
\tpass
"""

MC_BEHAVIOUR_PACK = {
    "pack_format": 15,
    "description": "%(description)s",
}

MC_RESOURCE_PACK = {
    "pack_format": 15,
    "description": "%(description)s",
}


def human_size(n: int) -> str:
    step = 1024.0
    value = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < step:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= step
    return f"{value:.1f} TiB"


# --------------------------------------------------------------- Godot ---

def new_godot(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    addon = root / "addons" / args.name
    if addon.exists() and not args.force:
        print(f"error: {addon} already exists", file=sys.stderr)
        return 1

    addon.mkdir(parents=True, exist_ok=True)
    (addon / "plugin.cfg").write_text(
        GODOT_PLUGIN_CFG
        % {
            "name": args.name,
            "description": args.description,
            "author": args.author,
            "version": args.version,
            "script": f"plugin.gd",
        },
        encoding="utf-8",
    )
    (addon / "plugin.gd").write_text(GODOT_PLUGIN, encoding="utf-8")
    (addon / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
        '<rect width="16" height="16" fill="#478cbf"/></svg>\n',
        encoding="utf-8",
    )

    print(f"created {addon}")
    print("  plugin.cfg")
    print("  plugin.gd")
    print("  icon.svg")
    print("\nEnable it in Project > Project Settings > Plugins.")
    return 0


# ------------------------------------------------------------ Minecraft ---

def new_modpack(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    bp = root / f"{args.name}_bp"
    rp = root / f"{args.name}_rp"

    for folder, manifest in ((bp, MC_BEHAVIOUR_PACK), (rp, MC_RESOURCE_PACK)):
        if folder.exists() and not args.force:
            print(f"error: {folder} already exists", file=sys.stderr)
            return 1
        (folder / "functions").mkdir(parents=True, exist_ok=True)
        (folder / "pack.mcmeta").write_text(
            json.dumps(manifest % {"description": args.description}, indent=2) + "\n",
            encoding="utf-8",
        )

    print(f"created {bp} and {rp}")
    print("  pack.mcmeta")
    print("  functions/")
    return 0


# --------------------------------------------------------------- shared ---

def is_ignored(path: Path) -> bool:
    parts = path.parts
    if ".git" in parts or ".godot" in parts or ".import" in parts:
        return True
    if "__pycache__" in parts or ".pytest_cache" in parts:
        return True
    return path.suffix in {".tmp", ".bak", ".swp"}


def collect_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {".git", ".godot", ".import"}]
        for name in sorted(filenames):
            full = Path(dirpath) / name
            if is_ignored(full.relative_to(root)):
                continue
            yield full


def cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 1

    files = list(collect_files(root))
    total = sum(f.stat().st_size for f in files)

    print(f"project: {root}")
    print(f"files  : {len(files)}")
    print(f"size   : {human_size(total)}")
    print()

    by_ext: dict[str, list[Path]] = {}
    for f in files:
        by_ext.setdefault(f.suffix or "(none)", []).append(f)

    for ext in sorted(by_ext):
        entries = by_ext[ext]
        size = sum(f.stat().st_size for f in entries)
        print(f"  {ext:<12} {len(entries):>5} file(s)  {human_size(size):>10}")

    if args.verbose:
        print()
        for f in files:
            print(f"  {f.relative_to(root)}")
    return 0


def cmd_manifest(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    candidates = [
        root / "plugin.cfg",
        root / "pack.mcmeta",
        root / "manifest.json",
        root / "modrinth.index.json",
    ]
    found = [c for c in candidates if c.exists()]
    if not found:
        print("no manifest found", file=sys.stderr)
        return 1

    for path in found:
        print(f"[{path.name}]")
        if path.suffix == ".json":
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                print(json.dumps(data, indent=2, ensure_ascii=False))
            except json.JSONDecodeError as exc:
                print(f"  invalid JSON: {exc}", file=sys.stderr)
                return 1
        else:
            print(path.read_text(encoding="utf-8").rstrip())
        print()
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    problems: list[str] = []

    godot_cfg = root / "plugin.cfg"
    if godot_cfg.exists():
        text = godot_cfg.read_text(encoding="utf-8")
        for key in ("name=", "description=", "author=", "version=", "script="):
            if key not in text:
                problems.append(f"plugin.cfg is missing '{key}'")
        script = ""
        for line in text.splitlines():
            if line.strip().startswith("script="):
                script = line.split("=", 1)[1].strip().strip('"')
        if script:
            target = godot_cfg.parent / script
            if not target.exists():
                problems.append(f"plugin.cfg points at a missing script: {script}")

    for mcmeta in root.rglob("pack.mcmeta"):
        try:
            data = json.loads(mcmeta.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{mcmeta.name} is not valid JSON: {exc}")
            continue
        if "pack_format" not in data:
            problems.append(f"{mcmeta} has no pack_format")

    for gd in root.rglob("*.gd"):
        text = gd.read_text(encoding="utf-8", errors="replace")
        if text.startswith("﻿"):
            problems.append(f"{gd.name} starts with a byte order mark")
        if "\t" in text and "    " in text:
            problems.append(f"{gd.name} mixes tabs and spaces")

    if problems:
        print(f"{len(problems)} problem(s) found:")
        for p in problems:
            print(f"  - {p}")
        return 1

    print("no problems found")
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 1

    out = Path(args.output) if args.output else root.with_suffix(".zip")
    if out.exists() and not args.force:
        print(f"error: {out} already exists (use --force)", file=sys.stderr)
        return 1

    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in collect_files(root):
            zf.write(f, f.relative_to(root).as_posix())
            count += 1

    print(f"wrote {out} ({count} file(s), {human_size(out.stat().st_size)})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="modhelper",
        description="A helper for Godot and Minecraft mod projects.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new-godot", help="scaffold a Godot 4 add-on")
    p.add_argument("name", help="the add-on name")
    p.add_argument("path", nargs="?", default=".", help="the project folder")
    p.add_argument("--description", default="A Godot add-on")
    p.add_argument("--author", default="unknown")
    p.add_argument("--version", default="1.0.0")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=new_godot)

    p = sub.add_parser("new-modpack", help="scaffold a Minecraft pack")
    p.add_argument("name", help="the pack name")
    p.add_argument("path", nargs="?", default=".", help="the project folder")
    p.add_argument("--description", default="A Minecraft pack")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=new_modpack)

    p = sub.add_parser("scan", help="list the files of a project")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("manifest", help="show the project metadata")
    p.add_argument("path", nargs="?", default=".")
    p.set_defaults(func=cmd_manifest)

    p = sub.add_parser("verify", help="check a project for common mistakes")
    p.add_argument("path", nargs="?", default=".")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("pack", help="build a zip archive from a project")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("-o", "--output")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_pack)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
