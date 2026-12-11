"""Bipe — PDV local para GNOME."""
import os

APP_ID = 'io.github.ricardo_pompeu.Bipe'
VERSION = '0.7.0'
APP_NAME = 'Bipe'
if os.environ.get('FLATPAK_ID') == APP_ID + '.Devel':
    APP_ID += '.Devel'
    APP_NAME = 'Bipe (Desenvolvimento)'
