# Instalar e atualizar o Bipe

## FlatPark

Para uma instalação nova, abra a [página do Bipe no FlatPark](https://flatpark.org/apps/io.github.ricardo_pompeu.Bipe/). As atualizações chegam pela loja de aplicativos do Linux.

Para migrar do canal anterior, exporte um backup pelo menu do Bipe e feche o aplicativo. Em uma cópia deste repositório, execute:

```sh
sh scripts/instalar-flatpark.sh
```

O script verifica se o catálogo já oferece o aplicativo, instala no mesmo escopo do Bipe existente e ativa o canal stable. O ID e o diretório de dados são os mesmos. O script seleciona a versão estável do FlatPark para a próxima abertura pelo menu. Confira a origem com `flatpak info --show-origin io.github.ricardo_pompeu.Bipe//stable`. Ela deve ser `flatpark`. A loja do Linux passa a oferecer as atualizações desse canal.

## Impressora POS-80

Com a impressora conectada por USB, execute `sh scripts/instalar-bipe.sh --so-impressora` na pasta do projeto. Abra **Preferências → Impressora** e use **Testar impressão**. Para vender sem impressora, salve os comprovantes em PDF.

## Levar os dados do computador antigo

1. Na máquina antiga, finalize qualquer venda em andamento. No menu do Bipe, escolha **Exportar backup**.
2. Copie o arquivo exportado para a outra máquina, por exemplo com um pendrive. Ele contém os produtos, as vendas e as preferências; guarde-o como um arquivo privado da loja.
3. Na máquina nova, abra o aplicativo, escolha **Restaurar backup**, selecione a cópia e confirme. A restauração substitui os dados atuais da máquina nova. Confira os produtos e as vendas recentes antes de começar a operar.
4. Se usar impressora, selecione-a em **Preferências** e faça uma impressão de teste.

O backup é uma cópia do momento da exportação. Os dois computadores não sincronizam vendas ou alterações automaticamente.

## Migrar uma instalação anterior

Se o aplicativo ainda usa o nome Caixa Simples, exporte um backup e feche-o antes da migração. Após instalar o Bipe e antes da primeira abertura, execute `python3 scripts/migrar-bipe.py` com o usuário que opera o caixa. O migrador copia o banco anterior e preserva o original. Se o Bipe já tem um banco, use a restauração pelo menu depois de conferir qual cópia deseja manter.
