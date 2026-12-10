# Publicar no FlatPark

O FlatPark distribui e atualiza o Bipe. O GitHub hospeda o código e o artefato que o catálogo baixa e verifica durante a instalação. O ID é `io.github.ricardo_pompeu.Bipe`, a arquitetura é x86_64 e o canal público é `stable`.

1. Integre a mudança por PR após o check **Testes e política**. Em Actions, execute **Construir candidato** em `main`.
2. Revise o candidato, o commit, as permissões e o SHA-256 de `candidate.json`. O bundle do CI é intermediário.
3. Em um checkout limpo do commit revisado, no computador de assinatura, execute `python3 scripts/promover-candidato.py RUN_ID SHA256_APROVADO`. O script confere a execução, o commit e o hash. A chave privada permanece local. A exportação verifica o inventário assinado e grava `dist/Bipe-linux-x86_64.tar.gz`.
4. Prepare uma release no GitHub para a tag do commit revisado, anexe somente o tarball e publique-a. A release deve identificar o FlatPark como canal de instalação. O tarball é uma dependência pública do manifesto.
5. **Notificar FlatPark** comunica a release ao catálogo. O FlatPark confere a origem e fixa a URL, o tamanho e o SHA-256 antes de distribuir a atualização.

O manifesto e as permissões da distribuição são revisados no repositório do FlatPark. [Submissão do Bipe](https://github.com/flatpark/flatpark/pull/1993).
