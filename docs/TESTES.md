# Testes automatizados

## Como rodar

```bash
.venv/bin/python -m unittest discover -s testes -t .
```

Para ver o nome de cada teste, acrescente `-v`.

Os testes **nunca mexem nos dados reais**:
- `testes/__init__.py` aponta a pasta de dados (`INVENTARIO_DADOS`) para uma pasta temporária;
- cada teste de interface usa um banco novo e não abre janela: ele pede as mesmas ações que a página pede e confere o que ela receberia;
- sons e a abertura de arquivos no gerenciador de arquivos são simulados.

A suíte tem **381 testes** e leva cerca de 25 segundos.

## Nos três sistemas

A cada alteração, o GitHub roda a suíte no Windows, no Linux e no macOS (`.github/workflows/testes.yml`). Em cada um também abre a janela de verdade, com `ferramentas/conferir_janela.py`: espera a tela aparecer, grava um brinco numa pasta de dados vazia, confere se ele apareceu e fecha. Para fazer isso no seu computador:

```bash
.venv/bin/python ferramentas/conferir_janela.py
```

Alguns testes só valem num sistema e são pulados nos outros. Nenhum deles tem o bastão: Bluetooth e cabo reais precisam ser testados à mão.

## O que é coberto

### `test_protocolo.py`: leitura do bastão
| Teste | Confere |
|---|---|
| `test_linha_real_do_bastao` | linha real `UFDXB    901 025000195597*BBC5` vira `901025000195597`, tipo FDXB |
| `test_formatos_alternativos` | número com separadores diferentes e o formato de 16 dígitos |
| `test_rejeita_invalidos` | textos sem número válido devolvem nada |
| `test_formatar` | exibição `901 025000195597` |
| `test_reconhece_bastao` | nomes comuns de bastões na busca |
| `test_codigo_da_linha_real_confere` | o CRC calculado da linha real é `BBC5` |
| `test_qualquer_caractere_trocado_e_recusado` / `test_linha_cortada_e_recusada_em_qualquer_ponto` | cada caractere trocado, cada corte possível e duas linhas coladas são recusados |
| `test_bastao_que_nao_manda_codigo_continua_aceito` | linhas de outros bastões, sem código, continuam valendo |
| `test_eventos_de_cada_linha` / `test_montador_junta_os_pedacos` | o que cada linha gera; a linha `ERROR` do cabo é ignorada; pedaços viram linhas |

### `test_bastao_usb.py`: cabo USB, com uma porta serial simulada
| Teste | Confere |
|---|---|
| `test_le_recusa_e_percebe_o_cabo_saindo` | leitura boa, leitura corrompida, cabo retirado; nenhum byte é enviado ao bastão |
| `test_so_usa_o_cabo_depois_de_ligar_e_larga_ao_desligar` / `test_porta_que_nao_abre_avisa_uma_vez_so` | quando a porta é usada e o aviso de falha |
| `test_so_a_porta_do_conversor_do_bastao` / `test_sem_conseguir_conferir_nao_abre_porta_nenhuma` | outros aparelhos seriais não são abertos |
| `test_no_linux_so_a_porta_do_conversor_do_bastao` / `TestPortaWindows` | o mesmo no Linux; no Windows, também a leitura e a saída do cabo |
| `TestLeitorBastao` (6 testes) | a mesma leitura pelos dois caminhos vale uma; a situação mostrada com cabo e Bluetooth juntos |

### `test_estoque.py`: regras dos modos
| Teste | Confere |
|---|---|
| `test_entrada` | novo é adicionado, repetido avisa, brinco que estava fora volta |
| `test_saida` | sai com o motivo; já fora avisa; não cadastrado não remove nada |
| `test_conferencia_e_conciliacao` | encontrados, faltando, não cadastrados, fora do estoque |
| `test_definir_situacao` | ações em lote da janela "lidos fora do estoque" |
| `test_falha_ao_registrar_leitura_desfaz_entrada` | erro de disco no meio da leitura **desfaz tudo** (transação) |
| `test_status_e_normalizado` | "Ativo" vira "ativo"; situação inválida é recusada |

### `test_identificacao.py`: tipos de brinco e cores
| Teste | Confere |
|---|---|
| `test_chave_visual` / `test_formatar_e_decompor` / `test_validacao` | chaves `V-COR-NÚMERO`, exibição, validação |
| `test_cores_primarias_primeiro` | a lista começa por Amarelo, Azul e Vermelho |
| `test_cor_fora_da_lista_nao_e_valida` | `V-XYZ-1` não é uma identificação válida |
| `test_entrada_cadastra_com_cor_e_numero` | brinco visual entra com tipo, cor e número |
| `test_conferencia_filtrada_por_tipo` | conferência só de chips ou só de visuais |
| `test_planilha_com_brinco_visual` | importação reconhece brinco visual pela cor e pelo número |

### `test_integridade.py`: integridade, backup e restauração
| Teste | Confere |
|---|---|
| `test_banco_novo_e_integro` / `test_detecta_inconsistencia` / `test_detecta_arquivo_corrompido` | as camadas de verificação |
| `test_selo_confere_e_detecta_alteracao` / `test_sem_selo` / `test_selo_ilegivel_conta_como_diferente` | selo SHA-256 |
| `test_backup_verificado_e_rotacao` | nomes únicos; a rotação só apaga automáticos antigos e preserva os manuais e outros arquivos |
| `test_rotacao_nunca_apaga_o_recem_criado` | mesmo com arquivos de "data futura" na pasta |
| `test_inconsistencia_nao_impede_backup` | backup feito com aviso |
| `test_restaurar` / `test_restaurar_arquivo_corrompido_nao_altera` | restauração e recusa de arquivo corrompido |
| `test_transacao_desfaz_tudo_em_erro` | rollback |
| `test_arquivo_que_nao_e_banco_vira_problema_e_nao_excecao` | arquivo qualquer é relatado como defeito de estrutura |
| `test_substituir_banco_ilegivel_por_backup` | banco que não abre é trocado por um backup; o arquivo com defeito é guardado |
| `test_brinco_visual_e_consistente` | tipo e chave precisam combinar |

### `test_planilhas.py`: CSV
| Teste | Confere |
|---|---|
| `test_com_cabecalho` / `test_coluna_numero_do_brinco_nao_confunde` / `test_sem_cabecalho` | reconhecimento de colunas |
| `test_exportar` | separador `;` e acentos (UTF-8 com BOM) |
| `test_situacao_com_maiuscula_vira_minuscula` | normalização |
| `test_exportar_neutraliza_formula` | `=HYPERLINK(...)` sai como texto |
| `test_importacao_e_tudo_ou_nada` | erro no meio não grava nada |

### `test_conversa_com_bastao.py` e `test_simulador_bastao.py`: hora, bateria e temperatura

- Um bastão de mentira responde como na gravação do real: o programa acerta a hora e lê a bateria, e uma leitura no meio dos pedidos não se perde.
- Bastão que não responde continua conectado, e outros aparelhos não recebem nenhum pedido.
- A temperatura aparece na tela e é guardada uma vez só quando o bastão repete a leitura.
- Apagar as leituras guardadas: só sai depois da confirmação, uma única vez, e não sai se a contagem falhar ou for diferente da confirmada.

### `test_celular_bluetooth.py`: a troca direta, com um celular simulado
| Teste | Confere |
|---|---|
| `test_ida_e_volta` | os dois arquivos chegam iguais, com três tamanhos de pacote; nada é confirmado antes de gravar |
| `test_defeito_no_caminho_nao_entrega_nada` | celular ausente, recusa, ocupado, queda, pacote perdido, byte trocado, tamanho absurdo |
| `test_recusado_aqui_nao_e_confirmado_nem_leva_o_rebanho` / `test_celular_que_nao_guardou_o_rebanho_nao_fica_verde` | cada lado só confirma o que gravou |
| `test_gzip_que_incha_e_recusado` / `test_motivo_comprido_e_cortado` / `test_conexao_em_que_a_mensagem_nao_cabe` | limites |
| `TestTelaBluetooth` | do botão à cor da resposta: tudo certo, corrompido, só a primeira metade, cancelar |

### `test_celular.py`: arquivo do aplicativo Android
| Teste | Confere |
|---|---|
| `test_entrada` / `test_saida` / `test_conferencia_nao_muda_nada` | cada tarefa segue as regras do estoque |
| `test_o_que_mudou_aqui_depois_da_leitura_vale` | o banco do computador prevalece |
| `test_leituras_de_sessoes_diferentes_na_ordem_do_campo` / `test_dois_arquivos_seguidos` | ordem das datas |
| `test_importar_de_novo_nao_muda_nada` | nada é duplicado |
| `test_brinco_num_animal_nao_sai_do_estoque` / `test_relogio_do_celular_adiantado` | casos que não podem mudar o estoque errado |
| `test_sessao_aberta_continua_aberta` | a sessão em andamento não é afetada, nos três modos |
| `test_linhas_ruins_sao_ignoradas` / `test_sessao_sem_data_recusa_tudo` | código que não confere, número diferente, data inválida |
| `test_falha_no_meio_nao_muda_nada_e_ha_copia` | tudo ou nada, com cópia do banco antes |
| `test_cadastro_editado_no_celular` / `test_no_cadastro_o_que_esta_aqui_vale_ate_a_escolha` / `test_numero_do_brinco_numerado_nao_muda` | informações extras |
| `test_o_celular_fica_sabendo_o_que_chegou` | o arquivo de ida lista o que já entrou |
| `test_planilha_do_celular_e_recusada` | a planilha para o Excel não entra pelos dois caminhos |
| `TestVerificacao` | conta igual à do aplicativo; cada byte trocado e cada corte são recusados |
| `test_tela_do_arquivo_corrompido` / `test_falha_ao_gravar_o_arquivo_para_o_celular` | a tela Celular fica vermelha, nada é gravado, e o próximo arquivo bom limpa a recusa |
| `TestRebanhoNoCelular` | levar o rebanho e os brincos, trazer a contagem, não duplicar, contagem feita do zero no campo, brinco vendido, fazenda desconhecida, arquivo errado |

### `test_interface.py`: as telas (sem janela e sem bastão)
| Teste | Confere |
|---|---|
| `test_fluxo_entrada_saida_conferencia` | os três modos: cor, frase e número do painel, contador, estoque, finalização |
| `test_digitar_cada_enter_vale_como_leitura` | cada Enter vale como leitura no modo atual; repetido recebe resposta; 15 dígitos são um chip; número inválido é recusado |
| `test_olhar_outro_modo_nao_encerra_a_sessao` | abrir outro modo não encerra a sessão; ela é finalizada na primeira leitura do outro modo |
| `test_bastao_na_pagina_brincos_so_consulta` | em Brincos, a leitura mostra o brinco e não muda o estoque |
| `test_todas_as_paginas_abrem_e_a_ultima_fica_guardada` | todas as páginas abrem sem erro; o programa reabre na última usada; configuração da 2.1.0 |
| `test_a_tela_so_chama_o_que_e_acao` | a página não alcança nada além das ações |
| `test_lista_so_vai_de_novo_quando_muda` | o conteúdo da página só é reenviado quando muda |
| `test_leitura_do_bastao` | a repetição imediata é ignorada; com uma ficha aberta a leitura não se perde |
| `test_erro_num_evento_nao_para_a_leitura` | um erro de gravação não interrompe a fila do bastão |
| `test_leitura_corrompida_avisa_e_nao_grava` | leitura recusada avisa em todas as telas, não grava nada e não abre sessão |
| `test_a_tela_diz_quando_o_bastao_esta_no_cabo` | a situação do bastão informa quando a conexão é pelo cabo |
| `test_programa_liga_o_cabo_e_o_bluetooth` | abrir, procurar e desconectar valem para os dois caminhos |
| `test_apagar_desfaz_a_leitura` | apagar a última e a de um brinco; o criado pela leitura sai do cadastro; saída apagada devolve o brinco com os dados de antes |
| `test_inserir_em_lote_na_sessao`, `test_brincos_com_letra_digitados_e_em_lote` | prévia da faixa, zeros à esquerda, letras, já lidos, faixa inválida não grava nada |
| `test_continuar_a_sessao_anterior`, `test_ver_uma_sessao_anterior_nao_mexe_na_atual` | reabrir a última do modo; ver não reabre |
| `test_resolver_os_lidos_fora_do_estoque` | pôr no estoque e marcar como perdido; brinco num animal não fica pendente |
| `test_excluir_varios_brincos`, `test_planilhas`, `test_novo_com_numero_existente_nao_apaga_o_cadastro` | a tela Brincos e a ficha |
| `test_so_vai_para_a_tela_o_que_serve_agora` | contador, textos e colunas vazias ficam de fora |
| `test_janelas_abrem`, `test_preferencias`, `test_escolha_do_bastao` | janelinhas, som, conexão, um ou mais bastões por perto |
| `test_relatorios_gerados` | finalizar não pergunta; o relatório sai pelo botão, ou sozinho se configurado |
| `test_restaurar_backup_esquece_o_que_dava_para_apagar` | depois de restaurar, não se apaga leitura do banco antigo |
| `test_fechamento_silencioso_e_unico`, `test_backup_que_falha_ao_fechar` | fechamento sem perguntas e uma vez só; se o backup falha, o programa continua aberto |
| `TestInicio` (2 testes) | abre direto sem nada a decidir; com o banco ilegível, oferece restaurar e continua |
| `TestPonte` (4 testes) | com a thread de verdade: a leitura acorda a página, pedidos ao mesmo tempo, erros como recado, fechar sem backup |
| `TestJanela` (4 testes) | a página vai inteira, sem endereços externos; toda janelinha tem desenho; `SIGHUP` e `SIGTERM` de verdade fecham direito; dois programas não abrem juntos |

### `test_recuperacao.py`: recuperação após travamento
| Teste | Confere |
|---|---|
| `test_retomar_depois_de_sigkill` | processo morto com `SIGKILL` no meio de uma saída: detecção, leituras preservadas, banco íntegro, retomada no modo e no motivo certos, continuação na mesma sessão, fim do aviso após fechar normalmente |
| `test_finalizar_depois_de_sigkill` | a opção "finalizar" encerra a sessão e gera o relatório |
| `test_abertura_oferece_retomar` | a abertura para, diz quantos brincos estão salvos e oferece retomar |
| `test_programa_grava_marcador` | o programa atualiza o marcador a cada leitura |
| `test_falha_grave_fica_registrada` | falha de segmentação provocada é registrada em `travamentos.log` |

### `test_rebanho.py`: regras do módulo Rebanho (14 testes)
| Teste | Confere |
|---|---|
| `test_fazendas` | criar, renomear, recusar nome repetido ou vazio |
| `test_identificar_da_saida_nos_brincos_e_cria_a_linha_do_tempo` | o animal é criado, os brincos saem do estoque como aplicados e nascem os eventos de entrada e identificação |
| `test_identificar_recusa_o_que_nao_pode` | sem identificação, sem fazenda, brinco vendido, brinco já em outro animal; nada fica gravado pela metade |
| `test_brinco_fora_do_cadastro_e_cadastrado_na_hora_e_so_marca_de_fogo_basta` | brinco desconhecido é cadastrado junto; animal só com marca de fogo |
| `test_desfazer_identificacao_devolve_os_brincos` | apagar o animal devolve os brincos; com histórico, não apaga mais |
| `test_transferencia_guarda_por_onde_o_animal_passou` | fazendas em ordem, com datas e pasto; só a última transferência pode ser desfeita |
| `test_correcao_da_ficha_fica_anotada` | a correção vira evento com o antes e o depois; o animal não fica sem identificação |
| `test_busca` | busca por número, parte do chip, marca de fogo, raça e fazenda |
| `test_estoque_nao_mexe_em_brinco_que_esta_num_animal` | Entrada e Saída respondem "está num animal" e nada muda |
| `test_cadastro_do_estoque_nao_exclui_nem_muda_brinco_aplicado` | exclusão, ficha, planilha e apagar leitura não quebram o vínculo |
| `test_achar_animais_pelo_que_foi_digitado` | chip, número (em duas cores) e marca de fogo, sempre por inteiro |
| `test_relatorio_geral_traz_o_rebanho` | o relatório geral lista fazendas e animais |
| `test_banco_da_versao_1_ganha_as_tabelas_e_uma_copia_de_seguranca` | banco antigo é atualizado e a cópia `.antes-do-rebanho` é feita uma vez só |
| `test_integridade_acusa_vinculo_quebrado` | a verificação acusa brinco e fazenda alterados por fora |

### `test_diferencas.py`: escolher o que manter

O que vira pergunta e o que não vira; o que cada escolha grava; edição repetida ou refeita no celular; categoria e sexo numa pergunta só; regra do rebanho que recusa a escolha; deixar para depois; clique repetido; animal apagado. A sincronização por Bluetooth com diferença está em `test_celular_bluetooth.py`.

### `test_manejo_em_lote.py`: vários manejos de uma vez (13 testes)

Listas, mudança no meio, correção de um animal só, lote e troca de brinco (com desfazer), animal sem chip, número repetido, Fertili e a tela com mil animais.

### `test_celular_manejo.py`: manejos na troca com o celular (16 testes)

IATF começada no campo, etapa já lançada aqui, arquivo errado que não muda nada, linha ruim, perfil completado no campo, o que vai para o celular e o arquivo da versão 3.

### `test_manejo.py`: perfil e manejos (17 testes)

| Classe | O que cobre |
|---|---|
| `TestIdade` | nascimento e idade digitados de várias formas, e o que é recusado |
| `TestPerfil` | categoria e sexo coerentes, marca de fogo única, completar um perfil e desfazer |
| `TestManejo` | IATF do D0 ao D10, quem falta em cada etapa, macho recusado, data anterior, perfil criado na leitura, desfazer |
| `TestBancoAnterior` | banco sem as tabelas de manejo é atualizado com cópia, e um backup dele ainda restaura |
| `TestPacote` | conteúdo das planilhas e recusa de um pacote alterado |
| `TestTelaManejo` | as telas: lançar com o bastão, próxima etapa, completar perfis, exportar |

### `test_contagem.py`: regras da contagem do rebanho (6 testes)
| Teste | Confere |
|---|---|
| `test_contar_um_lote_do_inicio_ao_fim` | contado, repetido, outro lote, outra fazenda, chip sem animal; evento na linha do tempo; finalizada não aceita leitura e não muda quando o rebanho muda |
| `test_fazenda_inteira_quando_o_lote_fica_vazio` | sem lote, todos os animais da fazenda são esperados |
| `test_so_uma_contagem_por_vez_e_fazenda_obrigatoria` | uma contagem em andamento por vez; observação alterável |
| `test_desfazer_leitura_tira_o_evento_do_animal` | apagar a leitura tira o evento e permite ler de novo |
| `test_trazer_os_de_fora_transfere_e_corrige_o_lote` | os de fora são transferidos, têm o lote corrigido e passam a contar |
| `test_relatorio_da_contagem` | o relatório traz totais, observações, faltantes e os de fora, com os textos protegidos |

### `test_interface_rebanho.py`: as telas do Rebanho (11 testes)
| Teste | Confere |
|---|---|
| `test_a_pagina_aberta_decide_o_destino_do_bastao` | no Rebanho a leitura não vira leitura de estoque |
| `test_dados_que_se_repetem_ficam_guardados` | em Identificar, os dados que valem para todos ficam guardados e resumidos |
| `test_contagem_nao_perde_animal_com_a_ficha_aberta` | com a ficha aberta, a leitura do bastão continua entrando na contagem |
| `test_identificar_animal_com_bastao_e_teclado` | chip pelo bastão, número, Enter, marca de fogo, Enter; campos fixos; Cmd+Z e apagar um animal |
| `test_identificar_recusa_e_explica` | sem fazenda, sem identificação, chip curto, chip repetido, brinco perdido |
| `test_nova_fazenda_pela_tela` | a janelinha de fazenda |
| `test_transferir_lendo_em_sequencia_e_desfazer` | bastão e digitação, já no destino, desconhecido, desfazer |
| `test_lista_de_animais_busca_e_transferencia_dos_marcados` | busca, filtro por fazenda, planilha e transferência dos marcados |
| `test_ficha_mostra_o_historico_e_anota_correcoes` | linha do tempo, fazendas por onde passou, brincos e correção |
| `test_contagem_passando_o_bastao` | a contagem inteira pela tela: placar, cada resposta, listas, Cmd+Z, digitação, retomada após fechar, trazer os de fora, finalizar com relatório e contagens anteriores |
| `test_finalizar_com_faltantes` | a tela sabe quantos faltam, para confirmar; os faltantes ficam gravados |

### `test_revisao.py`: defeitos achados na revisão geral (36 testes)

Cada teste repete um defeito listado em [REVISAO_GERAL.md](REVISAO_GERAL.md): backup e restauração, estoque, contagem e rebanho, planilhas, celular, bastão e relatórios. Todos falhavam antes da correção, menos um, que guarda uma regra que não podia mudar.

### `test_pontos.py`: pontos da fazenda
| Teste | Confere |
|---|---|
| `test_o_ponto_chega_uma_vez_so` | importar de novo não duplica |
| `test_fazenda_do_ponto` | fazenda conhecida, criada no campo e a que não existe mais aqui |
| `test_ponto_com_erro_fica_de_fora_e_os_outros_entram` | coordenada, data, precisão ou chave impossível |
| `test_apagado_aqui_nao_volta_e_o_celular_fica_sabendo` | o ponto apagado não volta, e a chave dele vai ao celular |
| `test_o_que_foi_corrigido_aqui_fica` | a correção feita aqui vale sobre o que o celular manda |
| `test_relogio_adiantado` | data no futuro conta como a da importação |
| `test_aplicativo_anterior_continua_entrando` | arquivo do formato 6, sem pontos |
| `test_banco_do_esquema_anterior_ganha_a_tabela` | banco do esquema 4 atualizado sem perder dados |
| `test_inicio_celular_e_mapa` | o botão da tela inicial, o resultado da importação e o mapa com os filtros |
| `test_ficha_do_ponto` | corrigir, apagar e abrir no Google Maps |
| `test_bastao_na_tela_dos_pontos_so_consulta` | uma leitura do bastão ali não grava nada |
| `test_exportar` | os arquivos para o Google Earth e para o Excel |

## Observações

- **O que não é coberto por testes automáticos:** o Bluetooth de verdade e a aparência das telas. A aparência é conferida por fotos de todas as telas, no tamanho normal e no mínimo; o bastão, no Mac.

## `test_versao.py` (4 testes)

| Teste | O que confere |
|---|---|
| `test_proxima_versao` | a numeração: correção, recurso e mudança grande |
| `test_versao_do_programa_e_lida_e_esta_no_historico` | a versão do programa tem formato válido e está anotada em `VERSOES.md` |
| `test_anotar_historico_poe_a_versao_nova_no_topo` | a entrada nova entra no topo do histórico |
| `test_pasta_de_dados` | pasta `dados/` pelo código, `Application Support` no aplicativo empacotado |
| `test_hash_e_arquivo_de_assinatura` | o hash é o SHA-256 do arquivo e o `.sha256` sai no formato do `shasum` |
| `test_lista_fica_em_ordem_de_versao_e_corrige_linha_repetida` | `SHA256SUMS.txt` em ordem de versão (1.9 antes de 1.10), uma linha por instalador |
| `test_conferir_aceita_o_arquivo_certo_e_acusa_o_alterado` | um byte a mais no instalador é acusado no `.sha256` e na lista |
| `test_conferir_sem_registro_nao_passa` | instalador sem hash registrado não é dado como certo |
| `test_notas_da_versao_trazem_o_hash_e_a_descricao` | o texto da página da versão traz a descrição, o hash e o comando de conferência |
| `test_todo_instalador_gerado_aqui_tem_hash_registrado` | cada `.dmg` da pasta `versoes/` bate com o hash em `SHA256SUMS.txt` (pulado onde não há instaladores) |

O aplicativo empacotado tem ainda o seu próprio autoteste (`--autoteste`), executado a cada versão gerada.

## `test_atualizacao.py` (15 testes)

A atualização pelo GitHub. O que o programa aceita do `versao.json` e o que recusa (endereço de fora, HTTP, número estranho, hash curto); quando não dá para instalar (outro tipo de Mac, banco mais antigo, rodando pelo código); o arquivo baixado com um byte trocado é recusado e apagado; só o próprio programa, na versão anunciada e que abre, é aceito; o roteiro da troca roda de verdade com pastas de teste (troca, falha com volta do anterior, nomes com espaço e aspas); o aviso no Início; a cópia do banco antes de trocar; e o que `ferramentas/publicar.py` escreve é o que o programa lê.
