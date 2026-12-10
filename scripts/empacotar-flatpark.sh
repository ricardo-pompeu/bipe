#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Assina a árvore aprovada e exporta somente o payload do FlatPark.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
BIPE_GPG_HOMEDIR=${BIPE_GPG_HOMEDIR:-"$HOME/.local/share/bipe-release-signing"}
BIPE_GPG_KEY=${BIPE_GPG_KEY:-6C5D151C77B132C6F4D18FC05F6B9FFE309ADBD1}
export BIPE_GPG_HOMEDIR BIPE_GPG_KEY
gpg --homedir "$BIPE_GPG_HOMEDIR" --batch --list-secret-keys "$BIPE_GPG_KEY" >/dev/null
work=$(mktemp -d /tmp/bipe-release.XXXXXX)
trap 'rm -rf "$work"' EXIT
# O caminho oficial nunca reconstrói depois da revisão.
: "${BIPE_CANDIDATE_BUNDLE:?Use scripts/promover-candidato.py RUN_ID SHA256_APROVADO}"
: "${BIPE_REVIEW_FILE:?Falta o registro de revisão do candidato}"
/usr/bin/python3 - "$work/repo" <<'INIT'
import sys,gi
gi.require_version('OSTree','1.0')
from gi.repository import OSTree,Gio
repo=OSTree.Repo.new(Gio.File.new_for_path(sys.argv[1]))
repo.create(OSTree.RepoMode.ARCHIVE,None)
INIT
flatpak build-import-bundle --gpg-sign="$BIPE_GPG_KEY" --gpg-homedir="$BIPE_GPG_HOMEDIR" "$work/repo" "$BIPE_CANDIDATE_BUNDLE"
cp "$BIPE_REVIEW_FILE" "$work/review.json"
python3 - "$work" <<'HASH'
import hashlib,sys,shutil
from pathlib import Path
root=Path(sys.argv[1])
# Arquivos internos mutáveis do OSTree não são conteúdo distribuído.
(root/'repo/.lock').unlink(missing_ok=True)
for folder in ('repo/tmp','repo/state'):
    if (root/folder).exists(): shutil.rmtree(root/folder)
# Descarta comprovantes anteriores antes de gerar o novo manifesto completo.
for name in ('PUBLICATION.sha256','PUBLICATION.sha256.asc'):
    (root/name).unlink(missing_ok=True)
entries=[]
for path in sorted(root.rglob('*')):
    assert not path.is_symlink()
    if path.is_file():
        entries.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(root)))
(root/'PUBLICATION.sha256').write_text('\n'.join(entries)+'\n')
HASH
gpg --homedir "$BIPE_GPG_HOMEDIR" --batch --yes --local-user "$BIPE_GPG_KEY" --armor --detach-sign "$work/PUBLICATION.sha256"
mkdir -p "$root/dist"
python3 "$root/scripts/gerar-artefato-flatpark.py" "$work" "$root/dist/Bipe-linux-x86_64.tar.gz"
