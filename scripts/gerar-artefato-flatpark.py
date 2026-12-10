#!/usr/bin/python3
"""Exporta a aplicação da árvore OSTree da publicação já aprovada."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

import gi

gi.require_version('OSTree', '1.0')
from gi.repository import Gio, OSTree

APP_ID = 'io.github.ricardo_pompeu.Bipe'
ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    subprocess.run(['/usr/bin/python3', ROOT / 'scripts/verificar-publicacao.py',
                    args.site, ROOT / 'security/Bipe-signing-key.asc'], check=True)
    review = json.loads((args.site / 'review.json').read_text())
    assert review['decision'] == 'approved-for-signing'
    repo = OSTree.Repo.new(Gio.File.new_for_path(str(args.site.resolve() / 'repo')))
    repo.open(None)
    _, commit = repo.resolve_rev(f'app/{APP_ID}/x86_64/master', False)
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / 'tree'
        options = OSTree.RepoCheckoutAtOptions()
        options.mode = OSTree.RepoCheckoutMode.USER
        repo.checkout_at(options, -100, str(checkout), commit)
        files = checkout / 'files'
        assert os.access(files / 'bin/bipe', os.X_OK)
        assert (files / 'share/bipe/bipe/ui.py').is_file()
        with args.output.open('xb') as output:
            with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w') as archive:
                    for name in ['bin/bipe', 'share/bipe']:
                        archive.add(files / name, arcname=name)
    print(f"Bipe {review['version']} ({commit})")


if __name__ == '__main__':
    main()
