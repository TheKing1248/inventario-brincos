// As páginas. Cada uma devolve {el, atualizar(dados, estado), foco(), menu(dados), desfazer(), f4()}.
"use strict";

const pagina = (nome, dados, opcoes) => acao("pagina." + nome, dados, opcoes);

// ---------- o palco: frase, número gigante e placar ----------
function palco() {
  const frase = h("div.frase"), prefixo = h("div.prefixo"), gigante = h("div.gigante"), detalhe = h("div.detalhe"), placar = h("div.placar"), extra = h("div", { style: "display:flow-root" });
  const el = h("section.palco", { "aria-live": "polite" }, frase, prefixo, gigante, detalhe, extra, placar);
  let ultimo = null, maximo = 256;
  /** O maior tamanho que cabe na largura e na altura da janela. */
  function ajustar() {
    const estilo = getComputedStyle(el), largura = el.clientWidth - parseFloat(estilo.paddingLeft) - parseFloat(estilo.paddingRight);
    const sobra = el.clientHeight - (gigante.offsetTop) - (detalhe.textContent || extra.firstChild ? detalhe.offsetHeight + 6 : 6) - extra.offsetHeight;
    const alto = Math.min(maximo, Math.max(72, sobra / 0.94));
    gigante.style.fontSize = "100px";
    const pedida = gigante.firstChild ? medir(gigante) : 1;
    gigante.style.fontSize = Math.floor(Math.min(alto, 100 * largura / pedida)) + "px";
  }
  function medir(alvo) {
    const r = document.createRange();
    r.selectNodeContents(alvo);
    return r.getBoundingClientRect().width / (alvo.getBoundingClientRect().width / alvo.offsetWidth || 1) + 4;
  }
  el.mostrar = (p, contador, opcoes = {}) => {
    maximo = p.titulo ? (contador ? 116 : 150) : opcoes.maximo || 256;
    if (ultimo !== p.n) {
      const chegou = ultimo !== null;
      ultimo = p.n;
      frase.replaceChildren(...[p.cor === "ok" || p.cor === "saida" ? icone("certo", 36, 2.6) : p.cor === "erro" || p.cor === "repetido" || p.cor === "novo" ? icone("atencao", 34, 2.6) : null, p.frase].filter(Boolean));
      frase.classList.toggle("longa", p.frase.length > 34);
      prefixo.replaceChildren(...[p.cor_brinco && bolinha(p.cor_brinco), p.prefixo].filter(Boolean));
      prefixo.hidden = !p.prefixo;
      gigante.textContent = p.titulo || p.numero;
      gigante.classList.toggle("titulo", !!p.titulo);
      gigante.hidden = !gigante.textContent;
      detalhe.textContent = p.detalhe;
      if (chegou) { el.classList.remove("chega"); void el.offsetWidth; el.classList.add("chega"); }
    }
    placar.replaceChildren(...(contador ? [h("b", String(contador[0])), h("small", contador[1])] : []));
    ajustar();
  };
  el.extra = extra;
  new ResizeObserver(ajustar).observe(el);
  document.fonts?.ready.then(ajustar);
  return el;
}

/** As últimas leituras. itens: [{prefixo, numero, cor_brinco, texto, tom}] ; menu(item) => itens do menu */
function fita() {
  const el = h("div.fita");
  el.mostrar = (itens, menu, lado) => trocar(el, [itens, lado?.map((l) => l && l[0])], () => [
    itens.map((p) => h("button" + (p.tom ? `.t-${p.tom}` : ""), { onclick: (e) => abrirMenu(e.currentTarget, menu(p)) },
      h("b", p.numero), h("small", p.cor_brinco && bolinha(p.cor_brinco), h("span", p.texto || p.prefixo)))),
    itens.length > 0 && h("div.lado", (lado || []).filter(Boolean).map(([texto, desenho, f]) => h("button", { onclick: f }, icone(desenho, 18), texto)))]);
  return el;
}

/** Campo grande do rodapé: Enter envia; só limpa se foi aceito. */
function campoDigitar(dica, enviar) {
  const el = h("input.campo", { placeholder: dica, autocomplete: "off", spellcheck: "false", "aria-label": dica });
  el.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter" || !el.value.trim()) return;
    const texto = el.value;
    el.value = "";                                  // já dá para digitar o próximo enquanto este é gravado
    if (!(await enviar(texto)) && !el.value) { el.value = texto; el.select(); }
  });
  return el;
}

/** Escolher entre animais com o mesmo número. */
const escolherAnimal = (achados, aoEscolher) => abrirLocal("Qual deles?", (fechar) => achados.map((a) => h("button.opcao", { onclick: () => { fechar(); aoEscolher(a); } }, a.texto, h("small", a.detalhe))), "estreito");

const TELAS = {};

// ======================= Início =======================
TELAS.inicio = () => {
  const modos = h("div.modos"), avisos = h("div.avisos-do-inicio");
  return {
    el: [avisos, modos],
    atualizar(d) {
      avisos.hidden = !d.avisos.length;        // só aparece quando há o que fazer
      trocar(avisos, d.avisos, () => d.avisos.map((a) => h("button", { onclick: () => acao(a.acao, a.dados) }, icone("atencao"), a.texto)));
      trocar(modos, d.modos, () => d.modos.map((m) => h(`button.${m.modo}`, { onclick: () => acao("app.escolher_modo", { modo: m.modo }) }, h("b", m.nome), h("p", m.texto), h("small", m.total), m.aberto && h("em", m.aberto))));
    },
    foco: () => {},
  };
};

// ======================= Entrada, Saída e Conferência =======================
TELAS.estoque = () => {
  const cena = palco(), ultimas = fita(), pe = h("footer.pe");
  const numero = campoDigitar("Digitar número", async (texto) => (await pagina("inserir", { texto })).valor);
  const cor = botaoDeCor(".botao", (c) => pagina("escolher_cor", { cor: c }));
  const opcao = h("div", { style: "display:contents" }), fim = h("div.fim", { style: "display:flex;gap:10px" });
  setasTrocamCor(numero, cor);
  pe.append(numero, cor, opcao, fim);
  let d;

  function loteELocal() {
    abrirLocal("Lote e local", (fechar) => {
      const forma = h("form", { onsubmit: (e) => { e.preventDefault(); pagina("opcoes", valores(forma)); fechar(); } },
        h("p", "Valem para todos os próximos brincos que entrarem."),
        h("div.forma", { style: "margin-top:18px" }, campo("Lote", "lote", d.lote, { sugestoes: d.lotes }), campo("Local", "local", d.local, { sugestoes: d.locais })),
        h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Pronto")));
      return forma;
    }, "estreito");
  }
  const menuDaLeitura = (p) => [["Editar cadastro", () => acao("app.editar_brinco", { tag: p.tag })], ["Apagar esta leitura", () => pagina("apagar", { tag: p.tag }), { perigo: true }]];
  function comNome() {
    abrirLocal("Sessão com nome", (fechar) => {
      const forma = h("form", { onsubmit: async (e) => { e.preventDefault(); if ((await pagina("nova_com_nome", valores(forma))).erro === null) fechar(); } },
        h("div.forma", campo("Nome", "nome", `${d.titulo} ${new Date().toLocaleDateString("pt-BR")}`, { classe: ".inteira" }), campo("Local (opcional)", "local", "", { classe: ".inteira", sugestoes: d.locais })),
        h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Começar")));
      return forma;
    }, "estreito");
  }
  return {
    el: [cena, ultimas, pe],
    atualizar(dados, estado) {
      d = dados;
      cena.mostrar(estado.painel, d.feitos === null ? null : [d.feitos, d.legenda]);
      ultimas.mostrar(d.ultimas, menuDaLeitura, [d.pode_apagar && ["Apagar última", "volta", () => pagina("apagar")], d.lidos > d.ultimas.length && [`Ver todas (${d.lidos})`, "lista", () => pagina("ver_leituras")]]);
      cor.mudar(d.cor, d.cores);
      trocar(opcao, [d.modo, d.lote, d.local, d.motivo], () =>
        d.modo === "entrada" ? h("button.botao.encolhe", { onclick: loteELocal }, h("span", [d.lote && `Lote ${d.lote}`, d.local].filter(Boolean).join("  ·  ") || "Lote e local"))
          : d.modo === "saida" ? trilho(d.motivos.map((m) => [m, m[0].toUpperCase() + m.slice(1)]), d.motivo, (motivo) => pagina("opcoes", { motivo })) : null);
      trocar(fim, [d.em_andamento, d.pode_relatorio, d.continuar], () => [
        d.em_andamento && h("button.botao.forte", { onclick: () => pagina("finalizar") }, "Finalizar"),
        d.pode_relatorio && h("button.botao", { onclick: () => pagina("relatorio") }, "Ver relatório"),
        d.pode_relatorio && d.continuar !== null && h("button.botao", { onclick: () => pagina("continuar_anterior") }, "Continuar lendo")]);
    },
    foco: () => numero.focus(),
    desfazer: () => pagina("apagar"),
    f4: () => pagina("abrir_lote"),
    menu: () => [["Inserir vários em sequência…", () => pagina("abrir_lote")],
      d.continuar !== null && [`Continuar a anterior (${d.continuar} ${d.continuar === 1 ? "brinco" : "brincos"})`, () => pagina("continuar_anterior")],
      ["Começar sessão com nome…", comNome]],
  };
};

// ---------- moldura das páginas de lista ----------
function lista(tabela, filtros) {
  const titulo = h("h1"), sub = h("p"), botoes = h("div.fim");
  const alto = h("section.alto", h("div", titulo, sub), botoes);
  const el = [alto, filtros && h("div.filtros", filtros), h("section.folha", tabela)].filter(Boolean);
  el.titulo = (grande, pequeno, texto, acoes) => {
    trocar(titulo, [grande, pequeno], () => [String(grande), pequeno && h("small", pequeno)].map((f) => f instanceof Node ? f : document.createTextNode(f || "")));
    sub.textContent = texto || "";
    sub.hidden = !texto;
    trocar(botoes, (acoes || []).filter(Boolean).map((a) => [a[0], a[2]]), () => (acoes || []).filter(Boolean).map(([r, f, c]) => h("button.botao" + (c || ""), { onclick: f }, r)));
  };
  return el;
}
function caixaDeBusca(aoBuscar) {
  const entrada = h("input", { placeholder: "Buscar ou passar o bastão", autocomplete: "off", spellcheck: "false" });
  const buscar = comCalma(() => aoBuscar(entrada.value));
  entrada.addEventListener("input", () => { el.pendente = true; buscar(); });
  entrada.addEventListener("keydown", (e) => { if (e.key === "Escape" && entrada.value) { e.stopPropagation(); entrada.value = ""; aoBuscar(""); } });
  const el = h("label.busca", icone("busca"), entrada);
  el.entrada = entrada;
  /** O bastão também busca: põe no campo o que o programa está mostrando, sem atrapalhar quem digita. */
  el.mudar = (texto) => { if (!el.pendente && entrada.value !== texto) entrada.value = texto; el.pendente = false; };
  return el;
}
const milhar = (n) => n.toLocaleString("pt-BR");

// ======================= Brincos =======================
TELAS.brincos = () => {
  let d;
  const busca = caixaDeBusca((texto) => pagina("buscar", { texto, filtro: d.filtro }));
  const filtro = trilho([], null, (f) => pagina("buscar", { texto: busca.entrada.value, filtro: f }));
  const tabela = criarTabela({
    aoAbrir: (tag) => pagina("editar", { tag }),
    acoes: (tags) => [["Excluir…", () => excluir(tags), ".forte"]],
    vazio: () => d.nao_achado ? [h("b", "Não está cadastrado"), brinco(d.nao_achado)] : d.busca || d.filtro !== "todos" ? "Nenhum brinco com essa busca." : [h("b", "Nenhum brinco ainda"), "Passe o bastão em Entrada para começar."],
  });
  async function excluir(tags) {
    const n = tags.length;
    if (await confirmar(n === 1 ? "Excluir este brinco?" : `Excluir ${n} brincos?`, "Saem do cadastro. As leituras antigas continuam guardadas. Se o animal foi vendido ou morreu, prefira mudar a situação.", n === 1 ? "Excluir" : `Excluir ${n}`, true)) pagina("excluir", { tags });
  }
  const el = lista(tabela, [busca, filtro]);
  return {
    el, tabela, foco: () => busca.entrada.focus(),
    atualizar(dados) {
      d = dados;
      el.titulo(milhar(d.total), d.legenda);
      busca.mudar(d.busca);
      filtro.mudar(d.filtros, d.filtro);
      tabela.atualizar(d.tabela);
    },
    menu: () => [["Cadastrar um brinco…", () => acao("app.editar_brinco")],
      ["Exportar para planilha…", () => comArquivo("salvar_csv", "cadastro de brincos", "", (caminho) => pagina("exportar", { caminho }))],
      ["Importar de uma planilha…", () => comArquivo("abrir_csv", "", "", (caminho) => pagina("importar", { caminho }))]],
  };
};

// ======================= Resultado da conferência =======================
TELAS.resultado = () => {
  let d;
  const listas = trilho([], null, (l) => pagina("ver_lista", { lista: l })), resolver = h("button.botao.forte.fim", { onclick: () => pagina("resolver"), style: "height:54px" });
  const tabela = criarTabela({ aoAbrir: (tag) => pagina("editar", { tag }), vazio: () => d.lista === "falta" ? [h("b", "Nada faltando"), "Todos os brincos do estoque foram lidos."] : "Nenhum brinco nesta lista." });
  const el = lista(tabela, [listas, resolver]);
  function filtrar() {
    abrirLocal("Filtrar o resultado", (fechar) => {
      const forma = h("form", { onsubmit: (e) => { e.preventDefault(); pagina("filtrar", valores(forma)); fechar(); } },
        h("div.forma", campo("Lote", "lote", d.filtro.lote, { sugestoes: d.lotes }), campo("Local", "local", d.filtro.local, { sugestoes: d.locais }),
          campo("Tipo", "tipo", d.filtro.tipo, { opcoes: [["", "Todos"], ...d.tipos], classe: ".inteira" })),
        h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Filtrar")));
      return forma;
    }, "estreito");
  }
  return {
    el, tabela,
    atualizar(dados) {
      d = dados;
      el.titulo(d.sessao ? (d.faltam ? `Faltam ${milhar(d.faltam)}` : "Tudo certo") : "Resultado", d.sessao ? `de ${milhar(d.esperados)}` : "", d.sessao + (d.filtrando ? "  ·  filtrado" : ""),
        [d.filtrando && ["Tirar o filtro", () => pagina("filtrar", {})], ["Concluir", () => acao("app.abrir", { pagina: "conferencia" }), ".forte"]]);
      listas.mudar(d.listas.map(([k, nome, n]) => [k, `${nome}  ${n}`]), d.lista);
      resolver.hidden = !d.resolver;
      resolver.textContent = `Resolver ${d.resolver} fora do estoque`;
      tabela.atualizar(d.tabela);
    },
    cor: (dados) => !dados.sessao ? "espera" : dados.faltam ? "erro" : "ok",
    menu: () => d.sessao ? [["Continuar lendo", () => pagina("continuar_lendo")], ["Ver relatório", () => pagina("relatorio")],
      ["Exportar para planilha…", () => comArquivo("salvar_csv", "conferencia", "", (caminho) => pagina("exportar", { caminho }))], ["Filtrar por lote…", filtrar]] : [],
  };
};

// ======================= Sessões anteriores =======================
TELAS.sessoes = () => {
  let d;
  async function continuar(id) {
    if (d.aberta && d.aberta.id !== id && !(await confirmar("Continuar esta sessão?", `“${d.aberta.nome}” está em andamento e será finalizada.`, "Continuar"))) return;
    pagina("continuar", { sessao_id: id });
  }
  const tabela = criarTabela({
    aoAbrir: (id, l, linha) => abrirMenu(linha, [["Ver", () => pagina("ver", { sessao_id: id })], ["Ver relatório", () => pagina("relatorio", { sessao_id: id })], ["Continuar esta sessão", () => continuar(id)]]),
    vazio: () => "Nenhuma sessão ainda.",
  });
  const el = lista(tabela);
  return { el, tabela, atualizar(dados) { d = dados; el.titulo("Sessões", "", "Clique numa para ver ou continuar."); tabela.atualizar(d.tabela); } };
};

// ======================= Celular =======================
TELAS.celular = () => {
  const painel = palco(), ver = h("div.escolhas.menor"), cartoes = h("div.trocas");
  painel.extra.append(ver);
  const troca = (desenho, titulo, aoClicar, classe = "") => {
    const texto = h("small"), el = h("button" + classe, { onclick: async () => { el.disabled = true; try { await aoClicar(); } finally { el.disabled = false; } } }, icone(desenho, 32), h("span", h("b", titulo), texto));
    el.texto = texto;
    return el;
  };
  // a recusa toma a tela inteira, então o aviso pequeno sobra
  const sincronizar = troca("bluetooth", "Sincronizar", () => pagina("sincronizar"), ".forte");
  const trazer = troca("trazer", "Trazer arquivo", () => comArquivo("abrir_celular", "", "", (caminho) => acao("app.trazer_do_celular", { caminho }, { quieto: true })));
  const levar = troca("levar", "Levar arquivo", () => comArquivo("salvar_json", "rebanho para o celular", "", (caminho) => acao("app.levar_para_o_celular", { caminho }, { quieto: true })));
  sincronizar.texto.textContent = "por Bluetooth, sem arquivo";
  trazer.texto.textContent = "feito no campo";
  const backup = troca("levar", "Backup", () => acao("app.abrir_backup"));
  const quando = h("p.ultima-troca");
  cartoes.append(sincronizar, trazer, levar, backup);
  return {
    el: [painel, quando, cartoes],
    atualizar(d) {
      backup.texto.textContent = d.ultimo_backup ? `último em ${d.ultimo_backup}` : "nenhum feito ainda";
      quando.textContent = d.ultima_troca ? `Última troca com o celular: ${d.ultima_troca}` : "";
      quando.hidden = d.trocando || !d.ultima_troca;
      levar.texto.textContent = d.animais ? `${milhar(d.animais)} ${d.animais === 1 ? "animal" : "animais"}` : `${milhar(d.brincos)} ${d.brincos === 1 ? "brinco" : "brincos"}`;
      cartoes.hidden = d.trocando;
      trocar(ver, [d.arquivo, d.leituras, d.contagens, d.manejos, d.vendas, d.pesagens, d.pontos, d.trocando, d.codigos, d.diferencas], () => [
        d.diferencas > 0 && !d.trocando && h("button.on", { onclick: () => acao("app.abrir", { pagina: "diferencas" }) }, "Escolher o que manter"),
        d.codigos.map((codigo) => h("button.on", { onclick: () => pagina("escolher", { codigo }) }, d.codigos.length === 1 ? "É este" : codigo)),
        d.trocando && h("button", { onclick: () => pagina("cancelar") }, "Cancelar"),
        d.arquivo && h("button", { onclick: () => pagina("mostrar_arquivo") }, "Mostrar o arquivo"),
        d.leituras && h("button", { onclick: () => acao("app.abrir", { pagina: "sessoes" }) }, "Ver as sessões"),
        d.contagens && h("button", { onclick: () => acao("app.abrir", { pagina: "contagem" }) }, "Ver as contagens"),
        d.manejos && h("button", { onclick: async () => { await acao("app.abrir", { pagina: "manejo" }); pagina("anteriores"); } }, "Ver os manejos"),
        d.vendas && h("button", { onclick: async () => { await acao("app.abrir", { pagina: "venda" }); pagina("anteriores"); } }, "Ver as vendas"),
        d.pesagens && h("button", { onclick: async () => { await acao("app.abrir", { pagina: "pesar" }); pagina("anteriores"); } }, "Ver as pesagens"),
        d.pontos && h("button", { onclick: () => acao("app.abrir", { pagina: "pontos" }) }, "Ver os pontos")]);
      ver.hidden = !ver.childElementCount;
      painel.mostrar(d.resposta);
    },
    cor: (d) => d.resposta.cor,
  };
};

// ======================= Diferenças entre o celular e o computador =======================
TELAS.diferencas = () => {
  const painel = palco(), lados = h("div.lados"), pe = h("footer.pe");
  let vista = null, livre = 0;
  const pedir = (nome, dados) => { if (performance.now() > livre) pagina(nome, dados); };
  return {
    el: [painel, lados, pe],
    atualizar({ pergunta: p }) {
      if (!p || p.id === vista) return;
      vista = p.id;
      livre = performance.now() + 350;              // o segundo clique de um clique duplo não responde a próxima
      painel.mostrar({ n: p.id, cor: "repetido", frase: `Qual deseja manter?${p.total > 1 ? `  ${p.vez} de ${p.total}` : ""}`, prefixo: p.prefixo, cor_brinco: p.cor_brinco, numero: p.numero,
        detalhe: [p.campo, p.detalhe].filter(Boolean).join("  ·  ") }, null, { maximo: 170 });
      lados.replaceChildren(...p.lados.map((l) => h("button", { onclick: () => pedir("manter", { id: p.id, lado: l.lado }) },
        h("span.nome", icone(l.lado, 24), l.nome), h(l.valor.length > 40 ? "b.longo" : "b", l.valor), h("small", l.quando), h("span.manter", "Manter este"))));
      pe.replaceChildren(h("button.botao", { onclick: () => pedir("deixar_para_depois", { id: p.id }) }, "Escolher depois"));
    },
    cor: () => "repetido",
  };
};

// ======================= Monitor do bastão =======================
TELAS.monitor = () => {
  const texto = h("div.letrinhas"), el = lista(h("div", { style: "display:contents" }, texto));
  return { el, atualizar(d) { el.titulo("Monitor", "do bastão"); const fim = texto.scrollTop + texto.clientHeight > texto.scrollHeight - 30; texto.textContent = d.linhas.join("\n") || "Nada recebido ainda. Passe um brinco no bastão."; if (fim) texto.scrollTop = texto.scrollHeight; } };
};

// ======================= Identificar =======================
TELAS.identificar = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const opcoes = { autocomplete: "off", spellcheck: "false" };
  const chip = h("input", { ...opcoes, placeholder: "passe o bastão" }), numero = h("input", { ...opcoes, placeholder: "0000" }), marca = h("input", { ...opcoes, placeholder: "00" });
  const cor = botaoDeCor(".corzinha", (c) => pagina("escolher_cor", { cor: c }));
  const rotuloDoChip = h("span", "Chip"), caixaDaMarca = h("label", "Marca de fogo", marca);
  const trio = h("div.trio", h("label.chip", rotuloDoChip, chip), h("label", "Número do brinco", numero, cor), caixaDaMarca);
  const fazenda = h("button.botao.encolhe", { onclick: () => fixos() }), gravarJa = h("button.botao.forte.fim", { onclick: () => gravar() }, "Gravar");
  pe.append(fazenda, gravarJa);
  setasTrocamCor(numero, cor);
  let d, chipN = null;

  async function gravar() {
    if (!d.fazenda_id) return fixos();
    if ((await pagina("gravar", { chip: chip.value, numero: numero.value, marca: marca.value })).valor) limpar();
    numero.focus();
  }
  function limpar() { chip.value = numero.value = marca.value = ""; }
  const passar = (de, para) => de.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); const alvo = para(); alvo ? alvo.focus() : gravar(); } });
  passar(chip, () => numero);
  passar(numero, () => d.pedir_marca ? marca : null);
  passar(marca, () => null);
  trio.addEventListener("keydown", (e) => { if (e.key === "Escape") { limpar(); pagina("limpar"); numero.focus(); } });

  function fixos() {
    if (!d.fazendas.length) return pagina("nova_fazenda");
    abrirLocal("Os próximos animais", (fechar) => {
      let pedir = d.pedir_marca;
      const f = d.fixos, s = d.sugestoes;
      const marcaDeFogo = h("div"), desenhar = () => marcaDeFogo.replaceChildren(chave("Os animais têm marca de fogo", pedir, () => { pedir = !pedir; desenhar(); }));
      desenhar();
      const forma = h("form", { onsubmit: async (e) => {
        e.preventDefault();
        const v = valores(forma);
        if ((await pagina("mudar_fixos", { ...v, fazenda_id: Number(v.fazenda_id) || null, pedir_marca: pedir })).erro === null) fechar();
      } }, h("p", "Tudo aqui vale para cada animal gravado, até você mudar. Só a fazenda é obrigatória."),
      h("div.forma", { style: "margin-top:18px" },
        campo("Fazenda", "fazenda_id", d.fazenda_id ?? "", { opcoes: [...(d.fazenda_id ? [] : [["", "Escolha"]]), ...d.fazendas.map((x) => [x.id, x.nome])], classe: ".inteira" }),
        campo("Pasto", "pasto", f.pasto, { sugestoes: s.pasto }), campo("Lote", "lote", f.lote, { sugestoes: s.lote }),
        campo("Sexo", "sexo", f.sexo, { opcoes: [["", "Não informar"], ...d.sexos] }), campo("Raça", "raca", f.raca, { sugestoes: s.raca }),
        campo("Categoria", "categoria", f.categoria, { sugestoes: s.categoria }), campo("Nascimento ou idade", "nascimento", f.nascimento, { sugestoes: s.nascimento, dica: "03/2025 ou 8 meses" }),
        campo("Origem", "origem", f.origem, { sugestoes: s.origem, classe: ".inteira" })), marcaDeFogo,
      h("div.botoes", h("button.ligacao", { type: "button", onclick: () => { fechar(); pagina("nova_fazenda"); } }, "Nova fazenda…"), h("button.botao.forte.fim", { type: "submit" }, "Pronto")));
      return forma;
    });
  }
  return {
    el: [cena, trio, ultimos, pe],
    atualizar(dados, estado) {
      const primeira = !d;
      d = dados;
      cena.mostrar(estado.painel, d.gravados ? [d.gravados, d.gravados === 1 ? "animal" : "animais"] : null, { maximo: 190 });
      if (chipN !== d.chip_n) {
        chipN = d.chip_n;
        if (chip.value && d.chip && chip.value !== d.chip && (numero.value || marca.value)) {     // outro animal: o número do anterior não vai para este
          numero.value = marca.value = "";
          avisar("O anterior não foi gravado.", "erro");
        }
        chip.value = d.chip;
        if (d.chip && !primeira && !janelaAberta()) numero.focus();
      }
      rotuloDoChip.textContent = d.chip_novo ? "Chip (novo, será cadastrado)" : "Chip";
      cor.mudar(d.cor, d.cores);
      caixaDaMarca.hidden = !d.pedir_marca;
      trocar(fazenda, d.resumo, () => h("span", d.resumo || (d.fazendas.length ? "Escolher a fazenda" : "Cadastrar a fazenda")));
      fazenda.classList.toggle("forte", !d.fazenda_id);
      gravarJa.hidden = !d.fazenda_id;
      ultimos.mostrar(d.ultimos, (p) => [["Abrir a ficha", () => pagina("ficha", { animal_id: p.id })], ["Apagar este animal", () => pagina("apagar", { animal_id: p.id }), { perigo: true }]],
        [["Apagar último", "volta", () => pagina("apagar")]]);
      ultimos.hidden = !d.ultimos.length;
    },
    foco: () => numero.focus(),
    desfazer: () => pagina("apagar"),
    menu: () => [["Limpar os campos", () => { limpar(); pagina("limpar"); }], ["Fazenda, pasto, lote, raça…", fixos]],
  };
};

/** Escolha da fazenda em botões grandes. */
const fazendasGrandes = (fazendas, atual, aoEscolher, aoCriar) => h("div.escolhas", fazendas.map((f) => h("button" + (f.id === atual ? ".on" : ""), { onclick: () => aoEscolher(f) }, f.nome)),
  !fazendas.length && h("button", { onclick: aoCriar }, "Cadastrar a primeira fazenda"));
const novaFazenda = () => acao("app.nova_fazenda");

// ======================= Transferir =======================
TELAS.transferir = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const texto = campoDigitar("Brinco, chip ou marca", async (t) => { const r = (await pagina("digitar", { texto: t })).valor; if (!r?.achados) return r; escolherAnimal(r.achados, (a) => { texto.value = ""; pagina("escolher_animal", { animal_id: a.animal_id }); }); return false; }), destino = h("button.botao.forte.fim", { onclick: () => mudar() });
  pe.append(texto, destino);
  let d;
  function mudar() {
    abrirLocal("Levar para", (fechar) => {
      const forma = h("form", { onsubmit: (e) => { e.preventDefault(); const v = valores(forma); pagina("escolher", { fazenda_id: Number(v.fazenda_id), pasto: v.pasto }); fechar(); } },
        h("div.forma", campo("Fazenda", "fazenda_id", d.destino_id, { opcoes: d.fazendas.map((f) => [f.id, f.nome]), classe: ".inteira" }), campo("Pasto (opcional)", "pasto", d.pasto, { sugestoes: d.pastos, classe: ".inteira" })),
        h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Pronto")));
      return forma;
    }, "estreito", () => pagina("mudando_destino", { aberta: false }));
    pagina("mudando_destino", { aberta: true });
  }
  return {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      const f = d.fazendas.find((x) => x.id === d.destino_id);
      trocar(cena.extra, [!!f, d.fazendas], () => !f && fazendasGrandes(d.fazendas, null, (x) => pagina("escolher", { fazenda_id: x.id }), novaFazenda));
      cena.mostrar(estado.painel, d.feitos ? [d.feitos, d.feitos === 1 ? "transferido" : "transferidos"] : null);
      pe.hidden = !f;
      destino.textContent = f ? `Para ${f.nome}${d.pasto ? `, ${d.pasto}` : ""}` : "";
      ultimos.mostrar(d.ultimos, (p) => [["Desfazer esta transferência", () => pagina("apagar", { evento_id: p.id }), { perigo: true }]], [["Desfazer última", "volta", () => pagina("apagar")]]);
    },
    foco: () => texto.focus(),
    desfazer: () => pagina("apagar"),
    menu: () => d.destino_id ? [["Mudar o destino ou o pasto…", mudar]] : [],
  };
};

// ======================= Contagem =======================
TELAS.contagem = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const texto = campoDigitar("Digitar", async (t) => { const r = (await pagina("digitar", { texto: t })).valor; if (!r?.achados) return r; escolherAnimal(r.achados, (a) => { texto.value = ""; pagina("escolher_animal", { animal_id: a.animal_id }); }); return false; }), listas = h("div", { style: "display:flex;gap:10px" }), fim = h("div.fim", { style: "display:flex;gap:10px" });
  const trocarBrinco = h("button.botao", { onclick: () => pagina("trocar_brinco") }, "Trocar brinco");
  pe.append(texto, listas, trocarBrinco, fim);
  let d, escolha = { fazenda_id: null, lote: "" }, detalhes = false;
  async function finalizar() {
    if (d.faltando && !(await confirmar(d.faltando === 1 ? "Falta 1 animal" : `Faltam ${d.faltando} animais`, `Dos ${d.esperados} esperados. Finalizar assim mesmo? Eles ficam registrados como faltando.`, "Finalizar"))) return;
    pagina("finalizar");
  }
  function escolher() {
    if (d.fazendas.length === 1) escolha.fazenda_id = d.fazendas[0].id;
    const f = d.fazendas.find((x) => x.id === escolha.fazenda_id);
    const nome = h("input", { name: "nome", value: d.nome, "aria-label": "Nome da contagem" }), resp = h("input", { name: "responsavel", placeholder: "Responsável" }), obs = h("input", { name: "observacao", placeholder: "Observações" });
    const extras = h("div.escolhas.menor", { style: "margin-top:16px" }, detalhes ? [nome, resp, obs] : h("button", { onclick: () => { detalhes = true; redesenhar(); } }, "Pôr nome e responsável"));
    escolha.extras = () => detalhes ? valores(extras) : { nome: d.nome };
    return [fazendasGrandes(d.fazendas, escolha.fazenda_id, (x) => { escolha.fazenda_id = x.id; escolha.lote = ""; redesenhar(); }, novaFazenda),
      f && f.lotes.length > 0 && h("div.escolhas.menor", { style: "margin-top:16px" }, ["", ...f.lotes].map((l) => h("button" + (l === escolha.lote ? ".on" : ""), { onclick: () => { escolha.lote = l; redesenhar(); } }, l ? `Lote ${l}` : "Fazenda inteira"))),
      f && extras];
  }
  let estadoAtual;
  function redesenhar() { cena.extra._marca = null; api.atualizar(d, estadoAtual); }
  const api = {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      estadoAtual = estado;
      const escolhendo = !d.andando && !d.pode_relatorio;
      trocar(cena.extra, [escolhendo, d.fazendas, escolha.fazenda_id, escolha.lote, detalhes], () => escolhendo ? escolher() : null);
      cena.mostrar(estado.painel, d.andando ? [d.contados, `de ${d.esperados}`] : null, { maximo: 240 });
      texto.hidden = trocarBrinco.hidden = !d.andando;
      ultimos.mostrar(d.ultimos || [], (p) => [p.animal_id && ["Abrir a ficha", () => pagina("ficha", { animal_id: p.animal_id })], ["Apagar esta leitura", () => pagina("apagar", { item_id: p.id }), { perigo: true }]],
        [d.pode_apagar && ["Apagar última", "volta", () => pagina("apagar")]]);
      trocar(listas, d.listas || [], () => (d.listas || []).map(([k, nome, n]) => h("button.botao", { onclick: () => pagina("ver_lista", { lista: k }) }, `${nome} ${n}`)));
      trocar(fim, [d.andando, d.pode_relatorio, !!escolha.fazenda_id], () => d.andando ? h("button.botao.forte", { onclick: finalizar }, "Finalizar")
        : d.pode_relatorio ? [h("button.botao", { onclick: () => pagina("relatorio") }, "Ver relatório"), h("button.botao.forte", { onclick: () => acao("app.abrir", { pagina: "contagem" }) }, "Nova contagem")]
          : h("button.botao.forte", { disabled: !escolha.fazenda_id, onclick: () => pagina("iniciar", { fazenda_id: escolha.fazenda_id, lote: escolha.lote, ...escolha.extras() }) }, "Começar contagem"));
    },
    foco: () => { if (!texto.hidden) texto.focus(); },
    desfazer: () => pagina("apagar"),
    menu: () => [d.andando ? ["Observações…", () => abrirLocal("Observações", (fechar) => {
      const forma = h("form", { onsubmit: (e) => { e.preventDefault(); pagina("anotar", valores(forma)); fechar(); } }, campo("Desta contagem", "observacao", d.observacao), h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Salvar")));
      return forma;
    }, "estreito")] : ["Contagens anteriores", () => pagina("anteriores")]],
  };
  return api;
};

// ======================= Trocar brinco =======================
TELAS.trocar = () => {
  const cena = palco(), pe = h("footer.pe");
  const texto = campoDigitar("Marca ou brinco", async (t) => {
    const r = (await pagina("digitar", { texto: t })).valor;
    if (r?.achados.length) escolherAnimal(r.achados, (a) => { texto.value = ""; pagina("escolher", { animal_id: a.animal_id }); });
    return r?.limpar;
  });
  const numero = campoDigitar("Sem chip? Digite o número", async (t) => (await pagina("numero_novo", { numero: t, cor })).valor);
  let cor = null, d;
  const botaoCor = botaoDeCor(".botao", (c) => { cor = c; botaoCor.mudar(cor, d.cores); });
  setasTrocamCor(numero, botaoCor);
  const motivo = trilho([], null, (m) => pagina("escolher_motivo", { motivo: m })), fim = h("div.fim", { style: "display:flex;gap:10px" });
  pe.append(texto, numero, botaoCor, motivo, fim);
  return {
    el: [cena, pe],
    atualizar(dados, estado) {
      d = dados;
      cor ??= d.cores[0];
      cena.mostrar(estado.painel, null, { maximo: 240 });
      botaoCor.mudar(cor, d.cores);
      const mudou = texto.hidden !== d.escolhido;
      texto.hidden = d.escolhido;
      for (const el of [numero, botaoCor, motivo]) el.hidden = !d.escolhido;
      motivo.mudar(d.motivos.map((m) => [m, m]), d.motivo);
      trocar(fim, [d.escolhido, d.pode_desfazer, d.voltar], () => [
        d.escolhido && h("button.botao", { onclick: () => pagina("cancelar") }, "Cancelar"),
        d.pode_desfazer && h("button.botao", { onclick: () => pagina("desfazer") }, "Desfazer"),
        d.voltar && !d.escolhido && h("button.botao.forte", { onclick: () => acao("app.abrir", { pagina: d.voltar.pagina }) }, d.voltar.texto)]);
      if (mudou) this.foco();
    },
    foco: () => (d?.escolhido ? numero : texto).focus(),
    desfazer: () => pagina("desfazer"),
  };
};

/** Formulário pequeno por cima da página: fecha se deu certo, mostra o erro se não. */
function formaLocal(titulo, montar, rotulo, enviar, ligacoes = () => [], classe, aoFechar) {
  return abrirLocal(titulo, (fechar) => {
    const erro = h("div.erro", { hidden: true, role: "alert" });
    const forma = h("form", { onsubmit: async (e) => {
      e.preventDefault();
      const r = await enviar(valores(forma), fechar);
      if (r?.erro == null) return fechar();
      erro.hidden = false;
      erro.textContent = r.erro;
    } }, montar(), erro, h("div.botoes", { style: "column-gap:22px" }, ligacoes(fechar), h("button.botao.forte.fim", { type: "submit" }, rotulo)));
    return forma;
  }, classe, aoFechar);
}

// ======================= Balança =======================
/** O peso de agora e o que falta fazer com a balança, nas páginas que pesam. É também o botão de conectar. */
function mostradorDaBalanca() {
  // Os textos mudam o tempo todo: os elementos ficam, para o clique no meio de uma mudança não se perder.
  const grande = h("b"), pequeno = h("small");
  const el = h("button.balanca", { type: "button", "aria-live": "polite", onclick: () => estado.balanca.conferir ? acao("app.conferir_balanca") : abrirBalanca(el) }, grande, pequeno);
  el.mostrar = (b) => {
    el.hidden = !b;
    if (!b) return;
    const [peso, recado] = dizerBalanca(b);
    if (grande.textContent !== peso) grande.textContent = peso;
    if (pequeno.textContent !== recado) pequeno.textContent = recado;
    grande.classList.toggle("sem", !b.kg || b.estado !== "conectado");
    el.classList.toggle("conferir", b.conferir);
    el.classList.toggle("firme", b.estado === "conectado" && b.estavel && !b.usado && !b.vazia && !b.conferir);
  };
  return el;
}
const dizerBalanca = (b) => b.estado !== "conectado" ? [b.procurando || b.estado === "procurando" ? "Procurando…" : "Balança desligada", b.estado === "erro" ? b.texto : "clique para conectar, ou digite"]
  : b.aprendendo ? ["Digite o peso", "aprendendo com o visor"] : !b.kg ? ["Balança ligada", "esperando o peso"]
    : [`${b.kg} kg`, b.vazia ? "vazia" : b.usado ? "já gravado, pode sair" : b.conferir ? "É o do visor? Clique aqui" : b.estavel ? "firme" : "balançando"];
function linhasDaBalanca() {
  const b = estado.balanca, ligada = b.estado === "conectado";
  return [["Situação", b.procurando || b.estado === "procurando" ? "Procurando…" : !ligada ? "Desligada" : b.aprendendo ? "Aprendendo: digite o peso" : !b.kg ? "Ligada, sem peso ainda" : b.vazia ? "Vazia" : b.usado ? "Peso já gravado" : b.estavel ? "Peso firme" : "Esperando firmar…"],
    ligada && b.kg && ["Peso", `${b.kg} kg`], ligada && !b.cabo && linhaDaBateria(b.bateria), ligada && (b.cabo ? ["Ligação", "Cabo USB"] : linhaDoSinal(b.sinal))];
}
function abrirBalanca(el) {
  const b = estado.balanca, parada = b.estado !== "conectado" && b.estado !== "procurando" && !b.procurando;
  abrirMenu(el, [fichaDoAparelho("Balança", linhasDaBalanca), "-", parada && ["Conectar", () => acao(b.bluetooth ? "app.ligar_balanca" : "app.procurar_balanca"), { forte: true }],
    b.bluetooth && ["Escolher outra balança", () => acao("app.procurar_balanca")], !b.bluetooth && !parada && ["Conectar por Bluetooth", () => acao("app.procurar_balanca")],
    b.aprendida && ["Voltar a digitar o peso", () => acao("app.voltar_a_digitar_o_peso")], b.registro && ["Registro da balança", () => acao("app.ver_registro_da_balanca")],
    b.bluetooth && parada && ["Esquecer esta balança", () => acao("app.esquecer_balanca")], !parada && [b.estado === "conectado" ? "Desconectar" : "Parar de procurar", () => acao("app.desligar_balanca")]]);
}

// ======================= Manejo =======================
TELAS.manejo = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const texto = campoDigitar("Brinco, chip ou marca", digitou), fim = h("div.fim", { style: "display:flex;gap:10px" });
  // o que falta responder do animal: um campo para cada parte. Na prenhez são botões, e os dias não são obrigatórios
  const respostas = h("div", { style: "display:flex;gap:10px;flex:1;min-width:0" });
  function perguntar(p) {
    if (p.tipo === "diagnostico") {
      const dias = h("input.campo", { placeholder: "Dias de prenhez (opcional)", "aria-label": "Dias de prenhez", autocomplete: "off" });
      const responder = (v) => pagina("responder", { valor: v === "Prenha" && dias.value.trim() ? `Prenha ${dias.value.trim()}` : v });
      return [["Prenha", "Vazia"].map((v) => h("button.botao.forte", { style: "flex:1", onclick: () => responder(v) }, v)), dias];
    }
    const campos = p.partes.map(([rotulo]) => h("input.campo", { placeholder: rotulo, "aria-label": rotulo, autocomplete: "off", spellcheck: "false", onkeydown: (e) => {
      if (e.key !== "Enter") return;
      const proximo = campos[campos.indexOf(e.target) + 1];
      proximo && e.target.value.trim() ? proximo.focus() : enviar();
    } }));
    const enviar = () => pagina("responder", { valor: campos.map((c) => c.value) });
    return [campos, h("button.botao.forte", { onclick: enviar }, "Gravar")];
  }
  const trocar_ = h("button.botao", { onclick: () => trocarBrinco() }, "Trocar brinco");
  const balanca = mostradorDaBalanca();
  pe.append(texto, respostas, trocar_, balanca, fim);
  const inteira = { classe: ".inteira" };
  let d;

  async function finalizar() {
    if (d.faltando && !(await confirmar(d.faltando === 1 ? "Falta 1 animal" : `Faltam ${d.faltando} animais`, "Passaram no D0 e ainda não nesta etapa. Finalizar assim mesmo? Dá para continuar depois.", "Finalizar"))) return;
    pagina("finalizar");
  }

  // ---------- os formulários ----------
  /** Um formulário numa janela: enviar(valores) devolve a resposta da ação; sem erro, ela fecha. */
  /** Quando e onde: só ao começar. */
  function quandoOnde(tipo, comData = true) {
    const fazenda = d.fazendas.some((f) => f.id === d.fazenda_id) ? d.fazenda_id : d.fazendas.length === 1 ? d.fazendas[0].id : "";
    return [comData && campo("Data", "data", d.hoje),
      campo("Categoria dos sem perfil", "categoria", tipo === "iatf" ? "Vaca" : "", { sugestoes: tipo === "iatf" ? ["Vaca", "Novilha"] : d.categorias, classe: comData ? "" : ".inteira" }),
      d.fazendas.length > 1 ? campo("Fazenda", "fazenda_id", fazenda, { ...inteira, opcoes: [...(fazenda ? [] : [["", "Escolha"]]), ...d.fazendas.map((f) => [f.id, f.nome])] })
        : h("input", { type: "hidden", name: "fazenda_id", value: String(fazenda) })];
  }
  const comFazenda = (v) => ({ ...v, fazenda_id: Number(v.fazenda_id) || null });
  const daInseminacao = () => [campo("Sêmen ou touro", "semen", "", { sugestoes: d.semens }), campo("Inseminador", "inseminador", "", { sugestoes: d.inseminadores })];
  /** O que cada manejo pede. */
  function camposDe(tipo) {
    const produto = (r) => campo(r, "produto", "", { sugestoes: d.produtos[tipo] }), dose = campo("Dose (opcional)", "dose", "", { sugestoes: d.doses });
    return {
      iatf: () => [produto("Produto (opcional)"), dose],
      remedio: () => [produto("Remédio"), dose, campo("Para quê (opcional)", "motivo", "", { ...inteira, sugestoes: d.motivos_do_remedio })],
      vacina: () => [produto("Vacina"), dose],
      cura: () => [campo("O que foi curado", "motivo", "", { sugestoes: d.motivos, dica: "umbigo, bicheira…" }), produto("Produto (opcional)")],
      monta: () => [campo("Touro", "produto", "", { ...inteira, sugestoes: d.produtos.monta })],
      genetica: () => [campo("Procedimento", "produto", "", { ...inteira, sugestoes: d.produtos.genetica })],
      lugar: () => [campo("Lote", "nome", "", { ...inteira, sugestoes: d.lotes, dica: "compra de dezembro…" })],
      outro: () => [campo("Qual manejo", "nome", "", { sugestoes: d.nomes, dica: "brinco de mosca, castração…" }), produto("Produto (opcional)")],
    }[tipo]?.() ?? [];
  }
  /** Um manejo: para começar um trabalho (para = "comecar"), para entrar no que está andando, ou para uma lista guardada
      (para = "lista"). iatf: a que está em andamento, para lançar mais uma etapa. */
  function manejo(tipo, nome, iatf, para, rotulo, enviar, pronto) {
    if (para === "comecar" && !d.fazendas.length) return novaFazenda();
    const comecando = para === "comecar", nova = tipo === "iatf" && !iatf;
    let dia = iatf?.proxima ?? 0;
    const previsao = h("p"), inseminacao = iatf ? daInseminacao() : [];
    const etapas = tipo === "iatf" && (iatf || para === "lista") && trilho([], null, (e) => { dia = e; mostrarEtapa(); });
    const dias = nova && campo("Dias das etapas", "dias", d.dias, para === "andamento" ? inteira : {});
    function mostrarEtapa() {
      const lista = iatf ? iatf.etapas.map((e) => e.dia) : [...new Set((dias.entrada.value.match(/\d+/g) || []).map(Number))].sort((a, b) => a - b);
      if (!lista.includes(dia)) dia = lista[0] ?? 0;
      etapas.mudar(lista.map((e) => [e, `D${e}`]), dia);
      if (!iatf) return;
      const e = iatf.etapas.find((x) => x.dia === dia);
      for (const c of inseminacao) c.hidden = dia !== lista.at(-1);
      previsao.textContent = e.feita ? `Feito em ${e.feita}: ${e.animais}${dia ? ` de ${e.esperados}` : ""}. O que passar agora soma.` : `Previsto para ${e.prevista}.`;
    }
    if (etapas) mostrarEtapa();
    if (para === "lista" && dias) dias.entrada.addEventListener("input", mostrarEtapa);
    // o que quase nunca se usa fica escondido até pedir
    const extras = para === "lista" ? [] : [nova && campo("Nome da IATF", "nome", "", { ...inteira, dica: `IATF ${d.hoje}` }), campo("Observação", "observacao", "", inteira)].filter(Boolean);
    const maisOpcoes = extras.length > 0 && h("button.ligacao", { type: "button", onclick: () => { for (const c of extras) c.hidden = false; maisOpcoes.remove(); extras[0].entrada.focus(); } }, extras.length > 1 ? "Nome e observação" : "Observação");
    for (const c of extras) c.hidden = true;
    const proprios = pronto ? [] : camposDe(tipo);
    const campos = [inseminacao, dias, nova && comecando && campo("Dia do D0", "data", d.hoje), proprios, comecando && quandoOnde(tipo, !nova), extras];
    const vazio = !comecando && !etapas && !proprios.length;
    const dados = (v) => ({ ...v, ...pronto, tipo, ...(iatf ? { iatf_id: iatf.id, dia } : etapas ? { dia } : {}) });
    if (vazio) return enviar(dados({}));            // a pesagem, por exemplo, não pede nada
    formaLocal(iatf ? iatf.nome : nome, () => [etapas, iatf && previsao, h("div.forma", { style: "margin-top:18px" }, campos)], rotulo, (v) => enviar(dados(v)),
      (fechar) => [maisOpcoes, comecando && iatf && h("button.ligacao", { type: "button", onclick: async () => { if (await confirmar("Encerrar esta IATF?", "Ela sai desta tela. As datas já lançadas continuam no perfil de cada animal.", "Encerrar")) { fechar(); pagina("encerrar_iatf", { iatf_id: iatf.id }); } } }, "Encerrar esta IATF")]);
  }
  /** O menu com os manejos menos usados. fazer(tipo, nome, item): item já vem pronto nos que são só um nome. */
  const outrosTipos = (fazer) => [...d.mais_tipos.map(([t, r]) => [r, () => fazer(t, r)]), "-", ...d.prontos.map((nome) => [nome, () => fazer("outro", nome, { tipo: "outro", nome })]), "-", ["Outro, com o nome que eu quiser…", () => fazer("outro", "Outro")]];
  /** Os tipos de manejo, os mais usados primeiro. */
  const todosOsTipos = (fazer) => [...d.tipos.map(([t, r]) => [r, () => fazer(t, r)]), "-", ...outrosTipos(fazer)];
  const comecar = (tipo, nome, iatf, pronto) => manejo(tipo, nome, iatf, "comecar", "Começar", (v) => pagina("iniciar", comFazenda(v), quieto), pronto);

  // ---------- as listas guardadas ----------
  /** Pede só o que muda a cada vez. andando: troca a lista do trabalho, em vez de começar outro. */
  function usarLista(c, andando) {
    if (!andando && !d.fazendas.length) return novaFazenda();
    const e = c.etapa, servem = e?.dia ? d.iatfs.filter((i) => i.etapas.some((x) => x.dia === e.dia)) : [];
    const escolheIatf = e?.dia > 0 && servem.length > 0 && !(andando && d.manejos.some((m) => m.titulo.startsWith("IATF ")));
    const enviar = (v) => pagina(andando ? "usar_conjunto" : "iniciar_conjunto", { ...(andando ? v : comFazenda(v)), chave: c.chave, ...(v.iatf_id ? { iatf_id: Number(v.iatf_id) } : {}) }, quieto);
    if (andando && !escolheIatf && !e?.ultima) return pagina("usar_conjunto", { chave: c.chave });
    const certa = servem.find((i) => i.proxima === e.dia) || servem[0];
    formaLocal(c.nome, () => [c.nome !== c.titulos.join(" + ") && h("p", c.titulos.join(" + ")), h("div.forma", { style: "margin-top:18px" },
      escolheIatf && campo("IATF", "iatf_id", certa.id, { ...inteira, opcoes: servem.map((i) => [i.id, i.nome]) }), e?.ultima && daInseminacao(), !andando && quandoOnde(e ? "iatf" : ""))],
    andando ? "Usar" : "Começar", enviar, (fechar) => andando ? [] : [h("button.ligacao", { type: "button", onclick: () => { fechar(); montarLista(c); } }, "Alterar"),
      h("button.ligacao", { type: "button", onclick: async () => { if (await confirmar("Apagar esta lista?", "Os manejos já feitos com ela continuam.", "Apagar", true)) { fechar(); pagina("apagar_conjunto", { chave: c.chave }); } } }, "Apagar")]);
  }
  /** Monta uma lista antes do trabalho. c: a que está sendo alterada. */
  function montarLista(c) {
    let itens = c ? c.itens.map((i, n) => [i, c.titulos[n]]) : [];
    const nome = campo("Nome da lista", "nome", c && c.nome !== c.titulos.join(" + ") ? c.nome : "", { dica: "compra de gado" }), linhas = h("div");
    const desenhar = () => linhas.replaceChildren(...itens.map((i) => h("div.opcao", i[1], h("button.ligacao", { type: "button", style: "margin-left:auto", onclick: () => { itens = itens.filter((x) => x !== i); desenhar(); } }, "Tirar"))));
    const mais = h("button.botao", { type: "button", style: "margin-top:14px", onclick: () => abrirMenu(mais, todosOsTipos((t, r, pronto) => manejo(t, r, null, "lista", "Pôr na lista", async (v) => {
      const titulo = await pagina("conferir_item", { item: v }, quieto);
      if (titulo.erro === null) { itens.push([v, titulo.valor]); desenhar(); }
      return titulo;
    }, pronto))) }, "Acrescentar manejo");
    desenhar();
    formaLocal(c ? "Alterar lista" : "Nova lista", () => [nome, linhas, mais], "Guardar", async (v, fechar) => {
      const r = await pagina("guardar_conjunto", { itens: itens.map((i) => i[0]), nome: v.nome, ...(c ? { no_lugar_de: c.chave } : {}) }, quieto);
      if (r.erro === null) { fechar(); if (!d.andando) usarLista(d.conjuntos.find((x) => x.chave === r.valor)); }
      return r;
    });
  }

  // ---------- no meio do trabalho ----------
  /** O que os próximos recebem ou, com animal_id, o que um animal só recebeu. */
  function mudar(animal_id) {
    const animal = () => [d.atual, ...d.ultimos].find((a) => a?.animal_id === animal_id);
    const so = animal_id != null && { animal_id };
    abrirLocal(so ? `Só o ${animal().prefixo} ${animal().numero}`.replace(/\s+/g, " ") : "Próximos animais", (fechar) => {
      const chaves = h("div");
      const desenhar = () => {
        const lista = so ? animal()?.manejos : d.manejos;
        if (!lista || so && d.pede) return fechar();         // saiu do trabalho, ou a tela está perguntando algo
        chaves.replaceChildren(...lista.map((m) => chave(m.titulo, so ? m.feito : m.ligado, async () => {
          await (so ? pagina("mudar_animal", { ...so, manejo_id: m.id, feito: !m.feito }) : pagina("ligar", { manejo_id: m.id, ligado: !m.ligado }));
          desenhar();
        })));
      };
      desenhar();
      const por = (tipo, nome, iatf, pronto) => manejo(tipo, nome, iatf, "andamento", "Acrescentar", async (v) => { const r = await pagina("acrescentar", { ...v, ...so }, quieto); desenhar(); return r; }, pronto);
      const temIatf = d.manejos.some((m) => m.titulo.startsWith("IATF "));
      const mais = h("button.botao", { onclick: () => abrirMenu(mais, [...(temIatf ? [] : d.iatfs.map((i) => [`${i.nome}: D${i.proxima}`, () => por("iatf", "IATF", i)])),
        ...d.tipos.filter(([t]) => t !== "iatf" || !temIatf).map(([t, r]) => [t === "iatf" ? "IATF nova" : r, () => por(t, r)]), "-", ...outrosTipos((t, r, pronto) => por(t, r, null, pronto))]) }, "Acrescentar");
      const guardadas = h("button.botao", { onclick: () => abrirMenu(guardadas, d.conjuntos.map((c) => [c.nome, () => { fechar(); usarLista(c, true); }])) }, "Listas");
      return [h("p", so ? "Muda o que ficou gravado neste animal. Os próximos continuam com a lista." : "Vale para quem passar daqui em diante. Quem já passou não muda."), chaves,
        h("div.botoes", mais, !so && d.conjuntos.length > 0 && guardadas, h("button.botao.forte.fim", { onclick: fechar }, "Pronto"))];
    }, "estreito");
  }
  async function digitou(t) {
    const r = (await pagina("digitar", { texto: t })).valor;
    if (!r) return false;
    if (r.achados.length) escolherAnimal(r.achados, (a) => { texto.value = ""; pagina("escolher", { animal_id: a.animal_id }); });
    if (r.criar && !d.trocando) criar(t);
    return r.limpar;
  }
  /** Campos do brinco sem chip: a cor e o número. */
  const corDoBrinco = () => campo("Cor", "cor", d.cores[0], { opcoes: d.cores.map((c) => [c, c]) });
  function criar(numero) {
    let marca = true;
    const cor = corDoBrinco(), qual = trilho([], null, (v) => { marca = v; arrumar(); });
    const arrumar = () => { qual.mudar([[true, "Marca de fogo"], [false, "Brinco numérico"]], marca); cor.hidden = marca; };
    arrumar();
    formaLocal(`Nenhum animal com ${numero}`, () => [h("p", "Criar o perfil com este número e gravar o manejo?"), h("div", { style: "margin:16px 0" }, qual), cor], "Criar e gravar", async (v) => {
      const r = await pagina("criar", { numero, cor: marca ? "" : v.cor }, quieto);
      if (r.erro === null) texto.value = "";
      return r;
    }, undefined, "estreito");
  }
  /** A troca com chip fica à espera do bastão desde que a janela abre: quem lê o brinco novo sem clicar em nada troca certo. */
  let troca = null;
  function trocarBrinco() {
    const seguir = (a) => {
      let motivo = d.motivos_da_troca[0], chip = true, pronto = false;
      const cor = corDoBrinco(), numero = campo("Número do brinco novo", "numero", ""), botao = () => forma.closest(".cartao").querySelector(".botao.forte");
      const esperar = () => pagina("trocar_brinco", { animal_id: a.animal_id, motivo }, quieto);
      const porque = trilho([], null, (v) => { motivo = v; arrumar(); if (chip) esperar(); }), qual = trilho([], null, (v) => { chip = v; arrumar(); chip ? esperar() : pagina("pular"); });
      const leia = h("p", { style: "font-size:18.5px;margin:14px 0 0" }, "Passe o bastão no brinco novo."), forma = h("div.forma", { style: "margin-top:14px" }, cor, numero);
      const arrumar = () => { porque.mudar(d.motivos_da_troca.map((m) => [m, m]), motivo); qual.mudar([[true, "Com chip"], [false, "Só número"]], chip); forma.hidden = chip; leia.hidden = !chip; if (forma.isConnected) botao().textContent = chip ? "Pronto" : "Trocar"; };
      arrumar();
      const janela = formaLocal("Trocar brinco", () => [h("p", { style: "font-size:18.5px;margin:0" }, h("b", a.texto)), h("h3", "O antigo"), porque, h("h3", "O novo"), qual, leia, forma], "Pronto",
        async (v) => { const r = chip ? { erro: null } : await pagina("trocar_brinco", { animal_id: a.animal_id, motivo, numero: v.numero || "?", cor: v.cor }, quieto); pronto = r.erro == null; return r; },
        undefined, "estreito", () => { const lida = troca?.lida; troca = null; if (!pronto && !lida && chip) pagina("pular"); });      // fechou no X: a troca não fica armada
      troca = { janela, armada: false, lida: false };
      esperar();
    };
    const numero = campo("Marca de fogo, brinco ou chip antigo", "texto", ""), atual = d.atual;
    formaLocal("Trocar brinco de qual animal?", () => [numero, atual && h("button.opcao", { type: "button", onclick: (e) => { e.target.closest(".cartao").querySelector(".x").click(); seguir({ animal_id: atual.animal_id, texto: `${atual.prefixo} ${atual.numero}` }); } }, `${atual.prefixo} ${atual.numero}`, h("small", "o da tela"))], "Continuar", async (v, fechar) => {
      const achados = (await pagina("achar", { texto: v.texto }, quieto)).valor || [];
      if (!achados.length) return { erro: "Nenhum animal com esse número." };
      fechar();
      achados.length === 1 ? seguir(achados[0]) : escolherAnimal(achados, seguir);
      return { erro: null };
    }, undefined, "estreito");
  }

  return {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      if (troca && d.trocando) troca.armada = true;
      else if (troca?.armada) { troca.lida = true; troca.janela.fechar(); }      // o brinco novo foi lido com a janela aberta
      const escolhendo = !d.andando && !d.finalizado, ocupado = !!d.pede || d.trocando;
      trocar(cena.extra, escolhendo ? ["escolha", d.tipos, d.iatfs, d.fazendas, d.conjuntos] : ["lista", d.telas, ocupado], () => escolhendo ? [
        (d.conjuntos.length > 0 || d.iatfs.length > 0) && h("div.escolhas.listas", d.iatfs.map((i) => h("button" + (i.atrasada ? ".atrasada" : ""), { onclick: () => comecar("iatf", "IATF", i) }, `${i.nome}  ·  D${i.proxima} ${i.quando}`)),
          d.conjuntos.map((c) => h("button", { onclick: () => usarLista(c) }, c.nome))),
        h("div.escolhas" + (d.conjuntos.length || d.iatfs.length ? ".menor" : ""), d.tipos.map(([t, nome]) => h("button", { onclick: () => comecar(t, nome) }, nome)),
          h("button", { onclick: (e) => abrirMenu(e.currentTarget, outrosTipos((t, nome, pronto) => comecar(t, nome, null, pronto))) }, "Mais manejos…"), h("button.nova", { onclick: () => montarLista() }, "Nova lista…"), h("button.nova", { onclick: () => pagina("anteriores") }, "Histórico"))]
        : d.andando && !ocupado && h("div.escolhas.menor.telas", d.telas.map((t) => h("button" + (t.atual ? ".on" : ""), { "aria-pressed": String(t.atual), onclick: () => pagina("usar_tela", { ids: t.ids }) }, t.titulo)),
          h("button.nova", { onclick: () => mudar() }, "Mudar…")));
      cena.extra.querySelector(".telas .on")?.scrollIntoView({ block: "nearest", inline: "nearest" });
      cena.mostrar(estado.painel, d.andando ? [d.na_etapa ?? d.animais, d.na_etapa != null ? `de ${d.na_etapa + d.faltando}` : d.animais === 1 ? "animal" : "animais"] : null, { maximo: 240 });
      pe.hidden = escolhendo;
      texto.hidden = !d.andando || !!d.pede;
      trocar_.hidden = !d.andando || ocupado;
      respostas.hidden = !d.pede;
      balanca.mostrar(d.andando && d.pesa && estado.balanca);
      trocar(respostas, d.pede, () => d.pede ? perguntar(d.pede) : []);       // outro animal, campos vazios; o mesmo, relido, fica com o que foi digitado
      if (d.pede && !janelaAberta() && !respostas.contains(document.activeElement)) respostas.querySelector("input")?.focus();
      ultimos.hidden = !d.andando;
      ultimos.mostrar(d.ultimos || [], (p) => [["Mudar só este…", () => mudar(p.animal_id)], ["Abrir o perfil", () => pagina("ficha", { animal_id: p.animal_id })], ["Tirar deste trabalho", () => pagina("apagar", { animal_id: p.animal_id }), { perigo: true }]],
        [d.atual && ["Mudar só este", "lapis", () => mudar(d.atual.animal_id)], d.pode_apagar && ["Apagar último", "volta", () => pagina("apagar")], d.animais > (d.ultimos || []).length && [`Ver todos (${d.animais})`, "lista", () => pagina("ver_animais")]]);
      trocar(fim, [d.andando, d.finalizado, d.faltando, d.faltaram, ocupado], () => ocupado ? h("button.botao", { onclick: () => pagina("pular") }, d.trocando ? "Cancelar" : "Pular") : d.andando ? [
        d.faltando > 0 && h("button.botao", { onclick: () => pagina("ver_animais", { lista: "faltando" }) }, `Faltando ${d.faltando}`), h("button.botao.forte", { onclick: finalizar }, "Finalizar")]
        : d.finalizado ? [d.faltaram > 0 && h("button.botao", { onclick: () => pagina("ver_feito", { faltaram: true }) }, `Faltaram ${d.faltaram}`),
          h("button.botao", { onclick: () => pagina("ver_feito") }, "Ver o dia"), h("button.botao.forte", { onclick: () => pagina("outro") }, "Outro manejo")] : null);
    },
    foco: () => (d?.pede ? respostas.querySelector("input") : texto)?.focus(),
    desfazer: () => pagina("apagar"),
    menu: () => [["Nova lista…", () => montarLista()], ["Histórico de manejos", () => pagina("anteriores")], ["Lançar no Fertili…", () => pagina("lancar_no_fertili")]],
  };
};

// ======================= Animais =======================
TELAS.animais = () => {
  let d;
  const busca = caixaDeBusca((texto) => pagina("buscar", { texto, fazenda_id: d.fazenda_id }));
  const fazenda = h("select", { "aria-label": "Fazenda", onchange: () => pagina("buscar", { texto: busca.entrada.value, fazenda_id: Number(fazenda.value) || null }) });
  const tabela = criarTabela({ aoAbrir: (id) => pagina("ficha", { animal_id: id }), acoes: (ids) => [["Dar baixa…", () => pagina("dar_baixa", { ids })], ["Completar perfil…", () => pagina("completar", { ids })], ["Transferir…", () => pagina("transferir", { ids }), ".forte"]],
    vazio: () => d.busca || d.fazenda_id ? "Nenhum animal com essa busca." : [h("b", "Nenhum animal ainda"), "Comece por Identificar."] });
  const el = lista(tabela, [busca, fazenda]);
  return {
    el, tabela, foco: () => busca.entrada.focus(),
    atualizar(dados) {
      d = dados;
      el.titulo(milhar(d.total), d.total === 1 ? "animal" : "animais");
      busca.mudar(d.busca);
      fazenda.hidden = d.fazendas.length < 2;
      trocar(fazenda, d.fazendas, () => [h("option", { value: "" }, "Todas as fazendas"), d.fazendas.map((f) => h("option", { value: String(f.id) }, f.nome))]);
      fazenda.value = String(d.fazenda_id ?? "");
      tabela.atualizar(d.tabela);
    },
    menu: () => [["Fazendas", () => acao("app.abrir", { pagina: "fazendas" })], ["Exportar para planilha…", () => comArquivo("salvar_csv", "Rebanho", "", (caminho) => pagina("exportar", { caminho }))],
      ["Comparar com o Fertili…", () => comArquivo("abrir_csv", "", "", (caminho) => pagina("comparar_com_fertili", { caminho }))],
      ["Exportar perfis e manejos…", () => comArquivo("salvar_zip", "Rebanho e manejos", "", (caminho) => pagina("exportar_pacote", { caminho }))]],
  };
};

// ======================= Vender =======================
/** Preço por arroba, kg ou cabeça; o rendimento só aparece na arroba. */
function camposDoPreco(d) {
  let tipo = d.tipo;
  const preco = campo("Preço (R$)", "preco", d.preco || "", { dica: "combinar depois" }), rendimento = campo("Rendimento (%)", "rendimento", d.rendimento);
  const qual = trilho(d.tipos, tipo, (t) => { tipo = t; arrumar(); });
  const arrumar = () => { qual.mudar(d.tipos, tipo); rendimento.hidden = tipo !== "arroba"; preco.classList.toggle("inteira", tipo !== "arroba"); };
  arrumar();
  return { el: [h("div.inteira", qual), preco, rendimento], tipo: () => tipo };
}
TELAS.venda = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe"), balanca = mostradorDaBalanca();
  const texto = campoDigitar("Digitar brinco", async (t) => { const r = (await pagina("digitar", { texto: t })).valor; if (!r?.achados) return r; escolherAnimal(r.achados, (a) => { texto.value = ""; pagina("escolher_animal", { animal_id: a.animal_id }); }); return false; });
  const peso = campoDigitar("Digitar o peso (kg)", async (t) => { const r = await pagina("digitar_peso", { texto: t }); return !r.erro && r.valor; });
  const fim = h("div.fim", { style: "display:flex;gap:10px" });
  pe.append(texto, peso, balanca, fim);
  let d, esperava = null;
  async function finalizar() {
    const falta = [d.sem_peso && (d.sem_peso === 1 ? "1 animal está sem peso" : `${d.sem_peso} animais estão sem peso`), !d.preco && "a venda está sem preço", !d.comprador && "falta o comprador"].filter(Boolean);
    const total = [`${d.animais} ${d.animais === 1 ? "animal" : "animais"}`, `${d.kg} kg`, d.valor].filter(Boolean).join(", ");
    if (await confirmar("Finalizar a venda?", `${total}. ${d.animais === 1 ? "Ele sai" : "Eles saem"} do rebanho como vendido${d.animais === 1 ? "" : "s"}.${falta.length ? ` Atenção: ${falta.join(", ")}.` : ""}`, "Finalizar")) pagina("finalizar");
  }
  function nova() {
    abrirLocal("Nova venda", (fechar) => {
      const preco = camposDoPreco(d), fazendas = d.fazendas.map((f) => [String(f.id), f.nome]);
      const atual = d.fazendas.some((f) => f.id === d.fazenda_id) ? d.fazenda_id : d.fazendas[0]?.id;
      return formulario([h("div.forma", campo("Comprador", "comprador", "", { sugestoes: d.compradores }), campo("Fazenda de onde sai", "fazenda_id", String(atual ?? ""), { opcoes: fazendas }), preco.el,
        campo("Data", "data", d.hoje), campo("GTA ou nota (opcional)", "documento", ""), campo("Observação (opcional)", "observacao", "", { classe: ".inteira" }))], "Começar", async (v) => {
        const r = await pagina("iniciar", { ...v, tipo: preco.tipo(), fazenda_id: Number(v.fazenda_id) || null }, quieto);
        if (!r.erro) fechar();
        return r;
      });
    });
  }
  return {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      const escolhendo = !d.andando && !d.pode_relatorio;
      trocar(cena.extra, [escolhendo, d.fazendas, d.valor, d.kg, d.media, d.arrobas, d.preco, d.comprador], () => escolhendo
        ? (d.fazendas.length ? null : h("p", "Cadastre a fazenda primeiro.", " ", h("button.botao", { onclick: novaFazenda }, "Nova fazenda")))
        : d.andando ? h("button.combinado", { title: "Mudar comprador, preço e documento", onclick: () => pagina("ver_combinado") },
          [["Comprador", d.comprador || "sem comprador"], ["Peso total", `${d.kg} kg`], d.media && ["Média", `${d.media} kg`], d.arrobas && ["Arrobas", d.arrobas], ["Preço", d.preco || "a combinar"], d.valor && ["Total", d.valor]].filter(Boolean).map(([r, v]) => h("span", h("small", r), v))) : null);
      cena.mostrar(estado.painel, d.andando ? [d.animais, d.animais === 1 ? "animal" : "animais"] : null, { maximo: 220 });
      texto.hidden = !d.andando;
      peso.hidden = !d.andando || !d.esperando;
      balanca.mostrar(d.andando && estado.balanca);
      ultimos.mostrar(d.ultimos || [], (p) => [["Pesar de novo", () => pagina("pesar_de_novo", { item_id: p.id })], ["Abrir a ficha", () => pagina("ficha", { animal_id: p.animal_id })], ["Tirar da venda", () => pagina("apagar", { item_id: p.id }), { perigo: true }]],
        [d.andando && ["Ver todos", "lista", () => pagina("ver_animais")], d.pode_apagar && ["Apagar última", "volta", () => pagina("apagar")]]);
      trocar(fim, [d.andando, d.pode_relatorio, d.andando && !d.animais, d.fazendas?.length], () => d.andando ? h("button.botao.forte", { disabled: !d.animais, onclick: finalizar }, "Finalizar")
        : d.pode_relatorio ? [h("button.botao", { onclick: () => pagina("relatorio") }, "Ver romaneio"), h("button.botao.forte", { onclick: () => acao("app.abrir", { pagina: "venda" }) }, "Nova venda")]
          : [h("button.botao", { onclick: () => pagina("anteriores") }, "Vendas feitas"), h("button.botao.forte", { disabled: !d.fazendas.length, onclick: nova }, "Começar venda")]);
      if (d.esperando !== esperava) { esperava = d.esperando; if (!janelaAberta()) this.foco(); }
    },
    // sem balança, quem lê o brinco já digita o peso; com ela, o campo do peso só recebe o foco com um clique
    foco: () => { if (!peso.hidden && !estado?.balanca?.kg) peso.focus(); else if (!texto.hidden) texto.focus(); },
    desfazer: () => pagina("apagar"),
    menu: () => [d.andando && ["Comprador e preço…", () => pagina("ver_combinado")], d.andando && ["Ver romaneio até agora", () => pagina("relatorio")], ["Vendas feitas", () => pagina("anteriores")],
      d.andando && ["Cancelar esta venda…", async () => { if (await confirmar("Cancelar esta venda?", "Os pesos dela são apagados. Os animais continuam no rebanho.", "Cancelar a venda", true)) pagina("cancelar"); }, { perigo: true }]],
  };
};

// ======================= Só pesar =======================
TELAS.pesar = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe"), balanca = mostradorDaBalanca(), fim = h("div.fim", { style: "display:flex;gap:10px" });
  const peso = campoDigitar("Digitar o peso (kg)", async (t) => { const r = await pagina("digitar", { texto: t }); return !r.erro && r.valor; });
  pe.append(peso, balanca, fim);
  let d;
  const nome = (titulo, valor, rotulo, nomeDaAcao) => formaLocal(titulo, () => [campo("Nome da pesagem (opcional)", "nome", valor)], rotulo, (v) => pagina(nomeDaAcao, v, quieto), undefined, "estreito");
  const corrigir = (p) => formaLocal(p.texto, () => [campo("Peso (kg)", "texto", p.kg)], "Guardar", (v) => pagina("corrigir", { item_id: p.id, texto: v.texto }, quieto), undefined, "estreito");
  async function finalizar() {
    if (await confirmar("Finalizar a pesagem?", `${d.animais} ${d.animais === 1 ? "animal" : "animais"}, ${d.kg} kg, média de ${d.media} kg.`, "Finalizar")) pagina("finalizar");
  }
  return {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      trocar(cena.extra, [d.kg, d.media, d.leve, d.pesado], () => d.andando && d.animais ? h("div.combinado", [["Média", d.media], ["Total", d.kg], ["Mais leve", d.leve], ["Mais pesado", d.pesado]].map(([r, v]) => h("span", h("small", r), `${v} kg`))) : null);
      cena.mostrar(estado.painel, d.andando ? [d.animais, d.animais === 1 ? "animal" : "animais"] : null, { maximo: 220 });
      peso.hidden = !d.andando;
      balanca.mostrar(d.andando && estado.balanca);
      ultimos.mostrar(d.ultimos || [], (p) => [["Corrigir o peso…", () => corrigir(p)], ["Apagar", () => pagina("apagar", { item_id: p.id }), { perigo: true }]],
        [d.animais > (d.ultimos || []).length && [`Ver todos (${d.animais})`, "lista", () => pagina("ver_todos")], d.animais > 0 && ["Apagar último", "volta", () => pagina("apagar")]]);
      trocar(fim, [d.andando, !d.animais, d.feitas], () => d.andando ? h("button.botao.forte", { disabled: !d.animais, onclick: finalizar }, "Finalizar")
        : [d.feitas > 0 && h("button.botao", { onclick: () => pagina("anteriores") }, "Pesagens feitas"), h("button.botao.forte", { onclick: () => nome("Nova pesagem", "", "Começar", "iniciar") }, "Começar pesagem")]);
    },
    foco: () => { if (!peso.hidden) peso.focus(); },
    desfazer: () => pagina("apagar"),
    menu: () => [d.andando && ["Nome da pesagem…", () => nome("Nome da pesagem", d.nome, "Guardar", "renomear")], ["Pesagens feitas", () => pagina("anteriores")],
      d.andando && ["Cancelar esta pesagem…", async () => { if (await confirmar("Cancelar esta pesagem?", "Os pesos dela são apagados.", "Cancelar a pesagem", true)) pagina("cancelar"); }, { perigo: true }]],
  };
};

// ======================= Fazendas =======================
TELAS.fazendas = () => {
  const tabela = criarTabela({ aoAbrir: (id) => pagina("editar", { fazenda_id: id }), vazio: () => [h("b", "Nenhuma fazenda ainda"), "Cadastre a primeira para começar o rebanho."] });
  const el = lista(tabela);
  return { el, tabela, atualizar(d) {
    el.titulo(d.total, d.total === 1 ? "fazenda" : "fazendas", "", [["Voltar", () => acao("app.abrir", { pagina: "animais" })], ["Nova fazenda", () => pagina("nova"), ".forte"]]);
    tabela.atualizar(d.tabela);
  } };
};

// ======================= Pontos da fazenda =======================
TELAS.pontos = () => {
  let d;
  const filtrar = (mudanca) => pagina("filtrar", { tipo: d.tipo, fazenda_id: d.fazenda_id, ...mudanca });
  const legenda = h("div.legenda"), fazenda = h("select", { "aria-label": "Fazenda", onchange: () => filtrar({ fazenda_id: Number(fazenda.value) || null }) });
  const vista = trilho([], null, (v) => pagina("ver", { vista: v }));
  const tabela = criarTabela({ aoAbrir: (id) => pagina("abrir", { ponto_id: id }), acoes: (ids) => [["Apagar…", () => apagar(ids), ".forte"]] });
  const mapa = criarMapa((id) => pagina("abrir", { ponto_id: id }));
  const nada = h("div.vazio");
  async function apagar(ids) {
    const n = ids.length;
    if (await confirmar(n === 1 ? "Apagar este ponto?" : `Apagar ${n} pontos?`, SEM_VOLTA, n === 1 ? "Apagar" : `Apagar ${n}`, true)) pagina("apagar", { ids });
  }
  const el = lista(tabela, [legenda]), folha = el.at(-1);
  el[0].append(h("div.fim.filtros", fazenda, vista));
  folha.append(mapa, nada);
  return {
    el,
    get tabela() { return d?.vista === "lista" ? tabela : null; },
    atualizar(dados) {
      d = dados;
      el.titulo(milhar(d.total), d.total === 1 ? "ponto" : "pontos");
      const total = d.tipos.reduce((n, t) => n + t.total, 0);
      trocar(legenda, [d.tipos, d.tipo], () => d.tipos.length > 1 && [["", "Todos", null, total], ...d.tipos.map((t) => [t.tipo, t.tipo, t.cor, t.total])].map(([tipo, nome, cor, n]) =>
        h("button" + (tipo === d.tipo ? ".on" : ""), { "aria-pressed": String(tipo === d.tipo), onclick: () => filtrar({ tipo }) }, cor && h("i.bolinha", { style: `background:${cor}` }), nome, h("small", n))));
      fazenda.hidden = d.fazendas.length < 2 || !total;
      trocar(fazenda, d.fazendas, () => [h("option", { value: "" }, "Todas as fazendas"), d.fazendas.map((f) => h("option", { value: String(f.id) }, f.nome))]);
      fazenda.value = String(d.fazenda_id ?? "");
      vista.hidden = !total;
      vista.mudar([["mapa", "Mapa"], ["lista", "Lista"]], d.vista);
      folha.classList.toggle("escura", d.vista === "mapa" || !d.total);
      nada.hidden = d.total > 0;
      trocar(nada, [total > 0], () => total ? "Nenhum ponto nesta fazenda." : [h("b", "Nenhum ponto ainda"), "Marque no celular, em Pontos da fazenda, e depois sincronize."]);
      tabela.hidden = !d.total || d.vista !== "lista";
      mapa.hidden = !d.total || d.vista !== "mapa";
      tabela.atualizar(d.tabela);
      mapa.atualizar(d.pontos);
    },
    menu: () => d.total > 0 && [["Exportar para o Google Earth…", () => comArquivo("salvar_kml", "pontos da fazenda", "", (caminho) => pagina("exportar_kml", { caminho }))],
      ["Exportar para planilha…", () => comArquivo("salvar_csv", "pontos da fazenda", "", (caminho) => pagina("exportar", { caminho }))]],
  };
};
const SEM_VOLTA = "Sai do mapa daqui e, na próxima sincronização, também do celular.";

// ======================= Histórico de manejos =======================
// Os dias de curral à esquerda; à direita, o dia escolhido ou a ficha de um animal. O bastão lido aqui abre a ficha.
TELAS.historico = () => {
  let d;
  const filtros = trilho([], null, (tipo) => pagina("filtrar", { tipo }));
  const dias = h("div.hist-dias"), lado = h("div.hist-lado"), pe = h("div.pe");
  const cartaoDoAnimal = (a) => h("button.hist-animal", { onclick: () => pagina("ver_animal", { animal_id: a.id }) },
    h("span", brinco(a.partes), a.quem && h("small", a.quem)), a.detalhe && h("b", a.detalhe));
  const el = [h("div.hist", h("div.hist-lista", h("div.hist-topo", h("h1", "Histórico"), filtros), dias), lado), pe];
  return {
    el,
    atualizar(dados) {
      d = dados;
      filtros.hidden = d.tipos.length < 3;
      filtros.mudar(d.tipos, d.tipo);
      const escolhido = d.animal ? null : d.escolhido;
      trocar(dias, [d.dias, escolhido, d.varias_fazendas], () => d.dias.length ? d.dias.map((c) =>
        h("button.hist-dia" + (c.id === escolhido ? ".on" : ""), { onclick: () => pagina("ver", { manejo_id: c.id }) },
          h("span", h("b", c.dia), h("small", c.partes), c.aberto && h("i.selo", "Em andamento")),
          d.varias_fazendas && h("small.onde", c.fazenda), h("strong", milhar(c.animais))))
        : h("div.vazio", h("b", "Nenhum manejo ainda")));
      const a = d.animal, dia = d.dia;
      trocar(lado, [a, dia], () => a ? [
        h("div.hist-cabeca", h("div.hist-numero", a.partes.cor_brinco && bolinha(a.partes.cor_brinco), a.partes.prefixo && h("small", a.partes.prefixo), a.partes.numero),
          h("div.hist-resumo", [a.quem, a.situacao].filter(Boolean).join(" · ")),
          a.peso && h("div.hist-peso", h("b", a.peso), a.ganho && h("span", a.ganho))),
        h("div.hist-rol", a.dias.length ? a.dias.map((x) => h("div.hist-animal.parado", h("span", h("b.oque", x.texto)), h("small", x.dia)))
          : h("div.vazio", "Nenhum manejo neste animal.")),
      ] : dia ? [
        h("div.hist-cabeca", h("div.hist-resumo.cima", [dia.dia, dia.fazenda].filter(Boolean).join(" · ")),
          dia.so_faltaram ? h("div.hist-titulo", dia.faltaram) : [h("div.hist-numero", milhar(dia.total), h("small.un", dia.total === 1 ? "animal" : "animais")),
            h("div.hist-resumo", [dia.resumo, dia.partes].filter(Boolean).join(" · ")),
            dia.faltaram && h("div.hist-peso", h("b", dia.faltaram))]),
        h("div.hist-rol", dia.animais.map(cartaoDoAnimal)),
      ] : h("div.vazio", ""));
      trocar(pe, [!!a, dia?.id, dia?.so_faltaram, dia?.faltam, dia?.continua], () => a
        ? [h("button.botao", { onclick: () => pagina("voltar") }, "Voltar"), h("button.botao", { onclick: () => pagina("editar") }, "Editar")]
        : [h("button.botao", { onclick: () => dia?.so_faltaram ? pagina("voltar") : acao("app.abrir", { pagina: "manejo" }) }, "Voltar"),
          dia && !dia.so_faltaram && dia.faltam > 0 && h("button.botao", { onclick: () => pagina("ver", { manejo_id: dia.id, faltaram: true }) }, `Faltaram ${dia.faltam}`),
          dia && dia.continua && h("button.botao", { onclick: () => pagina("continuar") }, "Continuar"),
          h("span.fim"), h("button.botao", { onclick: () => pagina("lancar_no_fertili") }, "Lançar no Fertili")]);
    },
  };
};
