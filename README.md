# modhelper

![language](https://img.shields.io/badge/language-Python-blue) ![license](https://img.shields.io/badge/license-MIT-green)

A helper for Godot and Minecraft mod projects.

## What it does

It handles the chores that show up in every mod project: scaffolding a
new add-on or pack, listing what a project contains, checking it for the
usual mistakes, showing its metadata and building a zip archive from it.

Everything works on plain files, so nothing has to be installed to look
at a project.

## Commands

```
modhelper new-godot <name> [path]     scaffold a Godot 4 add-on
modhelper new-modpack <name> [path]   scaffold a Minecraft data and behaviour pack
modhelper scan [path]                 list the files of a project
modhelper manifest [path]             show the project metadata
modhelper verify [path]               check a project for common mistakes
modhelper pack [path]                 build a zip archive from a project
```

## Examples

```sh
python modhelper.py new-godot myaddon . --author "your name"
python modhelper.py scan . --verbose
python modhelper.py verify .
python modhelper.py pack . -o myaddon.zip
```

## What verify checks

- `plugin.cfg` is missing one of the required keys
- the script that `plugin.cfg` points at does not exist
- a `pack.mcmeta` file is not valid JSON or has no `pack_format`
- a `.gd` file starts with a byte order mark
- a `.gd` file mixes tabs and spaces

## Requirements

Python 3.8 or newer. No third party packages.

## License

MIT. See [LICENSE](LICENSE).
