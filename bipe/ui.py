# SPDX-License-Identifier: GPL-3.0-or-later
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import logging
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, Gio, GLib
from . import APP_ID, APP_NAME, VERSION
from .core import Store, Cart, money, parse_money, parse_stock, change_due
from .receipt import Printer, render_pdf, receipt_lines


@contextmanager
def local_backup(file):
    # O portal pode conceder acesso apenas ao arquivo, sem os auxiliares do SQLite.
    with TemporaryDirectory(prefix='bipe-backup-') as directory:
        path = Path(directory) / 'backup.sqlite3'
        file.copy(Gio.File.new_for_path(str(path)), Gio.FileCopyFlags.NONE, None, None, None)
        yield path


def box(spacing=12, horizontal=False):
    return Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL, spacing=spacing)


def margins(widget, amount=18):
    for side in ('top', 'bottom', 'start', 'end'):
        getattr(widget, 'set_margin_' + side)(amount)
    return widget


def label(text, style=None, **kwargs):
    widget = Gtk.Label(label=text, **kwargs)
    if style:
        widget.add_css_class(style)
    return widget


def button(text, callback, style=None, icon=None):
    widget = Gtk.Button(label=text) if not icon else Gtk.Button(icon_name=icon, tooltip_text=text)
    if icon:
        widget.update_property([Gtk.AccessibleProperty.LABEL], [text])
    if style:
        widget.add_css_class(style)
    widget.connect('clicked', lambda *_: callback())
    return widget


def clear_list(widget):
    while widget.get_first_child():
        widget.remove(widget.get_first_child())


def scroll(child):
    return Gtk.ScrolledWindow(child=child, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)


class Window(Adw.ApplicationWindow):
    def __init__(self, app, store):
        super().__init__(application=app, title=APP_NAME, default_width=850, default_height=720)
        Gtk.IconTheme.get_for_display(self.get_display()).add_search_path(str(Path(__file__).parent / 'icons'))
        self.store = store
        self.cart = Cart()
        self.printer = Printer(store)
        self.checkout_open = False
        self.allow_close = False
        self.stack = Adw.ViewStack(vhomogeneous=False)
        self.toast = Adw.ToastOverlay()
        self.set_content(self.toast)
        self.set_size_request(360, 420)
        toolbar = Adw.ToolbarView()
        self.toast.set_child(toolbar)
        layout = box(0)
        toolbar.set_content(layout)
        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        menu = Gio.Menu()
        for title, action, handler in [('Vendas recentes', 'history', self.history), ('Preferências', 'preferences', self.preferences), ('Exportar backup', 'export', self.export_backup), ('Restaurar backup', 'restore', self.restore_backup), ('Sobre Bipe', 'about', self.about)]:
            act = Gio.SimpleAction.new(action, None)
            act.connect('activate', lambda *_, h=handler: h())
            self.add_action(act)
            menu.append(title, 'win.' + action)
        header.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=menu, tooltip_text='Menu principal'))
        toolbar.add_top_bar(header)
        switcher_bar = Adw.ViewSwitcherBar(stack=self.stack)
        toolbar.add_bottom_bar(switcher_bar)
        self.narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 560sp'))
        self.narrow.add_setter(header, 'title-widget', Adw.WindowTitle(title=APP_NAME))
        self.narrow.add_setter(switcher_bar, 'reveal', True)
        self.add_breakpoint(self.narrow)
        self.stock_banner = Adw.Banner()
        self.stock_banner.set_use_markup(False)
        self.stock_banner.set_button_label('Ver produtos')
        self.stock_banner.connect('button-clicked', lambda *_: self.show_stock_products())
        layout.append(self.stock_banner)
        layout.append(self.stack)
        self.stack.set_vexpand(True)
        self.build_sale()
        self.build_products()
        self.build_closing()
        self.stack.connect('notify::visible-child-name', self.page_changed)
        self.connect('close-request', self.close_requested)
        GLib.idle_add(self.focus_scan)
        self.auto_backup()
        self.backup_timer = GLib.timeout_add_seconds(900, self.auto_backup)
        self.closing_timer = GLib.timeout_add_seconds(60, self.closing_tick)

    def page_changed(self, *_):
        if self.stack.get_visible_child_name() == 'sell':
            self.focus_scan()
        elif self.stack.get_visible_child_name() == 'closing':
            self.refresh_closing()

    def notify(self, text):
        self.toast.add_toast(Adw.Toast(title=text))

    def error(self, text, error=None, parent=None):
        if error:
            logging.error('%s: %s', text, error)
        dialog = Adw.AlertDialog(heading=text, body=str(error) if isinstance(error, ValueError) else 'Seus dados foram preservados. Verifique o arquivo ou tente novamente.')
        dialog.add_response('close', 'Fechar')
        dialog.set_default_response('close')
        dialog.set_close_response('close')
        dialog.present(parent or self)

    def confirm(self, heading, body, action, callback):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response('cancel', 'Cancelar')
        dialog.add_response('yes', action)
        dialog.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response('cancel')
        dialog.set_close_response('cancel')
        dialog.connect('response', lambda _, response: callback() if response == 'yes' else None)
        dialog.present(self)

    def build_sale(self):
        content = margins(box(12), 18)
        clamp = Adw.Clamp(maximum_size=850, child=content)
        header = box(8)
        header.append(label('Nova venda', 'title-2', xalign=0))
        self.scan = Gtk.Entry(placeholder_text='Leia ou digite o código e pressione Enter', hexpand=True)
        self.scan.update_property([Gtk.AccessibleProperty.LABEL], ['Código de barras para adicionar à venda'])
        self.scan.connect('activate', self.scanned)
        header.append(self.scan)
        content.append(header)

        self.cart_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.cart_list.add_css_class('boxed-list')
        self.cart_list.set_valign(Gtk.Align.START)
        empty_cart = Adw.StatusPage(
            icon_name='tag-add-symbolic',
            title='Comece uma venda',
            description='Passe um produto no leitor ou digite o código acima.',
        )
        empty_view = Adw.BreakpointBin(child=empty_cart, height_request=96, width_request=180)
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-height: 280sp'))
        compact.connect('apply', lambda *_: empty_cart.add_css_class('compact'))
        compact.connect('unapply', lambda *_: empty_cart.remove_css_class('compact'))
        empty_view.add_breakpoint(compact)
        self.cart_views = Gtk.Stack(vexpand=True, vhomogeneous=False)
        self.cart_views.add_named(empty_view, 'empty')
        self.cart_views.add_named(scroll(self.cart_list), 'items')
        content.append(self.cart_views)

        footer = box(10)
        totals = box(horizontal=True)
        totals.append(label('Total', 'title-3', hexpand=True, xalign=0))
        self.total = label(money(0), 'title-1')
        totals.append(self.total)
        footer.append(totals)
        actions = box(6)
        self.cancel = button('Cancelar venda', self.cancel_sale, 'flat')
        self.cancel.set_sensitive(False)
        self.cancel.set_halign(Gtk.Align.CENTER)
        self.finish = button('Finalizar venda', self.checkout, 'suggested-action')
        self.finish.add_css_class('pill')
        self.finish.set_hexpand(True)
        self.finish.set_size_request(-1, 46)
        self.finish.set_sensitive(False)
        actions.append(self.finish)
        actions.append(self.cancel)
        footer.append(actions)
        content.append(footer)
        self.stack.add_titled_with_icon(clamp, 'sell', 'Vender', 'document-new-symbolic')

    def build_products(self):
        content = margins(box(16), 24)
        top = box(horizontal=True)
        self.search = Gtk.SearchEntry(placeholder_text='Pesquisar nome ou código', hexpand=True)
        self.search.connect('search-changed', lambda *_: self.refresh_products())
        top.append(self.search)
        add_product = button('Adicionar produto', self.product_dialog, 'suggested-action')
        add_icon = button('Adicionar produto', self.product_dialog, 'suggested-action', 'list-add-symbolic')
        add_icon.set_visible(False)
        top.append(add_product)
        top.append(add_icon)
        self.narrow.add_setter(add_product, 'visible', False)
        self.narrow.add_setter(add_icon, 'visible', True)
        content.append(top)
        self.product_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.product_list.add_css_class('boxed-list')
        self.product_list.set_valign(Gtk.Align.START)
        self.products_empty = Adw.StatusPage()
        self.product_views = Gtk.Stack(vexpand=True, vhomogeneous=False)
        self.product_views.add_named(self.products_empty, 'empty')
        self.product_views.add_named(scroll(self.product_list), 'list')
        content.append(self.product_views)
        self.stack.add_titled_with_icon(Adw.Clamp(maximum_size=850, child=content), 'products', 'Produtos', 'view-list-symbolic')
        self.refresh_products()

    def refresh_products(self):
        clear_list(self.product_list)
        products = self.store.products(self.search.get_text())
        limit = self.store.stock_warning_limit
        self.alert_date = date.today()
        warning_days = int(self.store.get('expiry_days', '7'))
        cutoff = (self.alert_date + timedelta(days=warning_days)).isoformat()
        products.sort(key=lambda p: not ((p.expiry and p.expiry <= cutoff) or
                                          (p.stock is not None and p.stock <= limit)))
        searching = bool(self.search.get_text().strip())
        self.products_empty.set_icon_name('system-search-symbolic' if searching else 'view-list-symbolic')
        self.products_empty.set_title('Nenhum produto encontrado' if searching else 'Seus produtos ficam aqui')
        self.products_empty.set_description(
            'Tente outro nome ou código.' if searching else
            'Cadastre um produto aqui ou leia seu código de barras durante uma venda.',
        )
        self.product_views.set_visible_child_name('list' if products else 'empty')
        for product in products:
            subtitle = product.barcode
            if product.stock is not None:
                subtitle += f' · Estoque: {product.stock} un.'
                if product.stock < 0:
                    subtitle += ' · Confira a quantidade'
                elif product.stock <= limit:
                    subtitle += ' · Poucas unidades'
            if product.expiry:
                expiry = date.fromisoformat(product.expiry)
                days = (expiry - self.alert_date).days
                subtitle += ' · Validade: ' + expiry.strftime('%d/%m/%Y')
                if days < 0:
                    subtitle += ' · Vencido'
                elif days <= warning_days:
                    subtitle += ' · Vence hoje' if days == 0 else ' · Próximo do vencimento'
            row = Adw.ActionRow(title=product.name, subtitle=subtitle)
            row.set_use_markup(False)
            row.add_suffix(label(money(product.price)))
            edit = button('Editar produto', lambda p=product: self.product_dialog(product=p), icon='document-edit-symbolic')
            edit.set_valign(Gtk.Align.CENTER)
            row.add_suffix(edit)
            if product.stock is not None and product.stock <= limit:
                indicator = Gtk.Image(icon_name='round-exclamation-symbolic', tooltip_text='Estoque baixo — confira a quantidade disponível')
                indicator.set_pixel_size(20)
                indicator.set_valign(Gtk.Align.CENTER)
                row.add_prefix(indicator)
            self.product_list.append(row)
        self.refresh_stock_warning()

    def show_stock_products(self):
        self.search.set_text('')
        self.stack.set_visible_child_name('products')

    def refresh_stock_warning(self):
        products = self.store.low_stock_products()
        cutoff = date.today() + timedelta(days=int(self.store.get('expiry_days', '7')))
        count = self.store.db.execute('SELECT count(*) FROM products WHERE expiry <= ?', (cutoff.isoformat(),)).fetchone()[0]
        self.stock_banner.set_revealed(bool(products or count))
        if count:
            alerts = [f'Validade a conferir: {count}'] + ([f'Estoque baixo: {len(products)}'] if products else [])
            self.stock_banner.set_title(' · '.join(alerts))
            return
        if len(products) == 1:
            product = products[0]
            name = product.name if len(product.name) <= 45 else product.name[:44] + '…'
            self.stock_banner.set_title(f'Confira o estoque: {name} ({product.stock} un.)')
        elif products:
            self.stock_banner.set_title(f'Confira o estoque de {len(products)} produtos.')

    def focus_scan(self):
        if not self.checkout_open and self.stack.get_visible_child_name() == 'sell':
            self.scan.grab_focus()
        return False

    def scanned(self, entry):
        code = entry.get_text().strip()
        if not code:
            return
        try:
            product = self.store.product(code)
            entry.set_text('')
            if product:
                self.add_product(product)
            else:
                self.product_dialog(barcode=code, add=True)
        except Exception as error:
            self.error('Não foi possível adicionar o produto', error)

    def add_product(self, product):
        self.cart.add(product)
        self.refresh_cart()
        self.focus_scan()

    def refresh_cart(self):
        clear_list(self.cart_list)
        for item in self.cart.items.values():
            row = Adw.ActionRow(title=item.name, subtitle=f'{money(item.price)} un. · Subtotal {money(item.subtotal)}')
            row.set_use_markup(False)
            row.set_title_lines(2)
            controls = box(4, horizontal=True)
            controls.set_valign(Gtk.Align.CENTER)
            controls.append(button('Diminuir quantidade de ' + item.name, lambda i=item: self.change_quantity(i.product_id, -1), icon='list-remove-symbolic'))
            controls.append(label(str(item.quantity), width_chars=3))
            controls.append(button('Aumentar quantidade de ' + item.name, lambda i=item: self.change_quantity(i.product_id, 1), icon='list-add-symbolic'))
            controls.append(button('Remover ' + item.name, lambda i=item: self.remove_item(i.product_id), 'flat', 'user-trash-symbolic'))
            row.add_suffix(controls)
            self.cart_list.append(row)
        self.cart_views.set_visible_child_name('items' if self.cart.items else 'empty')
        self.total.set_label(money(self.cart.total))
        self.finish.set_sensitive(bool(self.cart.items))
        self.cancel.set_sensitive(bool(self.cart.items))

    def change_quantity(self, product_id, delta):
        try:
            self.cart.change(product_id, delta)
            self.refresh_cart()
            self.focus_scan()
        except ValueError as error:
            self.notify(str(error))

    def remove_item(self, product_id):
        self.cart.items.pop(product_id, None)
        self.refresh_cart()
        self.focus_scan()

    def cancel_sale(self):
        self.confirm('Cancelar esta venda?', 'Os produtos desta compra serão removidos.', 'Cancelar venda', self.clear_cart)

    def clear_cart(self):
        self.cart.clear()
        self.refresh_cart()
        self.focus_scan()

    def form_dialog(self, title, width=460, scrollable=False):
        dialog = Adw.Dialog(title=title, content_width=width)
        body = Adw.ToolbarView()
        body.add_top_bar(Adw.HeaderBar())
        inner = margins(box(18), 24)
        if scrollable:
            body.set_content(Gtk.ScrolledWindow(child=inner, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                           propagate_natural_height=True, max_content_height=520))
        else:
            body.set_content(inner)
        dialog.set_child(body)
        return dialog, inner

    def dialog_actions(self, dialog, primary, message=None):
        footer = margins(box(8), 12)
        if message is not None:
            footer.append(message)
        actions = box(8, horizontal=True)
        actions.set_halign(Gtk.Align.END)
        actions.append(button('Cancelar', dialog.close))
        actions.append(primary)
        footer.append(actions)
        dialog.get_child().add_bottom_bar(footer)

    def product_dialog(self, barcode='', product=None, add=False):
        dialog, inner = self.form_dialog('Editar produto' if product else 'Cadastrar produto', scrollable=True)
        group = Adw.PreferencesGroup()
        code = Adw.EntryRow(title='Código de barras', text=product.barcode if product else barcode)
        name = Adw.EntryRow(title='Nome do produto', text=product.name if product else '')
        price = Adw.EntryRow(title='Preço de venda (R$)', text=f'{product.price // 100},{product.price % 100:02d}' if product else '')
        price.set_input_purpose(Gtk.InputPurpose.NUMBER)
        for entry in (code, name, price):
            group.add(entry)
        inner.append(group)
        stock_group = Adw.PreferencesGroup(title='Estoque (opcional)')
        quantity = Adw.EntryRow(title='Quantidade disponível', text=str(product.stock) if product and product.stock is not None else '')
        quantity.set_input_purpose(Gtk.InputPurpose.NUMBER)
        stock_group.set_description('Deixe vazio para não acompanhar. Ao informar uma quantidade, as vendas passam a descontá-la.')
        stock_group.add(quantity)
        inner.append(stock_group)
        expiry_group = Adw.PreferencesGroup(title='Validade (opcional)')
        expiry = Adw.EntryRow(title='Data de validade (DD/MM/AAAA)')
        if product and product.expiry:
            expiry.set_text(date.fromisoformat(product.expiry).strftime('%d/%m/%Y'))
        expiry_group.add(expiry)
        inner.append(expiry_group)
        error_label = label('', 'error', wrap=True)
        error_label.set_visible(False)
        def save():
            try:
                try:
                    value = expiry.get_text().strip()
                    expires = datetime.strptime(value, '%d/%m/%Y').date().isoformat() if value else None
                except ValueError:
                    raise ValueError('Informe uma data válida no formato DD/MM/AAAA.')
                saved = self.store.save_product(code.get_text(), name.get_text(), parse_money(price.get_text()), product.id if product else None,
                    stock=parse_stock(quantity.get_text()), expiry=expires)
                self.refresh_products()
                if add:
                    self.add_product(saved)
                else:
                    self.notify('Produto salvo')
                dialog.close()
            except (ValueError, sqlite3.Error) as error:
                error_label.set_visible(True)
                error_label.set_label(str(error) if isinstance(error, ValueError) else 'Não foi possível salvar. Verifique o espaço disponível e tente novamente.')
        self.dialog_actions(dialog, button('Salvar e adicionar' if add else 'Salvar', save, 'suggested-action'),
                            error_label)
        code.connect('entry-activated', lambda *_: name.grab_focus())
        name.connect('entry-activated', lambda *_: price.grab_focus())
        price.connect('entry-activated', lambda *_: save())
        quantity.connect('entry-activated', lambda *_: save())
        dialog.connect('closed', lambda *_: self.focus_scan())
        dialog.present(self)
        (name if barcode else code).grab_focus()

    def checkout(self):
        if self.checkout_open or not self.cart.items:
            return
        self.checkout_open = True
        dialog, inner = self.form_dialog('Finalizar venda', scrollable=True)
        inner.append(label('Total: ' + money(self.cart.total), 'title-1'))
        group = Adw.PreferencesGroup()
        method = Adw.ComboRow(title='Pagamento', model=Gtk.StringList.new(['Dinheiro', 'PIX', 'Cartão']))
        received = Adw.EntryRow(title='Recebido (R$, opcional)')
        received.set_input_purpose(Gtk.InputPurpose.NUMBER)
        group.add(method)
        group.add(received)
        inner.append(group)
        change = label('Troco: ' + money(0), 'title-3')
        inner.append(change)
        warning = label('', 'error', wrap=True)
        warning.set_visible(False)
        auto_print = self.store.get('auto_print', '0') == '1'
        done = button('Concluir e imprimir' if auto_print else 'Concluir venda', lambda: complete(), 'suggested-action')
        self.dialog_actions(dialog, done, warning)
        if auto_print:
            inner.append(label('O comprovante será enviado à térmica ao concluir a venda.', 'dim-label', wrap=True))
        def update(*_):
            cash = method.get_selected() == 0
            received.set_visible(cash)
            change.set_visible(cash)
            try:
                value = parse_money(received.get_text()) if cash and received.get_text().strip() else None
                change.set_label('Troco: ' + money(change_due(self.cart.total, value)))
                warning.set_visible(False)
                done.set_sensitive(True)
            except ValueError as error:
                warning.set_label(str(error))
                warning.set_visible(True)
                done.set_sensitive(False)
        received.connect('changed', update)
        method.connect('notify::selected', update)
        committed = False
        def complete():
            nonlocal committed
            if committed:
                return
            done.set_sensitive(False)
            try:
                payment = ['Dinheiro', 'PIX', 'Cartão'][method.get_selected()]
                value = parse_money(received.get_text()) if payment == 'Dinheiro' and received.get_text().strip() else None
                sale_id = self.store.checkout(self.cart, payment, value)
            except (ValueError, sqlite3.Error) as error:
                warning.set_label(str(error) if isinstance(error, ValueError) else 'Não foi possível salvar a venda. Tente novamente; a compra continua aqui.')
                warning.set_visible(True)
                done.set_sensitive(True)
                return
            committed = True
            self.cart.clear()
            self.refresh_cart()
            dialog.close()
            self.refresh_closing()
            self.refresh_products()
            self.show_receipt(sale_id, print_now=auto_print, just_completed=True)
        def closed(*_):
            self.checkout_open = False
            self.focus_scan()
        dialog.connect('closed', closed)
        dialog.present(self)

    def receipt_path(self, sale):
        # Cache regenerável; o registro permanente é a venda no banco.
        path = Path(GLib.get_user_cache_dir()) / APP_ID / f"venda-{sale['id']:06d}.pdf"
        return render_pdf(sale, path, int(self.store.get('width', '80')))

    def show_receipt(self, sale_id, print_now=False, just_completed=False):
        sale = self.store.sale(sale_id)
        dialog, inner = self.form_dialog(f'Venda {sale_id:06d}', 520)
        dialog.set_size_request(320, 320)
        text = label('\n'.join(receipt_lines(sale)), 'monospace', selectable=True, wrap=True, xalign=0)
        text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        pane = scroll(text)
        pane.set_min_content_height(140)
        pane.set_max_content_height(320)
        inner.append(pane)
        status = label('Venda salva.', 'dim-label', wrap=True)
        inner.append(status)
        actions = box(8, horizontal=True)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 420sp'))
        narrow.add_setter(actions, 'orientation', Gtk.Orientation.VERTICAL)
        dialog.add_breakpoint(narrow)
        inner.append(actions)
        def print_receipt(automatic=False):
            printing.set_sensitive(False)
            status.set_label('Preparando impressão…')
            def printed(error):
                printing.set_sensitive(True)
                status.set_label('A venda está salva. A impressão não foi concluída; tente novamente ou salve o PDF.' if error else 'Comprovante enviado ao sistema de impressão.')
                if error:
                    if isinstance(error, (ValueError, OSError)):
                        status.set_label(f'A venda está salva. {error}')
                    logging.warning('Impressão não concluída: %s', error)
            try:
                self.printer.print_receipt(self, sale, lambda: self.receipt_path(sale), printed, direct_only=automatic)
            except Exception as error:
                printed(error)
        printing = button('Imprimir', print_receipt, 'suggested-action')
        actions.append(printing)
        actions.append(button('Salvar PDF', lambda: self.save_pdf(sale)))
        actions.append(button('Visualizar PDF', lambda: self.preview_pdf(sale)))
        inner.append(button('Nova venda' if just_completed else 'Fechar', dialog.close, 'flat'))
        dialog.present(self)
        if print_now:
            print_receipt(automatic=True)

    def preview_pdf(self, sale):
        try:
            path = self.receipt_path(sale)
            launcher = Gtk.FileLauncher(file=Gio.File.new_for_path(str(path)))
            def launched(obj, result):
                try:
                    obj.launch_finish(result)
                except GLib.Error as error:
                    self.error('Não foi possível abrir o PDF', error)
            launcher.launch(self, None, launched)
        except Exception as error:
            self.error('Não foi possível gerar o comprovante', error)

    def choose_file(self, title, save, suggested, callback):
        chooser = Gtk.FileDialog(title=title)
        if suggested:
            chooser.set_initial_name(suggested)
        def chosen(obj, result):
            try:
                file = obj.save_finish(result) if save else obj.open_finish(result)
                callback(file)
            except GLib.Error as error:
                if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                    self.error('Não foi possível acessar o arquivo', error)
            except Exception as error:
                self.error('Não foi possível concluir a operação', error)
        if save:
            chooser.save(self, None, chosen)
        else:
            chooser.open(self, None, chosen)

    def save_pdf(self, sale):
        def save(file):
            source = Gio.File.new_for_path(str(self.receipt_path(sale)))
            source.copy(file, Gio.FileCopyFlags.OVERWRITE, None, None, None)
            self.notify('Comprovante PDF salvo')
        self.choose_file('Salvar comprovante', True, f"venda-{sale['id']:06d}.pdf", save)

    def history(self):
        dialog, inner = self.form_dialog('Vendas recentes', 540)
        rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        rows.add_css_class('boxed-list')
        rows.set_valign(Gtk.Align.START)
        offset = 0
        def load():
            nonlocal offset
            sales = self.store.recent(limit=50, offset=offset)
            for sale in sales:
                date = datetime.fromisoformat(sale['created']).strftime('%d/%m/%Y às %H:%M')
                row = Adw.ActionRow(title=f"Venda {sale['id']:06d} · {money(sale['total'])}", subtitle=date, activatable=True)
                row.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
                row.connect('activated', lambda _, i=sale['id']: self.show_receipt(i))
                rows.append(row)
            offset += len(sales)
            more.set_visible(len(sales) == 50)
            views.set_visible_child_name('list' if offset else 'empty')
        pane = scroll(rows)
        pane.set_min_content_height(240)
        views = Gtk.Stack(vhomogeneous=False)
        views.add_named(pane, 'list')
        views.add_named(Adw.StatusPage(icon_name='document-open-recent-symbolic',
                                      title='Nenhuma venda ainda',
                                      description='As vendas concluídas aparecem aqui.'), 'empty')
        inner.append(views)
        more = button('Carregar mais vendas', load)
        inner.append(more)
        load()
        dialog.present(self)

    def build_closing(self):
        content = margins(box(12), 18)
        title = box(8, horizontal=True)
        title.append(label('Fechamento de caixa', 'title-2', xalign=0, hexpand=True, wrap=True))
        self.closing_day = datetime.now().date()
        self.closing_follow_today = True
        self.closing_date_button = button('Hoje', self.choose_closing_day)
        self.closing_date_button.set_tooltip_text('Consultar outro dia')
        self.closing_date_button.set_valign(Gtk.Align.CENTER)
        title.append(self.closing_date_button)
        content.append(title)
        totals = Adw.PreferencesGroup()
        content.append(totals)
        self.closing_sales = Adw.ActionRow(title='Unidades vendidas')
        self.closing_sales_value = label('', 'title-2')
        self.closing_sales.add_suffix(self.closing_sales_value)
        totals.add(self.closing_sales)
        self.closing_amount = Adw.ActionRow(title='Total vendido no dia')
        self.closing_amount_value = label(money(0), 'title-2')
        self.closing_amount.add_suffix(self.closing_amount_value)
        totals.add(self.closing_amount)
        self.closing_products = Adw.PreferencesGroup(title='Produtos mais vendidos', description='Quantidades e valores registrados nas vendas do dia.')
        self.closing_product_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.closing_product_list.add_css_class('boxed-list')
        self.closing_products.add(self.closing_product_list)
        content.append(self.closing_products)
        pane = scroll(Adw.Clamp(maximum_size=850, child=content))
        self.stack.add_titled_with_icon(pane, 'closing', 'Fechamento', 'document-open-recent-symbolic')
        self.refresh_closing()

    def closing_tick(self):
        if self.alert_date != date.today():
            self.refresh_products()
        if self.stack.get_visible_child_name() == 'closing':
            self.refresh_closing()
        return True

    def choose_closing_day(self):
        dialog, inner = self.form_dialog('Consultar outro dia', 360)
        calendar = Gtk.Calendar()
        day = self.closing_day
        calendar.select_day(GLib.DateTime.new_local(day.year, day.month, day.day, 12, 0, 0))
        inner.append(calendar)
        def apply(today=False):
            if today:
                self.closing_day = datetime.now().date()
            else:
                self.closing_day = datetime.fromisoformat(calendar.get_date().format('%Y-%m-%d')).date()
            self.closing_follow_today = self.closing_day == datetime.now().date()
            self.refresh_closing()
            dialog.close()
        if not self.closing_follow_today:
            inner.append(button('Voltar para hoje', lambda: apply(True), 'flat'))
        self.dialog_actions(dialog, button('Ver este dia', apply, 'suggested-action'))
        dialog.present(self)

    def refresh_closing(self):
        if not hasattr(self, 'closing_products'):
            return
        today = datetime.now().date()
        if self.closing_follow_today:
            self.closing_day = today
        day = self.closing_day
        self.closing_date_button.set_label('Hoje' if day == today else day.strftime('%d/%m/%Y'))
        summary = self.store.daily_summary(day.isoformat())
        self.closing_sales_value.set_label(str(summary['quantity']))
        self.closing_amount_value.set_label(money(summary['total']))
        kinds, sales = len(summary['products']), summary['sales_count']
        product_text = 'produto' if kinds == 1 else 'produtos diferentes'
        sale_text = 'venda' if sales == 1 else 'vendas'
        self.closing_sales.set_subtitle(f'{kinds} {product_text} · {sales} {sale_text}')
        clear_list(self.closing_product_list)
        if not summary['products']:
            empty = Adw.ActionRow(title='Nenhum produto vendido neste dia', subtitle='As vendas concluídas aparecerão aqui automaticamente.')
            self.closing_product_list.append(empty)
        for index, product in enumerate(summary['products'], 1):
            calculation = ' + '.join(f'{quantity} × {money(price)}' for price, quantity in sorted(product['prices'].items()))
            row = Adw.ActionRow(title=f"{index}. {product['name']}", subtitle=calculation)
            row.set_use_markup(False)
            row.set_subtitle_lines(0)
            row.add_suffix(label(money(product['total']), 'heading'))
            self.closing_product_list.append(row)

    def preferences(self):
        dialog = Adw.PreferencesDialog(title='Preferências')
        page = Adw.PreferencesPage(title='Geral', icon_name='preferences-system-symbolic')
        dialog.add(page)
        printing_page = Adw.PreferencesPage(title='Impressora', icon_name='printer-symbolic')
        dialog.add(printing_page)
        group = Adw.PreferencesGroup(title='Estabelecimento')
        name = Adw.EntryRow(title='Nome da loja', text=self.store.get('store', 'Meu estabelecimento'))
        footer = Adw.EntryRow(title='Rodapé do comprovante (opcional)', text=self.store.get('footer', 'Obrigado pela preferência!'))
        group.add(name)
        group.add(footer)
        page.add(group)
        stock_group = Adw.PreferencesGroup(title='Estoque', description='O mesmo limite vale para todos os produtos com quantidade informada.')
        stock_limit = Adw.SpinRow(title='Avisar quando restarem',
            adjustment=Gtk.Adjustment(lower=0, upper=999999999, step_increment=1, page_increment=5),
            digits=0, numeric=True)
        stock_limit.set_value(self.store.stock_warning_limit)
        stock_group.add(stock_limit)
        page.add(stock_group)
        validity = Adw.PreferencesGroup(title='Validade')
        days = Adw.SpinRow(title='Avisar com antecedência (dias)', adjustment=Gtk.Adjustment(lower=0, upper=3650, step_increment=1), digits=0, numeric=True)
        days.set_value(int(self.store.get('expiry_days', '7')))
        validity.add(days)
        page.add(validity)
        printer_group = Adw.PreferencesGroup(title='Impressão de comprovantes',
            description='Selecione uma impressora térmica configurada no Linux ou use o diálogo do sistema.')
        auto = Adw.SwitchRow(title='Imprimir ao concluir a venda', subtitle='Envia uma via diretamente à térmica selecionada.', active=self.store.get('auto_print', '0') == '1')
        printer_group.add(auto)
        choices = ['auto', 'system']
        destination = Adw.ComboRow(title='Impressora dos comprovantes')
        printer_group.add(destination)
        detection = Adw.ActionRow(title='Impressoras locais')
        printer_group.add(detection)
        saved = self.store.get('local_printer', 'auto')

        def update_options(queues, preferred):
            labels = ['Detecção automática', 'Diálogo do sistema']
            choices[:] = ['auto', 'system']
            for queue in queues:
                choices.append(queue.name)
                labels.append(f'{queue.name} · {queue.width} mm' + ('' if queue.ready else ' · pausada'))
            if preferred not in choices:
                choices.append(preferred)
                labels.append(f'{preferred} · indisponível')
            destination.set_model(Gtk.StringList.new(labels))
            destination.set_selected(choices.index(preferred))

        def detect():
            detection.set_subtitle('Procurando…')
            refresh.set_sensitive(False)
            def detected(queues, error):
                refresh.set_sensitive(True)
                preferred = choices[destination.get_selected()]
                update_options(queues or [], preferred)
                if error:
                    detection.set_subtitle('Serviço de impressão local indisponível.')
                elif queues:
                    detection.set_subtitle(' · '.join(f'{q.name}: {q.width} mm' for q in queues))
                else:
                    detection.set_subtitle('Nenhuma térmica compatível encontrada. Confira as impressoras do Linux.')
            self.printer.detect(detected)

        update_options([], saved)
        refresh = button('Atualizar lista de impressoras', detect, 'flat', 'view-refresh-symbolic')
        refresh.set_valign(Gtk.Align.CENTER)
        detection.add_suffix(refresh)
        cut = Adw.SwitchRow(title='Corte automático na POS-80', subtitle='Envia o comando de corte ao final do comprovante na POS-80 USB.', active=self.store.get('auto_cut', '1') == '1')
        printer_group.add(cut)
        width = Adw.ComboRow(title='Largura da bobina', model=Gtk.StringList.new(['58 mm', '80 mm']), selected=0 if self.store.get('width', '80') == '58' else 1)
        paper_group = Adw.PreferencesGroup(title='Comprovante em PDF')
        paper_group.add(width)

        def configure_system():
            def configured(error):
                if error:
                    self.error('Impressora não configurada', error, dialog)
                else:
                    system_row.set_subtitle('Impressora do sistema selecionada.')
            self.printer.configure(self, configured)

        def test_print():
            sale = {'id': 0, 'created': datetime.now().astimezone().isoformat(), 'store': name.get_text() or 'Meu estabelecimento', 'footer': 'TESTE DE IMPRESSÃO — sem venda registrada', 'total': 750, 'payment': 'Dinheiro', 'received': 1000, 'change_value': 250, 'items': [{'name': 'Produto de teste', 'price': 750, 'quantity': 1}]}
            def test_pdf():
                path = Path(GLib.get_user_cache_dir()) / APP_ID / 'teste.pdf'
                return render_pdf(sale, path, 58 if width.get_selected() == 0 else 80)

            def printed(error):
                test_row.set_sensitive(True)
                if error is None:
                    test_row.set_subtitle('O teste foi enviado à fila.')
                else:
                    logging.warning('Teste de impressão: %s', error)
                    test_row.set_subtitle(str(error) if isinstance(error, ValueError) else
                                          'Não foi possível enviar o teste. Verifique a impressora.')

            test_row.set_sensitive(False)
            test_row.set_subtitle('Enviando teste…')
            try:
                self.printer.print_receipt(self, sale, test_pdf, printed,
                                           choice=choices[destination.get_selected()], cut_enabled=cut.get_active())
            except Exception as error:
                printed(error)

        actions = Adw.PreferencesGroup(title='Configuração e teste')
        system_row = self.preference_action('Configurar diálogo do sistema', 'preferences-system-symbolic', configure_system)
        actions.add(system_row)
        test_row = self.preference_action('Testar impressão', 'document-print-symbolic', test_print)
        actions.add(test_row)
        for section in (printer_group, paper_group, actions):
            printing_page.add(section)

        data_page = Adw.PreferencesPage(title='Dados', icon_name='document-save-symbolic')
        data = Adw.PreferencesGroup(title='Cópias de segurança',
            description='O Bipe guarda até dez cópias automáticas. Exporte uma cópia para guardá-la em outro local.')
        data.add(self.preference_action('Exportar backup', 'document-save-symbolic', self.export_backup))
        data.add(self.preference_action('Restaurar backup', 'document-revert-symbolic', self.restore_backup))
        data_page.add(data)
        dialog.add(data_page)

        def save():
            try:
                if not stock_limit.get_value().is_integer():
                    raise ValueError('Informe um limite de estoque inteiro.')
                if not days.get_value().is_integer():
                    raise ValueError('Informe a antecedência do alerta em dias inteiros.')
                if auto.get_active() and choices[destination.get_selected()] == 'system':
                    raise ValueError('Selecione uma térmica ou a detecção automática para imprimir diretamente.')
                self.store.configure(auto_print=int(auto.get_active()), expiry_days=int(days.get_value()), stock_warning_limit=int(stock_limit.get_value()), store=name.get_text().strip()[:200] or 'Meu estabelecimento', footer=footer.get_text().strip()[:300], local_printer=choices[destination.get_selected()], auto_cut=int(cut.get_active()), width=58 if width.get_selected() == 0 else 80)
                self.printer.set_paper(58 if width.get_selected() == 0 else 80)
                self.refresh_products()
                self.notify('Preferências salvas')
                dialog.close()
            except (ValueError, sqlite3.Error) as error:
                self.error('Não foi possível salvar as preferências', error, dialog)
        save_button = button('Salvar preferências', save, 'suggested-action')
        group.set_header_suffix(save_button)
        printer_group.set_header_suffix(button('Salvar preferências', save, 'suggested-action'))
        dialog.present(self)
        detect()

    def preference_action(self, title, icon, callback):
        row = Adw.ActionRow(title=title, activatable=True)
        row.add_prefix(Gtk.Image(icon_name=icon))
        row.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
        row.connect('activated', lambda *_: callback())
        return row

    def export_backup(self):
        def export(file):
            with TemporaryDirectory(prefix='bipe-backup-') as directory:
                path = Path(directory) / 'backup.sqlite3'
                self.store.backup(path)
                Gio.File.new_for_path(str(path)).copy(file, Gio.FileCopyFlags.OVERWRITE, None, None, None)
            self.notify('Backup exportado')
        self.choose_file('Exportar backup', True, 'bipe-' + datetime.now().strftime('%Y-%m-%d-%H%M%S') + '.sqlite3', export)

    def restore_backup(self):
        def selected(file):
            self.confirm('Restaurar este backup?', 'Os dados serão substituídos pelo backup. Uma cópia dos dados atuais será preservada. A venda em andamento será descartada.', 'Restaurar backup', lambda: restore(file))
        def restore(file):
            try:
                with local_backup(file) as path:
                    self.store.restore(path)
                self.printer = Printer(self.store)
                self.clear_cart()
                self.refresh_products()
                self.refresh_closing()
                self.notify('Backup restaurado')
            except Exception as error:
                self.error('Não foi possível restaurar o backup', error)
        self.choose_file('Restaurar backup', False, None, selected)

    def auto_backup(self):
        try:
            self.store.auto_backup()
        except (sqlite3.Error, OSError) as error:
            logging.error('Backup automático: %s', error)
            self.notify('Não foi possível criar o backup. Exporte uma cópia pelo menu.')
        return True

    def close_requested(self, *_):
        if self.allow_close:
            return False
        if self.cart.items:
            def discard():
                self.allow_close = True
                self.close()
            self.confirm('Fechar com uma venda em andamento?', 'Esta compra ainda não foi concluída. Os produtos desta venda serão descartados.', 'Descartar e fechar', discard)
            return True
        return False

    def about(self):
        Adw.AboutDialog(application_name=APP_NAME, application_icon=APP_ID, version=VERSION, developer_name='Ricardo Pompeu', license_type=Gtk.License.GPL_3_0, comments='Um caixa simples, local e sem complicação.\nEmite comprovantes não fiscais.').present(self)


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.store = None

    def do_activate(self):
        if self.get_active_window():
            self.get_active_window().present()
            return
        path = Path(GLib.get_user_data_dir()) / APP_ID / 'caixa.sqlite3'
        try:
            if self.store:
                self.store.close()
                self.store = None
            self.store = Store(path)
        except Exception as error:
            logging.exception('Não foi possível abrir o banco')
            window = Adw.ApplicationWindow(application=self, title=APP_NAME, default_width=520, default_height=420)
            body = box()
            body.append(Adw.HeaderBar())
            page = Adw.StatusPage(title='Não foi possível abrir seus dados', icon_name='dialog-warning-symbolic', description='Os arquivos originais foram preservados. Você pode restaurar uma cópia de segurança ou tentar abrir novamente.')
            actions = box()
            def restore():
                chooser = Gtk.FileDialog(title='Selecionar backup para recuperação')
                def chosen(obj, result):
                    try:
                        file = obj.open_finish(result)
                        with local_backup(file) as source:
                            with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as check:
                                Store.validate_backup(check)
                        confirm = Adw.AlertDialog(heading='Recuperar a partir deste backup?', body='O banco atual e seus arquivos auxiliares serão preservados antes da recuperação.')
                        confirm.add_response('cancel', 'Voltar')
                        confirm.add_response('restore', 'Recuperar dados')
                        confirm.set_close_response('cancel')
                        def confirmed(_, response):
                            if response != 'restore':
                                return
                            try:
                                import shutil
                                with local_backup(file) as source:
                                    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as source_db:
                                        Store.validate_backup(source_db)
                                        recovery = path.parent / ('dados-preservados-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
                                        recovery.mkdir(mode=0o700)
                                        for suffix in ('', '-wal', '-shm'):
                                            original = Path(str(path) + suffix)
                                            if original.exists():
                                                shutil.move(str(original), recovery / original.name)
                                        with closing(sqlite3.connect(path)) as target:
                                            source_db.backup(target)
                                window.destroy()
                                self.activate()
                            except Exception:
                                page.set_description('Não foi possível recuperar. Seus arquivos foram preservados. Verifique o espaço em disco e tente novamente.')
                        confirm.connect('response', confirmed)
                        confirm.present(window)
                    except Exception:
                        page.set_description('O arquivo selecionado não pôde ser aberto como backup válido. Seus dados continuam preservados.')
                chooser.open(window, None, chosen)
            actions.append(button('Restaurar backup', restore, 'suggested-action'))
            actions.append(button('Tentar novamente', lambda: (window.destroy(), self.activate())))
            page.set_child(actions)
            body.append(page)
            window.set_content(body)
            window.present()
            return
        Window(self, self.store).present()

    def do_shutdown(self):
        if self.store:
            try:
                self.store.auto_backup()
            except Exception:
                logging.exception('Backup ao encerrar')
            self.store.close()
        Adw.Application.do_shutdown(self)


def main():
    import sys
    logging.basicConfig(level=logging.WARNING)
    return Application().run(sys.argv)
