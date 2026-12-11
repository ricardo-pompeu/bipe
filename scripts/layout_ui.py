#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Confere a venda em janela baixa com dados temporários, sem imprimir."""
from pathlib import Path
import os
import sys
import tempfile
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix='bipe-layout-') as temporary:
    os.environ['XDG_DATA_HOME'] = temporary + '/data'
    os.environ['XDG_CACHE_HOME'] = temporary + '/cache'
    from bipe.ui import Application
    from gi.repository import Gio, GLib, Gtk
    app = Application()
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    errors = []
    paintable = None
    def step(callback):
        def run():
            try:
                callback()
            except BaseException as exc:
                errors.append(exc)
                traceback.print_exc()
                app.quit()
            return False
        GLib.timeout_add(600, run)
    def start():
        global paintable
        w = app.get_active_window()
        paintable = Gtk.WidgetPaintable.new(w)
        w.store.save_product('test', 'Produto de teste', 750, stock=5)
        w.refresh_products()
        assert Gtk.IconTheme.get_for_display(w.get_display()).has_icon('round-exclamation-symbolic')
        assert Gtk.IconTheme.get_for_display(w.get_display()).has_icon('tag-add-symbolic')
        assert w.finish.has_css_class('pill')
        w.set_default_size(850, 720)
        step(intro)
    def intro():
        capture('intro')
        app.get_active_window().stack.set_visible_child_name('products')
        step(products)
    def products():
        capture('stock')
        w = app.get_active_window()
        w.stack.set_visible_child_name('sell')
        w.set_default_size(850, 490)
        step(empty)
    def check(name):
        w = app.get_active_window()
        assert w.get_height() <= 490, w.get_height()
        for widget in (w.scan, w.total, w.finish, w.cancel):
            ok, bounds = widget.compute_bounds(w)
            assert ok and bounds.get_y() >= 0 and bounds.get_y() + bounds.get_height() <= w.get_height(), (name, widget, bounds)
            assert bounds.get_height() >= 20
        assert w.cart_views.get_height() >= 50
        capture(name)
    def capture(name):
        w = app.get_active_window()
        snapshot = Gtk.Snapshot()
        paintable.snapshot(snapshot, w.get_width(), w.get_height())
        texture = w.get_renderer().render_texture(snapshot.to_node(), None)
        texture.save_to_png('/tmp/bipe-sale-' + name + '.png')
    def empty():
        check('empty')
        w = app.get_active_window()
        for i in range(12):
            w.cart.add(w.store.save_product(str(i), 'Produto ' + str(i), 750))
        w.refresh_cart()
        w.set_default_size(640, 420)
        step(populated)
    def populated():
        check('populated')
        w = app.get_active_window()
        w.set_default_size(390, 490)
        step(narrow)
    def narrow():
        check('narrow')
        w = app.get_active_window()
        assert w.get_width() <= 390, w.get_width()
        assert w.get_current_breakpoint() == w.narrow
        w.cart.clear()
        app.quit()
        print('PASS: leitor, total e ações visíveis em 850×490, 640×420 e 390×490, com aviso e lista rolável.')
    step(start)
    app.run([])
    if errors:
        raise SystemExit(1)
