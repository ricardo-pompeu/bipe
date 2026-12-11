#!/bin/sh
# Constrói a árvore de trabalho, inclusive alterações ainda não commitadas.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stable=io.github.ricardo_pompeu.Bipe
id=$stable.Devel
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
flatpak build-init "$work/build" "$id" org.gnome.Sdk org.gnome.Platform 51
flatpak build --filesystem="$root:ro" "$work/build" sh -ec '
    meson setup /tmp/bipe-build "$1" --prefix=/app
    meson test -C /tmp/bipe-build --print-errorlogs
    meson install -C /tmp/bipe-build
' sh "$root"
share="$work/build/files/share"
python3 - "$share" "$stable" "$id" <<'PY'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

share, stable, devel = sys.argv[1:]
share = Path(share)
name = 'Bipe (Desenvolvimento)'
desktop = share / 'applications' / (stable + '.desktop')
desktop = desktop.rename(desktop.with_name(devel + '.desktop'))
desktop.write_text(desktop.read_text().replace('Name=Bipe\n', f'Name={name}\n').replace('Icon=' + stable, 'Icon=' + devel))
metadata = share / 'metainfo' / (stable + '.metainfo.xml')
metadata = metadata.rename(metadata.with_name(devel + '.metainfo.xml'))
tree = ET.parse(metadata)
tree.find('id').text = devel
tree.find('name').text = name
tree.find("launchable[@type='desktop-id']").text = devel + '.desktop'
tree.write(metadata, encoding='utf-8', xml_declaration=True)
for icon in (share / 'icons').rglob(stable + '*.svg'):
    icon.rename(icon.with_name(icon.name.replace(stable, devel, 1)))
PY
flatpak build-finish --command=bipe --socket=cups --share=ipc --socket=wayland --socket=fallback-x11 --device=dri "$work/build"
flatpak build-export "$work/repo" "$work/build" devel
flatpak build-bundle "$work/repo" "$work/Bipe.Devel.flatpak" "$id" devel
flatpak install --user --bundle --or-update --noninteractive "$work/Bipe.Devel.flatpak"
