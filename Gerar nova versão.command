#!/bin/zsh
# Clique duas vezes para gerar uma versão nova: testa, numera, empacota para macOS e registra no git.
cd "$(dirname "$0")"
echo "Versão atual: $(.venv/bin/python -c 'from inventario import VERSAO; print(VERSAO)')"
echo
echo "O que é esta versão?"
echo "  1) correção ou ajuste pequeno"
echo "  2) recurso novo"
echo "  3) mudança grande"
read "escolha?Número (1, 2 ou 3): "
case "$escolha" in
  1) tipo=correcao ;;
  2) tipo=recurso ;;
  3) tipo=grande ;;
  *) echo "Opção inválida."; exit 1 ;;
esac
read "descricao?Em uma frase, o que mudou: "
.venv/bin/python ferramentas/nova_versao.py "$tipo" "$descricao"
echo
echo "Pode fechar esta janela."
