// O que abre por cima da página. Cada desenho recebe (dados, j) e devolve {el, atualizar?, foco?, largo?}.
// j(nome, dados) pede uma ação à própria janela; os títulos usam h2.
"use strict";

const JANELAS = {};

/** Formulário com o botão principal, a mensagem de erro e o Enter funcionando. */
function formulario(filhos, rotulo, enviar, antes) {
  const erro = h("div.erro", { hidden: true, role: "alert" });
  const forma = h("form", { style: "display:contents", onsubmit: async (e) => {
    e.preventDefault();
    const r = await enviar(valores(forma));
    erro.hidden = !r?.erro;
    erro.textContent = r?.erro || "";
  } }, h("div.miolo", filhos, erro), h("div.botoes", antes, h("button.botao.forte.fim", { type: "submit" }, rotulo)));
  return forma;
}
const quieto = { quieto: true };        // o erro aparece dentro da janela, não num aviso

JANELAS.bastao = (d, j) => ({ classe: "estreito", el: [h("h2", "Qual é o bastão?"), h("div.miolo", d.aparelhos.map((a, i) =>
  h("button.opcao" + (a.provavel ? ".on" : ""), { onclick: () => j("conectar", { posicao: i }) }, a.nome, h("small", a.sinal > -65 ? "perto" : a.sinal > -85 ? "médio" : "longe"))))] });

JANELAS.balanca = (d, j) => ({ classe: "estreito", el: [h("h2", "Qual é a balança?"), h("div.miolo", d.aparelhos.map((a, i) =>
  h("button.opcao" + (a.provavel ? ".on" : ""), { onclick: () => j("conectar", { posicao: i }) }, a.nome, h("small", a.sinal > -65 ? "perto" : a.sinal > -85 ? "médio" : "longe"))))] });

JANELAS.formato_balanca = (d, j) => ({ classe: "estreito", el: [h("h2", "O programa entendeu a balança"), h("div.miolo",
  h("p", { style: "font-size:18.5px;margin:0" }, "Estes pesos que você digitou batem com o que ela manda:"), h("p.provas", d.provas.map((p) => h("b", p))),
  h("p", { style: "font-size:18.5px;margin:0" }, "Quer que o peso passe a entrar sozinho?")),
  h("div.botoes", h("button.botao", { onclick: () => j("fechar") }, "Não"), h("button.botao.forte.fim", { onclick: () => j("aceitar") }, "Sim, entrar sozinho"))] });

JANELAS.registro_balanca = (d, j) => ({ classe: "largo", el: [h("h2", "Registro da balança"), h("div.miolo.cheio", h("pre.registro", d.linhas.join("\n") || "Nada ainda. Conecte a balança pelo Bluetooth.")),
  h("div.botoes", h("button.botao.forte.fim", { disabled: !d.linhas.length, onclick: () => comArquivo("salvar_log", "balanca", "", (caminho) => j("salvar", { caminho })) }, "Salvar cópia…"))] });

JANELAS.apagar_guardadas = (d, j) => {
  const titulo = h("h2"), texto = h("p", { style: "font-size:18.5px;margin:0", role: "status" }), botoes = h("div.botoes"), voltar = () => botoes.querySelector(".voltar")?.focus({ preventScroll: true });
  const fechar = (rotulo) => h("button.botao.fim.voltar", { onclick: () => j("fechar") }, rotulo);
  return { classe: "estreito", el: [titulo, h("div.miolo", texto, botoes)], foco: voltar, atualizar(novo) {
    const n = novo.quantas, leituras = n === 1 ? "1 leitura" : `${n} leituras`;
    titulo.textContent = novo.passo === "pergunta" ? (n === 1 ? "Apagar a leitura guardada no bastão?" : `Apagar as ${leituras} guardadas no bastão?`) : "Leituras do bastão";
    texto.textContent = { contando: "Contando as leituras guardadas…", apagando: "Apagando… Deixe o bastão ligado e por perto.", fim: novo.texto,
      pergunta: `${novo.mudou ? "O número de leituras mudou, e nada foi apagado. " : ""}Elas saem da memória do bastão e não dá para desfazer. O que já está neste programa continua aqui.` }[novo.passo];
    botoes.replaceChildren(...(novo.passo === "pergunta" ? [fechar("Cancelar"), h("button.botao.forte.perigo", { onclick: () => j("confirmar", { quantas: n }) }, `Apagar ${leituras}`)] : novo.passo === "apagando" ? [] : [fechar("Fechar")]));
    voltar();
  } };
};

JANELAS.leituras = (d, j) => {
  const titulo = h("h2"), tabela = criarTabela({ aoAbrir: (tag, l, linha) => abrirMenu(linha, [["Editar cadastro", () => j("editar", { tag })], d.apagaveis.includes(tag) && ["Apagar esta leitura", () => j("apagar", { tag }), { perigo: true }]]) });
  return { classe: "largo", el: [titulo, h("div.miolo.cheio", tabela)], atualizar(novo) { d = novo; titulo.textContent = `${d.total} ${d.total === 1 ? "lido" : "lidos"} nesta sessão`; tabela.atualizar(d.tabela); } };
};

JANELAS.lote = (d, j) => {
  const inicial = campo("Do número", "inicial", "", { classe: ".grande" }), final = campo("Até o número", "final", "", { classe: ".grande" });
  const cores = paleta(d.cores, d.cor), aviso = h("div.certo", "\u00a0");
  const previa = comCalma(async () => {
    const r = (await j("previa", { inicial: inicial.entrada.value, final: final.entrada.value }, quieto)).valor || {};
    aviso.className = r.erro ? "erro" : "certo";
    aviso.textContent = r.erro || r.texto || "\u00a0";
  }, 80);
  for (const c of [inicial, final]) c.entrada.addEventListener("input", previa);
  inicial.entrada.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); final.entrada.focus(); } });
  return { el: [h("h2", "Vários em sequência"), formulario([h("div.forma", inicial, final), h("h3", "Cor"), cores, aviso], "Inserir", (v) => j("inserir", { ...v, cor: cores.cor }, quieto))], foco: () => inicial.entrada.focus() };
};

JANELAS.brinco = (d, j) => {
  const c = d.campos;
  let tipo = "eletronico";
  const chip = campo("Número do chip (15 dígitos)", "chip", "", { classe: ".inteira" }), cor = campo("Cor", "cor", d.cor, { opcoes: d.cores.map((x) => [x, x]) });
  const numero = campo(d.visual ? "Número" : "Número gravado", "numero_visual", c.numero_visual, { desligado: d.visual && !!d.tag });
  const tipos = trilho([], null, (t) => { tipo = t; arrumar(); });
  function arrumar() {
    tipos.mudar([["eletronico", "Com chip"], ["visual", "Só número"]], tipo);
    chip.hidden = !!d.tag || tipo !== "eletronico";
    cor.hidden = !!d.tag || tipo !== "visual";
    numero.hidden = !!d.tag && d.visual;
    numero.classList.toggle("inteira", cor.hidden);
  }
  arrumar();
  return { el: [d.tag ? h("h2", brinco(d.partes)) : h("h2", "Novo brinco"), formulario([!d.tag && h("div", { style: "margin-bottom:14px" }, tipos), h("div.forma", chip, cor, numero,
    campo("Descrição ou nome", "descricao", c.descricao, { classe: ".inteira" }), campo("Lote", "lote", c.lote, { sugestoes: d.lotes }), campo("Local", "local", c.local, { sugestoes: d.locais }),
    campo("Situação", "status", c.status || "ativo", { opcoes: d.situacoes, desligado: d.num_animal, classe: ".inteira" }), campo("Observação", "observacao", c.observacao, { classe: ".inteira" }))],
  "Salvar", (v) => j("salvar", { ...v, tipo }, quieto))], foco: () => (d.tag ? null : chip.entrada)?.focus() };
};

JANELAS.lidos_fora = (d, j) => {
  const titulo = h("h2"), lote = campo("Lote (opcional)", "lote", "", { sugestoes: d.lotes }), local = campo("Local (opcional)", "local", "", { sugestoes: d.locais });
  const tabela = criarTabela({ acoes: () => [], aoAbrir: (tag) => j("editar", { tag }) });
  const aplicar = (status) => j("aplicar", { tags: tabela.marcadas(), status, lote: lote.entrada.value, local: local.entrada.value });
  tabela.lastChild.remove();                  // as ações já ficam embaixo: a barra de marcados não faz falta
  let primeira = true;
  return { classe: "largo", el: [titulo, h("div.miolo.cheio", tabela), h("div.forma", { style: "margin-top:14px" }, lote, local),
    h("div.botoes", h("button.botao", { onclick: () => j("fechar") }, "Deixar como está"), h("button.botao.fim", { onclick: () => aplicar("perdido") }, "Marcar como perdidos"), h("button.botao.forte", { onclick: () => aplicar("ativo") }, "Pôr no estoque"))],
  atualizar(novo) {
    d = novo;
    titulo.textContent = `${d.total} ${d.total === 1 ? "lido que não está" : "lidos que não estão"} no estoque`;
    tabela.atualizar(d.tabela);
    if (primeira) tabela.marcarTodas();
    primeira = false;
  } };
};

JANELAS.backup = (d, j) => {
  const miolo = h("div.miolo");
  let detalhes = false;
  const escolherPasta = () => comArquivo("pasta", "", d.pasta, (caminho) => j("escolher_pasta", { caminho }));
  async function fazer() {
    if (!d.pasta && !(await escolherPasta())) return;
    j("fazer");
  }
  const automatico = async () => { if (d.pasta || (await escolherPasta())) j("alternar_auto"); };
  const restaurar = () => comArquivo("abrir_db", "", d.pasta, async (caminho) => {
    const r = await j("conferir", { caminho });
    if (r.erro === null && await confirmar("Restaurar este backup?", `${r.valor} toma o lugar de TODO o conteúdo atual. Antes, uma cópia do que está aqui agora é guardada.`, "Restaurar", true)) j("restaurar", { caminho });
  });
  function desenhar() {
    miolo.replaceChildren(h("p", { style: "font-size:19px;margin:0" }, d.ultimo ? `Último: ${d.ultimo}` : "Nenhum backup feito ainda."),
      h("div.botoes", { style: "margin-top:18px" }, h("button.botao.forte", { onclick: fazer }, "Fazer backup agora"), h("button.botao", { onclick: restaurar }, "Restaurar…")),
      h("div", { style: "margin-top:20px" }, chave(`Fazer sozinho ao fechar o programa (guarda os ${d.manter} últimos)`, d.auto, automatico)),
      h("h3", "Pasta"), h("div.caminho", d.pasta || "Escolha um pen drive, o iCloud ou o Google Drive."),
      h("div.botoes", { style: "margin-top:10px;gap:20px" }, h("button.ligacao", { onclick: escolherPasta }, d.pasta ? "Mudar a pasta…" : "Escolher a pasta…"), d.pasta && h("button.ligacao", { onclick: () => j("abrir_pasta") }, "Abrir a pasta")),
      h("h3", h("button.ligacao", { onclick: () => { detalhes = !detalhes; desenhar(); } }, detalhes ? "Esconder os detalhes do banco" : "Detalhes do banco de dados")),
      ...(detalhes ? [h("div.caminho", d.arquivo), h("div.caminho", `${d.tamanho}, com ${d.conteudo}`), h("div.caminho", { style: "margin-top:8px" }, d.verificacao), h("div.caminho", { style: "margin-top:8px" }, `Selo SHA-256: ${d.selo}`),
        h("div.botoes", { style: "margin-top:12px;gap:20px" }, h("button.ligacao", { onclick: () => j("verificar") }, "Verificar agora"), h("button.ligacao", { onclick: () => j("mostrar_arquivo") }, "Mostrar na pasta"))] : []));
  }
  return { el: [h("h2", "Backup"), miolo], atualizar(novo) { d = novo; desenhar(); } };
};

JANELAS.relatorios = (d, j) => {
  const miolo = h("div.miolo");
  const o = [["relatorio_sessao_auto", "Um ao finalizar cada sessão"], ["relatorio_geral_auto", "A situação geral ao fechar o programa"], ["abrir_relatorio", "Abrir no navegador assim que sair"]];
  return { el: [h("h2", "Relatórios"), miolo], atualizar(novo) {
    d = novo;
    miolo.replaceChildren(h("button.opcao", { style: "margin-top:0", onclick: () => j("geral") }, "Situação geral", h("small", "totais e todos os brincos")),
      d.tem_sessao ? h("button.opcao", { onclick: () => j("sessao") }, "Última sessão") : "",
      h("p", "Abrem no navegador. De lá dá para imprimir ou salvar em PDF."), h("h3", "Sozinhos"),
      chave("Emitir relatórios sozinho", !d.opcoes.confirmar_relatorio, () => j("alternar", { opcao: "confirmar_relatorio" })),
      ...(d.opcoes.confirmar_relatorio ? [] : o.map(([k, t]) => h("div", { style: "padding-left:32px" }, chave(t, d.opcoes[k], () => j("alternar", { opcao: k }))))),
      h("h3", "Pasta"), h("div.caminho", d.pasta), h("div.botoes", { style: "margin-top:10px;gap:20px" }, h("button.ligacao", { onclick: () => comArquivo("pasta", "", d.pasta, (caminho) => j("escolher_pasta", { caminho })) }, "Mudar a pasta…"),
        h("button.ligacao", { onclick: () => j("abrir_pasta") }, "Abrir a pasta")));
  } };
};

JANELAS.debug = (d, j) => {
  const situacao = h("div.caminho", { style: "white-space:pre-wrap;margin-top:12px" }), texto = h("div.letrinhas"), filtro = campo("Filtrar", "filtro", "");
  let ate = 0, regs = [], nivel = "DEBUG", pausa = false, viva = true;
  const niveis = ["DEBUG", "INFO", "WARNING", "ERROR"], ligadas = new Set(d.categorias), barra = h("div.botoes", { style: "margin-top:12px" });
  const passa = ([, n, cat, t]) => niveis.indexOf(n === "CRITICAL" ? "ERROR" : n) >= niveis.indexOf(nivel) && ligadas.has(cat) && t.toLowerCase().includes(filtro.entrada.value.trim().toLowerCase());
  const linha = (r) => h("div." + r[1], r[3]);
  const redesenhar = () => { texto.replaceChildren(...regs.filter(passa).slice(-1500).map(linha)); texto.scrollTop = texto.scrollHeight; };
  const desenharBarra = () => barra.replaceChildren(trilho(niveis.map((n) => [n, n]), nivel, (n) => { nivel = n; desenharBarra(); redesenhar(); }),
    ...d.categorias.map((c) => h("button.botao" + (ligadas.has(c) ? ".forte" : ""), { style: "height:44px;font-size:15px;padding:0 14px", onclick: () => { ligadas.has(c) ? ligadas.delete(c) : ligadas.add(c); desenharBarra(); redesenhar(); } }, c)));
  filtro.entrada.addEventListener("input", redesenhar);
  desenharBarra();
  (async () => {
    while (viva) {
      const r = (await j("linhas", { desde: ate }, quieto)).valor;
      if (r) {
        situacao.textContent = r.situacao;
        ate = r.ate;
        regs = regs.concat(r.registros).slice(-5000);
        const novos = r.registros.filter(passa);
        if (novos.length && !pausa) {
          const fim = texto.scrollTop + texto.clientHeight > texto.scrollHeight - 40;
          texto.append(...novos.map(linha));
          while (texto.children.length > 1500) texto.firstChild.remove();
          if (fim) texto.scrollTop = texto.scrollHeight;
        }
      }
      await new Promise((ok) => setTimeout(ok, 500));
    }
  })();
  const pausar = h("button.botao", { onclick: () => { pausa = !pausa; pausar.textContent = pausa ? "Continuar" : "Pausar"; if (!pausa) redesenhar(); } }, "Pausar");
  return { classe: "largo", el: [h("h2", "Modo debug"), situacao, barra, h("div.miolo.cheio", texto), h("div.botoes", filtro, pausar, h("button.botao", { onclick: async () => { await j("limpar"); regs = []; redesenhar(); } }, "Limpar"),
    h("button.botao.fim", { onclick: () => comArquivo("salvar_log", "debug", "", (caminho) => j("salvar", { caminho })) }, "Salvar cópia…"), h("button.botao", { onclick: () => j("mostrar_arquivo") }, "Abrir o arquivo"))],
  aoFechar: () => { viva = false; } };
};

JANELAS.atualizacao = (d, j) => {
  const miolo = h("div.miolo");
  let fechando = false;
  async function fechar() {
    if (fechando) return;
    fechando = true;
    const erro = await ponte().fechar_para_atualizar();
    fechando = false;
    if (erro) avisar(erro, "erro");
  }
  function desenhar() {
    const ocupado = d.estado === "procurando" || d.estado === "baixando" || d.estado === "pronta";
    miolo.replaceChildren(...[
      h("p", { style: "font-size:19px;margin:0" }, d.nova ? `Versão ${d.nova} disponível. Aqui está a ${d.atual}.` : d.estado === "procurando" ? "Procurando no GitHub…" : d.procurada ? `Você já está na versão mais nova (${d.atual}).` : `Versão instalada: ${d.atual}.`),
      d.nova && d.novidades.length ? h("ul", { style: "margin:16px 0 0;padding-left:22px;font-size:17px;line-height:1.45" }, d.novidades.map((n) => h("li", n))) : null,
      d.erro ? h("p", { style: "margin:16px 0 0;color:var(--erro, #ffb4a8)" }, d.erro) : null,
      d.nova && d.impedimento ? h("p", { style: "margin:16px 0 0" }, d.impedimento) : null,
      d.estado === "baixando" ? h("p", { style: "margin:16px 0 0" }, `Baixando e conferindo (${d.tamanho})…`) : null,
      d.estado === "pronta" ? h("p", { style: "margin:16px 0 0" }, "Conferido. O programa vai fechar e abrir de novo, já atualizado.") : null,
      h("div.botoes", { style: "margin-top:20px" }, ...[
        d.nova && !d.impedimento ? h("button.botao.forte", { disabled: ocupado, onclick: () => j("atualizar") }, "Atualizar agora") : null,
        h("button.botao", { disabled: ocupado, onclick: () => j("procurar") }, "Procurar de novo")].filter(Boolean)),
      h("div", { style: "margin-top:20px" }, chave("Procurar sozinho uma vez por dia", d.sozinha, () => j("alternar"))),
      h("p.caminho", { style: "margin-top:14px" }, "O arquivo baixado é conferido (SHA-256) antes da troca. Os dados não são tocados, e uma cópia do banco é guardada antes.")].filter(Boolean));
    if (d.estado === "pronta") fechar();
  }
  return { el: [h("h2", "Atualização"), miolo], atualizar(novo) { d = novo; desenhar(); } };
};

JANELAS.backup_falhou = (d, j) => ({ classe: "estreito", el: [h("h2", "O backup não foi feito"), h("div.miolo", h("p", "O programa ia fechar, mas o backup automático falhou. A pasta do backup está ligada ao computador?"), h("div.caminho", { style: "margin-top:12px" }, d.erro)),
  h("div.botoes", h("button.botao", { onclick: () => ponte().fechar_mesmo_assim() }, "Fechar sem backup"), h("button.botao.forte.fim", { onclick: () => j("fechar") }, "Voltar"))] });

JANELAS.fazenda = (d, j) => {
  const nome = campo("Nome da fazenda", "nome", d.campos.nome, { classe: ".inteira" });
  return { classe: "estreito", el: [h("h2", d.nova ? "Nova fazenda" : "Fazenda"), formulario(h("div.forma", nome, campo("Município", "municipio", d.campos.municipio, { classe: ".inteira" }),
    campo("Observação", "observacao", d.campos.observacao, { classe: ".inteira" })), "Salvar", (v) => j("salvar", v, quieto))], foco: () => nome.entrada.focus() };
};

JANELAS.transferir = (d, j) => ({ classe: "estreito", el: [h("h2", `Transferir ${d.total} ${d.total === 1 ? "animal" : "animais"}`), formulario(h("div.forma",
  campo("Para a fazenda", "fazenda_id", "", { opcoes: [["", "Escolha"], ...d.fazendas.map((f) => [f.id, f.nome])], classe: ".inteira" }), campo("Pasto (opcional)", "pasto", "", { sugestoes: d.pastos, classe: ".inteira" })),
"Transferir", (v) => j("confirmar", { fazenda_id: Number(v.fazenda_id) || null, pasto: v.pasto }, quieto))] });

JANELAS.baixa = (d, j) => {
  let situacao = d.baixas[0][0];
  const qual = trilho(d.baixas, situacao, (s) => { situacao = s; qual.mudar(d.baixas, s); });
  return { classe: "estreito", el: [h("h2", `Dar baixa em ${d.total} ${d.total === 1 ? "animal" : "animais"}`), formulario([h("p", "Saem do rebanho e das contagens. O histórico continua."), h("div", { style: "margin:16px 0" }, qual),
    h("div.forma", campo("Data", "data", d.hoje), campo("Motivo (opcional)", "motivo", "", { dica: "comprador, causa" }))], "Dar baixa", (v) => j("confirmar", { situacao, ...v }, quieto))] };
};

JANELAS.animal = (d, j) => {
  const titulo = h("h2"), direita = h("div"), s = d.sugestoes, c = d.campos;
  let aba = "tempo";
  const rotulos = [["marca_fogo", "Marca de fogo"], ["nome", "Nome"], ["sexo", "Sexo", { opcoes: [["", ""], ...d.sexos] }], ["categoria", "Categoria", { sugestoes: s.categoria }], ["raca", "Raça", { sugestoes: s.raca }], ["pelagem", "Pelagem"],
    ["nascimento", "Nascimento ou idade", { dica: "03/2025 ou 8 meses" }], ["origem", "Origem", { sugestoes: s.origem }], ["pasto", "Pasto", { sugestoes: s.pasto }], ["lote", "Lote", { sugestoes: s.lote }], ["numero_fertili", "Número no Fertili"], ["observacao", "Observação"]];
  const mais = [["peso_nascer", "Peso ao nascer"], ["desmame", "Desmame", { dica: "data" }], ["partos", "Partos"], ["chifre", "Chifre", { sugestoes: ["Mocho", "Aspado", "Amochado"] }], ["pai", "Pai"], ["mae", "Mãe"], ["rgn", "RGN"], ["rgd", "RGD"], ["registro", "Categoria de registro"], ["sisbov", "SISBOV"]];
  const ABAS = [["tempo", "Linha do tempo"], ["manejos", "Manejos"], ["fazendas", "Fazendas"], ["brincos", "Brincos"]];
  const abas = trilho(ABAS, aba, (a) => { aba = a; desenhar(); });
  const corpo = h("div", { style: "margin-top:20px" });
  const item = (titulo, quando, texto) => h("li", h("b", titulo), h("small", quando), texto && h("div", texto));
  function desenhar() {
    abas.mudar(ABAS, aba);
    corpo.replaceChildren(h("ul.tempo", aba === "tempo" ? d.eventos.map((e) => item(e.nome, e.data, e.texto))
      : aba === "manejos" ? (d.iatf.length || d.manejos.length ? [d.iatf.map((i) => item(i.nome, "", i.etapas.map(([e, q]) => `${e} ${q || "não feito"}`).join("  ·  "))), d.manejos.map((m) => item(m.nome, m.data, m.texto))] : h("p", "Nenhum manejo ainda."))
      : aba === "fazendas" ? d.fazendas.map((f) => item(f.nome, f.ate ? `${f.desde} a ${f.ate}` : `desde ${f.desde}`, f.pasto && `Pasto ${f.pasto}`))
        : d.brincos.map((b) => item(brinco(b), b.ate ? `até ${b.ate}` : `desde ${b.desde}`, b.motivo))));
  }
  const extras = mais.map(([k, r, o]) => campo(r, k, c[k], o)), maisDados = h("button.ligacao.inteira", { type: "button", onclick: () => { for (const e of extras) e.hidden = false; maisDados.remove(); extras[0].scrollIntoView({ block: "start" }); } }, "Pai, mãe, registro e mais");
  if (mais.some(([k]) => c[k])) maisDados.hidden = true;
  else for (const e of extras) e.hidden = true;
  const baixa = h("button.botao", { type: "button", onclick: () => d.situacao ? j("dar_baixa", { situacao: "rebanho" }) : darBaixa() });
  function darBaixa() {
    let situacao = d.baixas[0][0];
    const qual = trilho(d.baixas, situacao, (s) => { situacao = s; qual.mudar(d.baixas, s); });
    abrirLocal("Dar baixa no animal", (fechar) => {
      const erro = h("div.erro", { hidden: true, role: "alert" });
      const f = h("form", { onsubmit: async (e) => {
        e.preventDefault();
        const r = await j("dar_baixa", { situacao, ...valores(f) }, quieto);
        if (r.erro === null) return fechar();
        erro.hidden = false;
        erro.textContent = r.erro;
      } }, h("p", "Ele sai do rebanho e das contagens. O histórico continua."), h("div", { style: "margin:16px 0" }, qual),
      h("div.forma", campo("Data", "data", d.hoje), campo("Motivo (opcional)", "motivo", "")), erro, h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Dar baixa")));
      return f;
    }, "estreito");
  }
  const forma = h("form", { onsubmit: (e) => { e.preventDefault(); j("salvar", valores(forma)); } }, h("div.forma", rotulos.map(([k, r, o]) => campo(r, k, c[k], o)), extras, maisDados),
    h("div.botoes", h("button.botao.forte", { type: "submit" }, "Salvar"), baixa));
  direita.append(abas, corpo);
  return { classe: "largo", el: [titulo, h("div.ficha", forma, direita)], atualizar(novo) {
    d = novo;
    titulo.replaceChildren(brinco(d.partes), h("small", [`nº ${d.id}`, d.categoria, d.idade, d.fazenda, d.pasto && `pasto ${d.pasto}`, d.situacao].filter(Boolean).join("  ·  ")));
    baixa.textContent = d.situacao ? "Voltar ao rebanho" : "Dar baixa…";
    desenhar();
  } };
};

JANELAS.completar = (d, j) => ({ classe: "estreito", el: [h("h2", d.total === 1 ? "Completar 1 perfil" : `Completar ${d.total} perfis`), formulario([h("p", "O que ficar vazio não muda."), h("div.forma", { style: "margin-top:16px" },
  campo("Categoria", "categoria", "", { sugestoes: d.categorias }), campo("Sexo", "sexo", "", { opcoes: [["", "Não mudar"], ...d.sexos] }), campo("Nascimento ou idade", "nascimento", "", { dica: "8 meses" }), campo("Raça", "raca", "", { sugestoes: d.racas }))],
"Salvar", (v) => j("salvar", v, quieto))] });

JANELAS.manejos = (d, j) => {
  const tabela = criarTabela({ aoAbrir: (id, l, linha) => abrirMenu(linha, [["Ver os animais", () => j("ver", { manejo_id: id })], !d.nao_continuam.includes(id) && ["Continuar este manejo", () => j("continuar", { manejo_id: id })]].filter(Boolean)), vazio: () => "Nenhum manejo ainda." });
  return { classe: "largo", el: [h("h2", "Histórico de manejos"), h("div.miolo.cheio", tabela)], atualizar(novo) { d = novo; tabela.atualizar(d.tabela); } };
};

JANELAS.animais_do_manejo = (d, j) => {
  const titulo = h("h2"), abas = trilho([], null, (lista) => j("ver", { lista }));
  const tabela = criarTabela({ vazio: () => d.lista === "faltando" ? "Não falta nenhum." : "Nenhum animal ainda.", aoAbrir: (id, l, linha) => d.lista === "faltando" ? j("ficha", { linha: id }) : abrirMenu(linha, [["Abrir o perfil", () => j("ficha", { linha: id })], ["Tirar deste manejo", () => j("apagar", { linha: id }), { perigo: true }]]) });
  return { classe: "largo", el: [titulo, h("div", { style: "margin-top:16px" }, abas), h("div.miolo.cheio", tabela)], atualizar(novo) {
    d = novo;
    titulo.textContent = d.titulo;
    abas.mudar(d.listas.map(([k, nome, n]) => [k, `${nome}  ${n}`]), d.lista);
    tabela.atualizar(d.tabela);
  } };
};

JANELAS.confronto = (d, j) => {
  const conta = h("p"), abas = trilho([], null, (lista) => j("ver", { lista })), guardar = h("button.botao.forte", { onclick: () => j("guardar") });
  const fazenda = h("select", { "aria-label": "Fazenda da lista", onchange: () => j("fazenda", { fazenda_id: Number(fazenda.value) || null }) });
  const tabela = criarTabela({ vazio: () => "Nada aqui.", aoAbrir: (id) => j("ficha", { linha: id }) });
  return { classe: "largo", el: [h("h2", "Comparar com o Fertili"), conta, h("div", { style: "margin-top:16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap" }, abas, fazenda), h("div.miolo.cheio", tabela), h("div.botoes", guardar)], atualizar(novo) {
    d = novo;
    conta.textContent = `${d.no_fertili} ${d.no_fertili === 1 ? "animal" : "animais"} em ${d.arquivo}`;
    abas.mudar(d.listas.map(([k, nome, n]) => [k, `${nome}  ${n}`]), d.lista);
    fazenda.hidden = d.fazendas.length < 2;
    trocar(fazenda, d.fazendas, () => [h("option", { value: "" }, "Todas as fazendas"), d.fazendas.map((f) => h("option", { value: String(f.id) }, f.nome))]);
    fazenda.value = String(d.fazenda_id ?? "");
    guardar.hidden = !d.a_guardar;
    guardar.textContent = d.a_guardar === 1 ? "Guardar 1 número do Fertili" : `Guardar ${d.a_guardar} números do Fertili`;
    tabela.atualizar(d.tabela);
  } };
};

/** Copia na hora do clique: depois de uma espera, o sistema não deixa mais. */
function copiar(texto) {
  const area = h("textarea", { style: "position:fixed;opacity:0" });
  area.value = texto;
  document.body.append(area);
  area.select();
  const deu = document.execCommand("copy");
  area.remove();
  return deu;
}

JANELAS.lancar_fertili = (d, j) => {
  const abas = trilho([], null, (lista) => j("ver", { lista }));
  const tabela = criarTabela({ vazio: () => d.lista === "pendentes" ? "Nada a lançar." : "Nada lançado ainda.", aoAbrir: (id, l, linha) => {
    const [, manejo, tela, animais] = l.valores, texto = d.colar[id];
    abrirMenu(linha, d.lista === "pendentes" ? [
      texto && ["Copiar para o Fertili", () => copiar(texto) ? avisar(`Copiado. No Fertili, cole em Importar ${tela} e salve.`, "ok") : avisar("Não deu para copiar. Use Salvar planilha.", "erro")],
      texto && ["Salvar planilha…", () => comArquivo("salvar_csv", `Fertili ${tela}`, "", (caminho) => j("planilha", { manejo_id: id, caminho }))],
      animais > 0 && ["Já lancei no Fertili", () => j("marcar", { manejo_id: id })], "-", ["Ver os animais", () => j("animais", { manejo_id: id })]]
      : [["Ainda não lancei", () => j("marcar", { manejo_id: id, lancado: false })], ["Ver os animais", () => j("animais", { manejo_id: id })]]);
  } });
  return { classe: "largo", el: [h("h2", "Lançar no Fertili"), h("div", { style: "margin-top:16px" }, abas), h("div.miolo.cheio", tabela)], atualizar(novo) {
    d = novo;
    abas.mudar(d.listas.map(([k, nome, n]) => [k, `${nome}  ${n}`]), d.lista);
    tabela.atualizar(d.tabela);
  } };
};

JANELAS.lista_contagem = (d, j) => {
  const titulo = h("h2"), abas = trilho([], null, (lista) => j("ver", { lista })), trazer = h("button.botao.forte", { onclick: async () => {
    if (await confirmar("Trazer os de fora para cá?", `${d.de_fora} ${d.de_fora === 1 ? "animal consta" : "animais constam"} em outra fazenda ou outro lote. Passam a constar em ${d.onde}, e a mudança fica no histórico de cada um.`, "Trazer")) j("trazer");
  } }, "Trazer os de fora para cá");
  const tabela = criarTabela({ vazio: () => "Ninguém nesta lista.", aoAbrir: (id, l, linha) => d.lista === "faltando" ? j("ficha", { linha: id }) : abrirMenu(linha, [["Abrir a ficha", () => j("ficha", { linha: id })], ["Apagar esta leitura", () => j("apagar", { linha: id }), { perigo: true }]]) });
  const pe = h("div.botoes", h("span.fim"), trazer);
  return { classe: "largo", el: [titulo, h("div", { style: "margin-top:16px" }, abas), h("div.miolo.cheio", tabela), pe], atualizar(novo) {
    d = novo;
    titulo.textContent = d.onde;
    abas.mudar(d.listas.map(([k, nome, n]) => [k, `${nome}  ${n}`]), d.lista);
    pe.hidden = d.lista !== "fora" || !d.de_fora;
    tabela.atualizar(d.tabela);
  } };
};

JANELAS.contagens = (d, j) => {
  const tabela = criarTabela({ aoAbrir: (id) => j("relatorio", { contagem_id: id }), vazio: () => "Nenhuma contagem ainda." });
  return { classe: "largo", el: [h("h2", "Contagens anteriores"), h("p", "Clique numa para ver o relatório."), h("div.miolo.cheio", tabela)], atualizar(novo) { tabela.atualizar(novo.tabela); } };
};

JANELAS.ponto = (d, j) => {
  if (!d.tipo) return { classe: "estreito", el: [h("h2", "Este ponto não existe mais")] };
  const fazendas = [["", "Sem fazenda"], ...d.fazendas.map((f) => [String(f.id), f.nome])];
  return { classe: "estreito", el: [h("h2", h("i.bolinha", { style: `background:${d.cor}` }), d.tipo), h("p", d.marcado), formulario([h("div.forma",
    campo("O que é", "tipo", d.tipo, { sugestoes: d.tipos, classe: ".inteira" }), campo("Observação", "observacao", d.observacao, { classe: ".inteira" }),
    campo("Fazenda", "fazenda_id", String(d.fazenda_id ?? ""), { opcoes: fazendas, classe: ".inteira" })),
  h("p.lugar", h("span", d.coordenadas), h("button.ligacao", { type: "button", onclick: () => j("ver_no_mapa") }, "Ver no Google Maps"))], "Salvar", (v) => j("salvar", v, quieto),
  h("button.botao.apagar", { type: "button", onclick: async () => { if (await confirmar("Apagar este ponto?", SEM_VOLTA, "Apagar", true)) j("apagar"); } }, "Apagar…"))] };
};

JANELAS.combinado = (d, j) => {
  if (d.fechada) return { classe: "estreito", el: [h("h2", "Esta venda já foi finalizada")] };
  const preco = camposDoPreco(d);
  return { el: [h("h2", "Combinado da venda"), formulario([h("div.forma", campo("Comprador", "comprador", d.comprador, { sugestoes: d.compradores, classe: ".inteira" }), preco.el, campo("Data", "data", d.data), campo("GTA ou nota", "documento", d.documento),
    campo("Observação", "observacao", d.observacao, { classe: ".inteira" }))], "Salvar", (v) => j("salvar", { ...v, tipo: preco.tipo() }, quieto))] };
};

JANELAS.animais_da_venda = (d, j) => {
  const titulo = h("h2");
  const corrigir = (id) => abrirLocal("Qual é o peso?", (fechar) => formulario([campo("Peso em kg", "peso", "", { classe: ".grande" })], "Salvar", async (v) => { const r = await j("corrigir_peso", { linha: id, ...v }, quieto); if (!r.erro) fechar(); return r; }), "estreito");
  const tabela = criarTabela({ vazio: () => "Nenhum animal ainda.", aoAbrir: (id, l, linha) => abrirMenu(linha, [["Abrir o perfil", () => j("ficha", { linha: id })], d.aberta && ["Digitar o peso…", () => corrigir(id)], d.aberta && ["Tirar da venda", () => j("tirar", { linha: id }), { perigo: true }]].filter(Boolean)) });
  return { classe: "largo", el: [titulo, h("div.miolo.cheio", tabela)], atualizar(novo) { d = novo; titulo.textContent = d.titulo; tabela.atualizar(d.tabela); } };
};

JANELAS.pesos = (d) => {
  const tabela = criarTabela({ vazio: () => "Nenhum peso ainda." }), resumo = h("p", { style: "font-size:18.5px;margin:0 0 10px" });
  return { classe: "largo", el: [h("h2", d.titulo), h("div.miolo.cheio", h("div", { style: "padding:0 28px" }, resumo), tabela)], atualizar(novo) { resumo.textContent = novo.resumo; tabela.atualizar(novo.tabela); } };
};

JANELAS.pesagens = (d, j) => {
  const tabela = criarTabela({ vazio: () => "Nenhuma pesagem ainda.", aoAbrir: (id, l, linha) => abrirMenu(linha, [["Ver os pesos", () => j("ver", { pesagem_id: id })],
    ["Exportar para planilha…", () => comArquivo("salvar_csv", "Pesagem", "", (caminho) => j("planilha", { pesagem_id: id, caminho }))],
    !d.abertas.includes(id) && ["Continuar esta pesagem", () => j("continuar", { pesagem_id: id })],
    ["Apagar…", async () => { if (await confirmar("Apagar esta pesagem?", "Os pesos dela somem. O rebanho não muda.", "Apagar", true)) j("apagar", { pesagem_id: id }); }, { perigo: true }]].filter(Boolean)) });
  return { classe: "largo", el: [h("h2", "Pesagens feitas"), h("div.miolo.cheio", tabela)], atualizar(novo) { d = novo; tabela.atualizar(d.tabela); } };
};

JANELAS.vendas = (d, j) => {
  const tabela = criarTabela({ vazio: () => "Nenhuma venda ainda.", aoAbrir: (id, l, linha) => abrirMenu(linha, [["Ver romaneio", () => j("relatorio", { venda_id: id })], ["Ver os animais", () => j("ver", { venda_id: id })],
    ["Exportar para planilha…", () => comArquivo("salvar_csv", "Venda de gado", "", (caminho) => j("planilha", { venda_id: id, caminho }))],
    !d.abertas.includes(id) && ["Reabrir para corrigir…", async () => { if (await confirmar("Reabrir esta venda?", "Os animais voltam ao rebanho até você finalizar de novo.", "Reabrir")) j("reabrir", { venda_id: id }); }]].filter(Boolean)) });
  return { classe: "largo", el: [h("h2", "Vendas feitas"), h("div.miolo.cheio", tabela)], atualizar(novo) { d = novo; tabela.atualizar(d.tabela); } };
};
