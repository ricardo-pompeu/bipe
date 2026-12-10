#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
id=io.github.ricardo_pompeu.Bipe
scope=user
has_install() {
    flatpak info "$1" "$id//stable" >/dev/null 2>&1 || flatpak info "$1" "$id//master" >/dev/null 2>&1
}
if has_install --system; then
    if has_install --user; then
        echo 'Há duas instalações. Escolha em qual delas instalar o canal stable.' >&2
        exit 1
    fi
    scope=system
fi
flatpak remote-add "--$scope" --if-not-exists flatpark https://dl.flatpark.org/flatpark.flatpakrepo
url=$(flatpak remotes "--$scope" --columns=name,url | awk '$1=="flatpark" {print $2}')
[ "${url%/}" = https://dl.flatpark.org ] || { echo 'O remoto flatpark existente tem outro endereço.' >&2; exit 1; }
flatpak remote-info "--$scope" flatpark "$id/x86_64/stable" >/dev/null || {
    echo 'O Bipe stable ainda não está disponível neste remoto. Sua instalação foi preservada.' >&2
    exit 1
}
if flatpak info "--$scope" "$id/x86_64/stable" >/dev/null 2>&1; then
    origin=$(flatpak info "--$scope" --show-origin "$id/x86_64/stable")
    [ "$origin" = flatpark ] || { echo 'O canal stable existente pertence a outro remoto.' >&2; exit 1; }
    flatpak update "--$scope" "$id/x86_64/stable"
else
    flatpak install "--$scope" flatpark "$id/x86_64/stable"
fi
flatpak make-current "--$scope" "$id" stable
