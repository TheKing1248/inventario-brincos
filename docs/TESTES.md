# Testes automatizados

## Como rodar

```bash
.venv/bin/python -m unittest discover -s testes -t .
```

Para ver o nome de cada teste, acrescente `-v`.

Os testes **nunca mexem nos dados reais**:
- `testes/__init__.py` aponta a pasta de dados (`INVENTARIO_DADOS`) para uma pasta temporária;
- cada teste de interface usa um banco novo;
- sons e a abertura de arquivos no Finder são simulados.

A suíte tem **137 testes** e leva cerca de 10 segundos.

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

### `test_interface.py`: a janela de verdade (sem bastão)
| Teste | Confere |
|---|---|
| `test_fluxo_entrada_saida_conferencia` | os três modos pela interface: textos e cores do painel, contador, estoque, finalização |
| `test_digitar_na_propria_tela_cada_enter_vale_como_leitura` | digitar na própria tela: cada Enter vale como leitura no modo atual e esvazia o campo; repetido recebe resposta; 15 dígitos são um chip |
| `test_olhar_outro_modo_nao_encerra_a_sessao` | abrir outro modo não encerra a sessão; ela é finalizada na primeira leitura do outro modo |
| `test_bastao_na_pagina_brincos_so_consulta` | em Brincos, a leitura mostra o brinco e não muda o estoque |
| `test_todas_as_paginas_abrem_e_a_ultima_fica_guardada` | todas as páginas abrem sem erro; o programa reabre na última usada |
| `test_sessoes_anteriores_duplo_clique_so_mostra` | duplo clique numa sessão antiga não a reabre |
| `test_brinco_num_animal_nao_fica_pendente_na_conferencia` | brinco que está num animal não aparece para resolver |
| `test_restaurar_backup_esquece_o_que_dava_para_apagar` | depois de restaurar um backup, não se apaga leitura do banco antigo |
| `test_janelas_abrem_sem_erro` | banco de dados, cadastro e debug abrem |
| `test_relatorios_gerados` | relatório da sessão e relatório geral, com todos os brincos e o selo |
| `test_erro_num_evento_nao_para_a_leitura` | um erro de gravação não interrompe a fila do bastão |
| `test_relatorio_so_quando_pedido_ou_sozinho_se_configurado` | finalizar não pergunta; o relatório sai pelo botão, ou sozinho se configurado |
| `test_carrega_e_entrega_preparacao` | a tela inicial carrega e abre direto, sem perguntar |
| `test_banco_ilegivel_oferece_restaurar` | com o banco ilegível, a tela inicial oferece restaurar e depois continua o início |
| `test_cadastro_seleciona_varios_e_a_leitura_nao_desmarca` | seleção de vários brincos, contador e botões; uma leitura nova não desfaz a seleção |
| `test_cadastro_exclui_os_selecionados_de_uma_vez` | a exclusão pede confirmação com a quantidade e apaga só os selecionados |
| `test_inserir_em_lote_na_sessao` | F4 abre o lote; a prévia mostra a faixa e acusa faixa inválida; cada brinco vira uma leitura; zeros à esquerda mantidos; o já lido conta como sem efeito; faixa grande demais não grava nada |
| `test_brincos_com_letra_digitados_e_em_lote` | número com letra digitado em minúsculas aparece e é gravado em maiúsculas; lote de R08 a R50 insere 43; letras diferentes no inicial e no final são recusadas; a busca acha pelo número com letra |
| `test_faixa_com_letras_na_frente` (em `test_identificacao.py`) | faixas com letras na frente, com e sem zeros, e final sem repetir a letra |
| `test_faixa_simples_e_com_zeros_a_esquerda`, `test_faixas_invalidas_explicam_o_motivo` (em `test_identificacao.py`) | geração da faixa de números e os motivos de recusa |
| `test_cmd_q_passa_pelo_fechamento_normal` | o comando de sair do macOS (Cmd+Q, Dock) chama o fechamento normal do programa |
| `test_so_fica_na_tela_o_que_serve_agora` | lista vazia, contador zerado, lote e local, cores e colunas sem valor ficam fora da tela até terem uso |
| `test_continuar_a_sessao_anterior` | o item do menu só aparece sem sessão aberta e reabre a última daquele modo; as leituras novas entram nela |
| `test_apagar_desfaz_a_leitura` | apagar o último e o selecionado; brinco criado pela leitura sai do cadastro; saída apagada devolve o brinco ao estoque com os dados de antes |
| `test_leitura_corrompida_avisa_e_nao_grava` | leitura recusada avisa em todas as telas, não grava nada e não abre sessão |
| `test_barra_lateral_diz_que_e_pelo_cabo` | a barra lateral diz quando a conexão é pelo cabo |
| `test_leitura_do_bastao_aparece_na_tela` | a leitura do bastão entra na lista sem abrir janela; a repetição imediata é ignorada |
| `test_tabela_ordena_pelo_titulo_e_mantem_a_ordem` | ordenar pelo título da coluna, inverter, manter após atualizar; números e datas em ordem certa |
| `test_menu_mais_opcoes` | os itens do menu mudam e salvam a configuração |
| `test_novo_com_numero_existente_nao_apaga_o_cadastro` | **Novo** com número já cadastrado avisa e não grava por cima |
| `test_fechamento_silencioso_e_unico` | fechamento a pedido do sistema não abre perguntas, marca o fechamento normal e ignora um segundo pedido |
| `test_sinal_do_sistema_fecha_direito` | um `SIGHUP` de verdade (como fechar a janela do Terminal) leva ao fechamento limpo |

### `test_recuperacao.py`: recuperação após travamento
| Teste | Confere |
|---|---|
| `test_retomar_depois_de_sigkill` | processo morto com `SIGKILL` no meio de uma saída: detecção, leituras preservadas, banco íntegro, retomada no modo e no motivo certos, continuação na mesma sessão, fim do aviso após fechar normalmente |
| `test_finalizar_depois_de_sigkill` | a opção "finalizar" encerra a sessão e gera o relatório |
| `test_tela_inicial_oferece_retomar` | a tela inicial para, diz quantos brincos estão salvos e oferece retomar |
| `test_janela_grava_marcador` | a janela atualiza o marcador a cada leitura |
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

### `test_contagem.py`: regras da contagem do rebanho (6 testes)
| Teste | Confere |
|---|---|
| `test_contar_um_lote_do_inicio_ao_fim` | contado, repetido, outro lote, outra fazenda, chip sem animal; evento na linha do tempo; finalizada não aceita leitura e não muda quando o rebanho muda |
| `test_fazenda_inteira_quando_o_lote_fica_vazio` | sem lote, todos os animais da fazenda são esperados |
| `test_so_uma_contagem_por_vez_e_fazenda_obrigatoria` | uma contagem em andamento por vez; observação alterável |
| `test_desfazer_leitura_tira_o_evento_do_animal` | apagar a leitura tira o evento e permite ler de novo |
| `test_trazer_os_de_fora_transfere_e_corrige_o_lote` | os de fora são transferidos, têm o lote corrigido e passam a contar |
| `test_relatorio_da_contagem` | o relatório traz totais, observações, faltantes e os de fora, com os textos protegidos |

### `test_interface_rebanho.py`: o módulo Rebanho na janela (11 testes)
| Teste | Confere |
|---|---|
| `test_barra_lateral_troca_a_tela_e_o_destino_do_bastao` | a barra lateral troca a página; no Rebanho a leitura não vira leitura de estoque |
| `test_dados_que_se_repetem_ficam_recolhidos` | em Identificar, os dados que valem para todos viram uma linha só |
| `test_contagem_nao_perde_animal_com_a_ficha_aberta` | com a ficha aberta, a leitura do bastão continua entrando na contagem |
| `test_identificar_animal_com_bastao_e_teclado` | chip pelo bastão, número, Enter, marca de fogo, Enter; campos fixos; setas; Cmd+Z e apagar selecionado |
| `test_identificar_recusa_e_explica` | sem fazenda, sem identificação, chip curto, chip repetido, brinco perdido |
| `test_nova_fazenda_pela_tela` | a janelinha de fazenda |
| `test_transferir_lendo_em_sequencia_e_desfazer` | bastão e digitação, já no destino, desconhecido, desfazer |
| `test_lista_de_animais_busca_e_transferencia_dos_selecionados` | busca, filtro por fazenda e transferência dos selecionados |
| `test_ficha_mostra_o_historico_e_anota_correcoes` | linha do tempo, fazendas por onde passou, brincos e correção |
| `test_contagem_passando_o_bastao` | a contagem inteira pela tela: placar, cada resposta, listas, Cmd+Z, digitação, retomada após fechar, trazer os de fora, finalizar com relatório e contagens anteriores |
| `test_finalizar_com_faltantes_pede_confirmacao` | sem confirmar, a contagem continua aberta; confirmando, os faltantes ficam gravados |

## Observações

- O processo morto com `SIGKILL` não abre janela. No macOS, um processo em segundo plano pode ficar esperando indefinidamente ao criar uma janela Tk. O fato de a janela gravar o marcador é conferido à parte, em `test_janela_grava_marcador`.
- **O que não é coberto por testes automáticos:** o Bluetooth de verdade e a aparência das janelas. Esses foram verificados com o bastão real: conexão, leituras em conferência, finalização com verificação, selo e relatório.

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
