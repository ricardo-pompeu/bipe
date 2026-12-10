<p align="center">
  <img src="data/bipe-icon-preview.png" width="112" alt="">
</p>

<h1 align="center">Bipe</h1>
<p align="center">Um ponto de venda offline para pequenos comércios.</p>

Passe o código de barras, confira o carrinho e finalize a venda. O Bipe guarda os produtos, as vendas e os comprovantes no próprio computador. Você pode trabalhar sem conta e sem conexão com a internet.

![Tela Vender do Bipe, com produtos no carrinho e o total da venda](data/screenshots/vender.png)

## Instalação

O **FlatPark** é o único canal oficial de instalação e atualização do Bipe para Linux x86_64. A primeira publicação está em revisão. [Acompanhar a publicação no FlatPark](https://github.com/flatpark/flatpark/pull/1993).

Já usa o Bipe? O [guia de instalação e migração](INSTALACAO.md) explica como levar seus dados para o canal estável.

## No balcão

- **Venda com o leitor ou o teclado.** Leia ou digite um código e pressione Enter. Se for um produto novo, cadastre o nome e o preço ali mesmo. Leia o código novamente para aumentar a quantidade.
- **Emita o comprovante.** Registre o pagamento em dinheiro, Pix ou cartão. Imprima o comprovante não fiscal, salve em PDF ou reimprima depois pelo histórico.
- **Acompanhe o estoque.** Informe a quantidade dos produtos que deseja controlar. O Bipe avisa quando ela chega ao limite configurado.
- **Confira o fechamento.** Escolha uma data para consultar os produtos vendidos, as quantidades e o total do dia.
- **Leve seus dados com você.** Exporte um backup pelo menu para guardar uma cópia da loja ou restaurá-la em outro computador.

## Desenvolvimento

O Bipe é escrito em Python, com GTK 4, Libadwaita e SQLite. Consulte o [guia técnico](docs/GUIA-TECNICO.md) para executar o aplicativo a partir do código. Para relatar um problema, [abra uma issue](https://github.com/ricardo-pompeu/bipe/issues).

Distribuído sob a [GPL-3.0-or-later](LICENSE).
