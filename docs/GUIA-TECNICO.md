# Guia técnico do Bipe

![Ícone do Bipe](../data/bipe-icon-preview.png)

Antes chamado Caixa Simples, Bipe é uma referência ao som do registro de produtos. A versão 0.4.0 usa o identificador Flatpak definitivo do Bipe. Para trazer os dados da instalação anterior, siga o [guia de migração](../INSTALACAO.md#migrar-uma-instalação-anterior).

PDV nativo para GNOME, em Python, GTK 4, Libadwaita e SQLite. Funciona localmente, sem servidor, conta ou internet. Licença GPL-3.0-or-later.

## Usar

Abra **Vender** e passe o produto no leitor USB em modo teclado/HID, com Enter ao final. Um código novo abre o cadastro de nome e preço. Leituras repetidas aumentam a quantidade. Também é possível digitar o código e pressionar Enter.

Em **Produtos**, pesquise por nome ou código e use o lápis para editar. O preço novo vale para próximas inclusões no carrinho; vendas anteriores conservam os valores e nomes originais.

Finalize, escolha Dinheiro, PIX ou Cartão e clique em **Concluir e imprimir**. No dinheiro, informar o recebido é opcional. A venda é gravada antes de gerar/enviar o PDF. Cancelar a impressão não cancela a venda. O comprovante salvo pode ser consultado em **Menu → Vendas recentes**, com reimpressão e exportação PDF sem gerar outra venda.

A aba **Fechamento** mostra as unidades vendidas no dia, a quantidade de produtos diferentes e o número de vendas concluídas. A lista apresenta os produtos mais vendidos primeiro, com suas quantidades. Clique em **Hoje** para escolher outro dia no calendário; **Voltar para hoje** retoma o acompanhamento do dia atual. Os números são calculados automaticamente a partir das vendas já salvas, inclusive as anteriores a esta atualização. Não é preciso executar uma ação de fechamento nem zerar contadores. Carrinhos ainda não concluídos não entram na lista. A tela acompanha a mudança de dia quando estiver em Hoje; consultas a datas anteriores permanecem na data escolhida.

**Não emite documentos fiscais.** Os papéis são identificados como comprovantes não fiscais.

## Executar o código-fonte

Dependências: Python ≥ 3.10, PyGObject, Pycairo, introspecção GTK ≥ 4.14, Libadwaita ≥ 1.5, Pango/Cairo e um ambiente gráfico GTK. Use o Python do sistema, que encontra os módulos de introspecção. No Fedora, os pacotes são `python3-gobject`, `python3-cairo`, `gtk4`, `libadwaita` e `meson`; no Debian/Ubuntu, `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`, `meson` e `ninja-build` (verifique as versões mínimas).

Na pasta do projeto:

```sh
./bipe-app
```

## Impressão

Em **Preferências → Impressora**, a opção padrão **Detectar térmica automaticamente** usa a fila local quando encontra uma única térmica de texto de 58 ou 80 mm. A fila deve estar configurada no Linux. A largura vem do papel informado pelo CUPS ou do nome da fila, como POS-80 ou POS-58; um tamanho A4 genérico não é usado para inferir largura. Se houver mais de uma térmica compatível, escolha a desejada e salve. Use **Testar impressão** para conferir o papel sem registrar venda.

O comprovante térmico usa um cabeçalho centralizado, valores alinhados à direita e quebra de nomes longos. Na POS-80 USB reconhecida, **Corte automático na POS-80** envia o comprovante em ESC/POS, com espaçamento compacto, comando combinado de avanço até a lâmina e corte parcial abaixo do rodapé. Desative a opção e salve se o firmware não aceitar o comando. As demais térmicas, ou a POS-80 com o corte desativado, usam texto contínuo ASCII. A fila do Linux não é alterada, e o PDF continua disponível. O estado da fila não confirma a impressão nem o corte físico.

Use **Diálogo de impressão do sistema** para outras impressoras ou drivers gráficos. O PDF usa a largura escolhida em **Largura da bobina para PDF**. O Flatpak acessa o soquete local do CUPS para a detecção e a impressão direta, sem acesso USB direto ou rede própria.

O comprovante é PDF vetorial, com texto Pango, quebra de nomes longos, largura física da bobina e altura variável. Verifique também o papel suportado na configuração da impressora: alguns drivers térmicos precisam de ajuste de escala/comprimento. O retorno de sucesso significa que o sistema aceitou o trabalho; CUPS pode reportar falta de papel ou falha física posteriormente. Reimprima pelo histórico quando necessário.

**Testar impressão** gera um comprovante explicitamente marcado como teste, sem salvar venda. **Salvar PDF** usa o seletor nativo; **Visualizar PDF** abre o visualizador instalado. Não é necessário ter impressora para registrar vendas.

Veja [TESTES.md](../TESTES.md) para verificações executadas e roteiro de teste físico/portal.

## Dados e recuperação

O banco é resolvido por `GLib.get_user_data_dir()/io.github.ricardo_pompeu.Bipe/caixa.sqlite3`. Na instalação tradicional costuma ficar em `~/.local/share/io.github.ricardo_pompeu.Bipe/`; no Flatpak, dentro do diretório persistente da aplicação. Não fica no código-fonte nem na instalação. PDFs de trabalho ficam no cache e são regenerados a partir do histórico.

Os valores são inteiros em centavos, com transações, chaves estrangeiras, WAL, sincronização FULL, restrições e versão de migração (`user_version=2`). O token único por carrinho impede registrar duas vezes a mesma conclusão. Nomes, preços, loja e rodapé são preservados no momento da venda.

São feitas cópias consistentes pela API SQLite ao abrir, a cada 15 minutos, ao encerrar e antes de restaurar; ficam em `backups/`, ao lado do banco, limitadas às dez últimas. Para proteger contra falha do computador, use **Exportar backup** e guarde em outro dispositivo.

**Restaurar backup** valida formato, integridade e totais, solicita confirmação e preserva os dados atuais antes de substituir. O carrinho não concluído é descartado após uma restauração confirmada. Falhas de abertura mostram uma tela de recuperação: **Restaurar backup** preserva o banco original e os arquivos WAL/SHM em uma pasta `dados-preservados-…` antes de recuperar. Não exclua esses arquivos ao buscar suporte.

## Estrutura

- `bipe/core.py`: produtos, carrinho, cálculos, resumo diário, banco e backups.
- `bipe/ui.py`: telas e diálogos nativos, histórico e recuperação.
- `bipe/receipt.py`: comprovantes PDF e integração real `Gtk.PrintDialog`.
- `data/`: lançador, metadados AppStream e ícone vetorial próprio.
- `meson.build` e manifesto JSON: instalação e distribuição.
- `tests/`, `scripts/smoke_ui.py` e `scripts/acceptance_ui.py`: testes de lógica e de interface.

O identificador `io.github.ricardo_pompeu.Bipe` corresponde ao projeto [ricardo-pompeu/bipe](https://github.com/ricardo-pompeu/bipe). O Bipe não faz parte do GNOME Circle.


## Identidade visual

O ícone mostra uma impressora térmica azul com o papel saindo pela frente, com uma sombra de contato discreta e formas que se mantêm legíveis em tamanhos pequenos. É um SVG original em grade de 128 × 128 px, com base em 112 px, perfil inferior de 4 px, paleta GNOME e formas simples sem sombras externas. A versão simbólica em 16 × 16 px é monocromática e recebe a cor do tema pelo GTK. Ambos são instalados no tema hicolor pelo Meson e incluídos no Flatpak.

Referências: [GNOME HIG — App Icons](https://developer.gnome.org/hig/guidelines/app-icons.html) e [UI Icons](https://developer.gnome.org/hig/guidelines/ui-icons.html). A arte não implica participação ou certificação no GNOME Circle.

## Distribuição

A versão estável é distribuída pelo FlatPark. Consulte o [processo de publicação](DISTRIBUICAO-SEGURA.md) para preparar uma release.

## Testar alterações localmente

Na branch `desenvolvimento`, execute `./scripts/instalar-desenvolvimento.sh` com o SDK e a Platform GNOME 51 instalados. Abra **Bipe (Desenvolvimento)** no menu ou execute `flatpak run io.github.ricardo_pompeu.Bipe.Devel`. Use produtos e vendas fictícios. A impressora física é compartilhada.

Depois de editar o código, feche a janela de desenvolvimento, repita o script e abra-a novamente. O banco de teste persiste entre builds. Para promover mudanças, faça commit, envie a branch e abra um PR para `main`. Após a integração, siga o [processo de release](DISTRIBUICAO-SEGURA.md) para atualizar o FlatPark.
