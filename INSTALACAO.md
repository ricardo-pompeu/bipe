# Instalar o Bipe em outro computador

## FlatPark

O canal escolhido pelo projeto é `io.github.ricardo_pompeu.Bipe//stable` no [FlatPark](https://flatpark.org). Para instalar ou migrar, feche o caixa e faça um backup nas preferências. Em uma cópia deste repositório, execute:

```sh
sh scripts/instalar-flatpark.sh
```

O script verifica se o catálogo já oferece o aplicativo, instala no mesmo escopo do Bipe existente e ativa o canal stable. O ID e o diretório de dados são os mesmos. O canal anterior usa a branch master e permanece disponível durante a migração. Confira a origem com `flatpak info --show-origin io.github.ricardo_pompeu.Bipe//stable`. Ela deve ser `flatpark`. A loja do Linux passa a oferecer as atualizações desse canal.

Para preparar apenas a impressora de uma instalação FlatPark, use `sh instalar-bipe.sh --so-impressora` no kit POS80.

## Instalação automática com a POS-80 USB

Baixe o kit `Bipe-POS80-linux-x86_64.tar.gz` nos **Assets** da [versão mais recente](https://github.com/ricardo-pompeu/bipe/releases/latest). Ele inclui o Bipe, o instalador e o checksum. O download é público e não exige login.

1. Copie o kit para o computador novo e extraia o arquivo.
2. Ligue a **POS-80** e conecte o cabo USB.
3. Abra o terminal na pasta extraída e execute, como o usuário que vai operar o caixa:

   ```sh
   sh instalar-bipe.sh
   ```

4. Autorize o administrador do Linux quando solicitado. O instalador usa o driver **Generic Text-Only Printer** (`cups-filters`), detecta o endereço USB da impressora nesta máquina, cria a fila de texto contínuo de 80 mm e instala o Flatpak para o usuário atual. Em Fedora, Ubuntu e Debian, instala os pacotes faltantes quando necessário. Se o GNOME 50 ainda não estiver disponível, baixa o runtime do Flathub.
5. Abra **Bipe** e deixe **Detectar térmica automaticamente** em **Preferências → Impressora**. Use **Testar impressão** para confirmar que o comprovante sai correto. Isso não registra uma venda.

O instalador reaproveita uma fila POS-80 que já esteja correta. Em caso de conflito com outra fila ou com mais de uma POS-80 conectada, ele explica o problema e preserva a configuração existente. Ele não altera a impressora padrão nem copia o número de série, os dados da loja ou as preferências do notebook. O procedimento requer CUPS com suporte a drivers PPD legados; as etapas de instalação de dependências precisam de rede.

O kit também inclui `instalar-caixa-simples.sh` para quem segue instruções antigas. Execute-o na mesma pasta de `instalar-bipe.sh`; os dois aceitam as mesmas opções.

Se o app já estiver instalado, execute `sh instalar-bipe.sh --so-impressora` para preparar apenas a fila. Para verificar a conexão e a fila sem alterar nada, use `sh instalar-bipe.sh --verificar`.

## Instalação manual, sem preparação da impressora

O pacote pronto é para **Linux de 64 bits (x86_64)**, como a maioria dos computadores Intel e AMD. No terminal, `uname -m` deve mostrar `x86_64`. Para Linux ARM, veja as instruções de compilação no [guia técnico](docs/GUIA-TECNICO.md).

1. Instale o Flatpak, se ainda não estiver disponível. No Fedora: `sudo dnf install flatpak`. No Ubuntu ou Debian: `sudo apt install flatpak`.
2. Para instalar pela loja com capturas, informações da origem e atualizações, abra [Bipe.flatpakref](https://ricardo-pompeu.github.io/bipe/Bipe.flatpakref). Confirme a origem Bipe e instale. O pacote Bipe.flatpak das releases continua disponível como alternativa local.
3. Abra o terminal na pasta onde salvou o arquivo. Adicione o Flathub, instale o ambiente GNOME 50 e, por fim, instale o pacote:

   ```sh
   flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
   flatpak install --user flathub org.gnome.Platform//50
   flatpak install --user ./Bipe.flatpak
   ```

4. Abra **Bipe** no menu de aplicativos. Se preferir, execute `flatpak run io.github.ricardo_pompeu.Bipe`.

A primeira instalação do ambiente GNOME precisa de internet. O aplicativo funciona offline depois disso. Se quiser conferir o arquivo baixado, salve também `SHA256SUMS` na mesma pasta e rode `sha256sum -c SHA256SUMS` antes de instalar.

## Levar os dados do computador antigo

1. Na máquina antiga, finalize qualquer venda em andamento. No menu do Bipe, escolha **Exportar backup**.
2. Copie o arquivo exportado para a outra máquina, por exemplo com um pendrive. Ele contém os produtos, as vendas e as preferências; guarde-o como um arquivo privado da loja.
3. Na máquina nova, abra o aplicativo, escolha **Restaurar backup**, selecione a cópia e confirme. A restauração substitui os dados atuais da máquina nova. Confira os produtos e as vendas recentes antes de começar a operar.
4. Se usar impressora, selecione-a em **Preferências** e faça uma impressão de teste.

O backup é uma cópia do momento da exportação. Os dois computadores não sincronizam vendas ou alterações automaticamente.

## Migrar uma instalação anterior

O Bipe 0.4.0 usa um novo identificador Flatpak. Feche o aplicativo antigo antes de atualizar.

- **Com o kit POS-80:** o instalador chama a migração automaticamente quando encontra o banco anterior.
- **Com o Flatpak separado:** baixe também `migrar-bipe.py` nos Assets. Instale `Bipe.flatpak` e, **antes de abrir a nova versão**, execute `python3 migrar-bipe.py` como o mesmo usuário que usava o caixa.

O migrador copia o banco SQLite com produtos, vendas e preferências. Mantém o original e nunca substitui um banco já criado no novo aplicativo. Se você já abriu a nova versão, use **Exportar backup** na antiga e **Restaurar backup** na nova, após conferir que pode substituir os dados atuais. A fila CUPS é compartilhada pelo sistema e continua disponível.

Depois de conferir os dados no Bipe, remova a instalação antiga com `flatpak uninstall --user io.github.caixasimples.CaixaSimples`, sem passar `--delete-data`. Os backups antigos continuam na pasta de dados anterior. Se usava o atalho antigo no dock, fixe o novo Bipe.


## Atualizar uma instalação do Bipe

1. Feche o Bipe. Não o desinstale.
2. Baixe o novo `Bipe.flatpak` pelo site e abra-o no instalador de aplicativos do Linux. Confirme a atualização da instalação existente.
3. Se estiver usando o kit, extraia a nova cópia e execute `sh instalar-bipe.sh` ou `sh atualizar-bipe.sh`. O atualizador não precisa da impressora conectada.
4. Abra o Bipe novamente. Os produtos, as vendas e as preferências permanecem no mesmo banco local.

Para instalações feitas para o seu usuário pelo kit, a alternativa pelo terminal é:

```sh
flatpak install --user --bundle --or-update ./Bipe.flatpak
```

O script detecta instalações para o usuário ou para o sistema e atualiza no mesmo local. Se encontrar ambas, pede que você resolva a duplicação em vez de escolher silenciosamente uma delas. A migração do identificador anterior continua sendo necessária apenas para versões anteriores a 0.4.0.


## Conectar uma instalação anterior à origem oficial

Se você instalou o Bipe abrindo um arquivo `Bipe.flatpak`, conecte a instalação existente à distribuição oficial para receber o catálogo e as atualizações pela loja:

1. Feche o Bipe.
2. Baixe [conectar-repositorio-bipe.sh](https://ricardo-pompeu.github.io/bipe/conectar-repositorio-bipe.sh).
3. Na pasta em que salvou o arquivo, execute `sh conectar-repositorio-bipe.sh`, sem sudo.
4. Abra novamente o Bipe. Os produtos e vendas continuam no mesmo banco.

O script mantém o mesmo usuário/sistema e o mesmo identificador. Ele adiciona a origem assinada **Bipe**, verifica o endereço do repositório e reinstala a mesma aplicação a partir dela. Não cria outro banco. A partir daí, a loja de aplicativos pode buscar as versões publicadas pelo mantenedor.
