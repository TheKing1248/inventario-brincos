// As páginas. Cada uma devolve {el, atualizar(dados, estado), foco(), menu(dados), desfazer(), f4()}.
"use strict";

const pagina = (nome, dados, opcoes) => acao("pagina." + nome, dados, opcoes);

// ---------- o palco: frase, número gigante e placar ----------
function palco() {
  const frase = h("div.frase"), prefixo = h("div.prefixo"), gigante = h("div.gigante"), detalhe = h("div.detalhe"), placar = h("div.placar"), extra = h("div");
  const el = h("section.palco", { "aria-live": "polite" }, frase, prefixo, gigante, detalhe, extra, placar);
  let ultimo = null, maximo = 256;
  /** O maior tamanho que cabe na largura e na altura da janela. */
  function ajustar() {
    const estilo = getComputedStyle(el), largura = el.clientWidth - parseFloat(estilo.paddingLeft) - parseFloat(estilo.paddingRight);
    const sobra = el.clientHeight - (gigante.offsetTop) - (detalhe.textContent ? detalhe.offsetHeight + 6 : 6) - extra.offsetHeight;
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
    maximo = p.titulo ? 150 : opcoes.maximo || 256;
    if (ultimo !== p.n) {
      const chegou = ultimo !== null;
      ultimo = p.n;
      frase.replaceChildren(...[p.cor === "ok" || p.cor === "saida" ? icone("certo", 36, 3.2) : p.cor === "erro" || p.cor === "repetido" || p.cor === "novo" ? icone("atencao", 34, 2.6) : null, p.frase].filter(Boolean));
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
    itens.length > 0 && h("div.lado", (lado || []).filter(Boolean).map(([texto, desenho, f]) => h("button", { onclick: f }, icone(desenho, 17, 2.4), texto)))]);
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

const TELAS = {};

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
  const el = h("label.busca", icone("busca", 20, 2.4), entrada);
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
    const texto = h("small"), el = h("button" + classe, { onclick: async () => { el.disabled = true; try { await aoClicar(); } finally { el.disabled = false; } } }, icone(desenho, 32, 2.4), h("span", h("b", titulo), texto));
    el.texto = texto;
    return el;
  };
  // a recusa toma a tela inteira, então o aviso pequeno sobra
  const sincronizar = troca("bluetooth", "Sincronizar", () => pagina("sincronizar"), ".forte");
  const trazer = troca("trazer", "Trazer arquivo", () => comArquivo("abrir_celular", "", "", (caminho) => acao("app.trazer_do_celular", { caminho }, { quieto: true })));
  const levar = troca("levar", "Levar arquivo", () => comArquivo("salvar_json", "rebanho para o celular", "", (caminho) => acao("app.levar_para_o_celular", { caminho }, { quieto: true })));
  sincronizar.texto.textContent = "por Bluetooth, sem arquivo";
  trazer.texto.textContent = "feito no campo";
  cartoes.append(sincronizar, trazer, levar);
  return {
    el: [painel, cartoes],
    atualizar(d) {
      levar.texto.textContent = d.animais ? `${milhar(d.animais)} ${d.animais === 1 ? "animal" : "animais"}` : `${milhar(d.brincos)} ${d.brincos === 1 ? "brinco" : "brincos"}`;
      cartoes.hidden = d.trocando;
      trocar(ver, [d.arquivo, d.leituras, d.contagens, d.manejos, d.trocando, d.codigos, d.diferencas], () => [
        d.diferencas > 0 && !d.trocando && h("button.on", { onclick: () => acao("app.abrir", { pagina: "diferencas" }) }, "Escolher o que manter"),
        d.codigos.map((codigo) => h("button.on", { onclick: () => pagina("escolher", { codigo }) }, d.codigos.length === 1 ? "É este" : codigo)),
        d.trocando && h("button", { onclick: () => pagina("cancelar") }, "Cancelar"),
        d.arquivo && h("button", { onclick: () => pagina("mostrar_arquivo") }, "Mostrar o arquivo"),
        d.leituras && h("button", { onclick: () => acao("app.abrir", { pagina: "sessoes" }) }, "Ver as sessões"),
        d.contagens && h("button", { onclick: () => acao("app.abrir", { pagina: "contagem" }) }, "Ver as contagens"),
        d.manejos && h("button", { onclick: async () => { await acao("app.abrir", { pagina: "manejo" }); pagina("anteriores"); } }, "Ver os manejos")]);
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
        h("span.nome", icone(l.lado, 24, 2.2), l.nome), h(l.valor.length > 40 ? "b.longo" : "b", l.valor), h("small", l.quando), h("span.manter", "Manter este"))));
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
const novaFazenda = async () => { await acao("app.abrir", { pagina: "fazendas" }); pagina("nova"); };

// ======================= Transferir =======================
TELAS.transferir = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const texto = campoDigitar("Brinco, chip ou marca", async (t) => (await pagina("digitar", { texto: t })).valor), destino = h("button.botao.forte.fim", { onclick: () => mudar() });
  pe.append(texto, destino);
  let d;
  function mudar() {
    abrirLocal("Levar para", (fechar) => {
      const forma = h("form", { onsubmit: (e) => { e.preventDefault(); const v = valores(forma); pagina("escolher", { fazenda_id: Number(v.fazenda_id), pasto: v.pasto }); fechar(); } },
        h("div.forma", campo("Fazenda", "fazenda_id", d.destino_id, { opcoes: d.fazendas.map((f) => [f.id, f.nome]), classe: ".inteira" }), campo("Pasto (opcional)", "pasto", d.pasto, { sugestoes: d.pastos, classe: ".inteira" })),
        h("div.botoes", h("button.botao.forte.fim", { type: "submit" }, "Pronto")));
      return forma;
    }, "estreito");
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
  const texto = campoDigitar("Brinco, chip ou marca", async (t) => (await pagina("digitar", { texto: t })).valor), listas = h("div", { style: "display:flex;gap:10px" }), fim = h("div.fim", { style: "display:flex;gap:10px" });
  pe.append(texto, listas, fim);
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
      texto.hidden = !d.andando;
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

// ======================= Manejo =======================
TELAS.manejo = () => {
  const cena = palco(), ultimos = fita(), pe = h("footer.pe");
  const texto = campoDigitar("Brinco, chip ou marca", async (t) => (await pagina("digitar", { texto: t })).valor), fim = h("div.fim", { style: "display:flex;gap:10px" });
  const peso = campoDigitar("Peso em kg", async (t) => (await pagina("responder", { valor: t })).valor);
  const resultado = h("div", { style: "display:flex;gap:10px;flex:1" }, ["Prenha", "Vazia"].map((v) => h("button.botao.forte", { style: "flex:1", onclick: () => pagina("responder", { valor: v }) }, v)));
  pe.append(texto, peso, resultado, fim);
  let d;
  async function finalizar() {
    if (d.faltando && !(await confirmar(d.faltando === 1 ? "Falta 1 animal" : `Faltam ${d.faltando} animais`, "Passaram no D0 e ainda não nesta etapa. Finalizar assim mesmo? Dá para continuar depois.", "Finalizar"))) return;
    pagina("finalizar");
  }
  /** O que o manejo pede. iatf: a que está em andamento, para lançar mais uma etapa. */
  function comecar(tipo, nome, iatf) {
    if (!d.fazendas.length) return novaFazenda();
    abrirLocal(iatf ? iatf.nome : nome, (fechar) => {
      let dia = iatf?.proxima;
      const erro = h("div.erro", { hidden: true, role: "alert" }), previsao = h("p");
      // a última etapa é a inseminação
      const daInseminacao = iatf ? [campo("Sêmen ou touro", "semen", "", { sugestoes: d.semens }), campo("Inseminador", "inseminador", "", { sugestoes: d.inseminadores })] : [];
      const etapas = iatf && trilho([], null, (e) => { dia = e; mostrarEtapa(); });
      function mostrarEtapa() {
        etapas.mudar(iatf.etapas.map((e) => [e.dia, `D${e.dia}`]), dia);
        const e = iatf.etapas.find((x) => x.dia === dia);
        for (const c of daInseminacao) c.hidden = dia !== iatf.etapas.at(-1).dia;
        previsao.textContent = e.feita ? `Feito em ${e.feita}: ${e.animais}${dia ? ` de ${e.esperados}` : ""}. O que passar agora soma.` : `Previsto para ${e.prevista}.`;
      }
      if (iatf) mostrarEtapa();
      const produto = (r) => campo(r, "produto", "", { sugestoes: d.produtos[tipo] }), dose = campo("Dose (opcional)", "dose", "", { sugestoes: d.doses }), inteira = { classe: ".inteira" };
      const campos = {
        iatf: () => iatf ? [daInseminacao, produto("Produto (opcional)"), dose] : [campo("Dias das etapas", "dias", d.dias), campo("Dia do D0", "data", d.hoje), produto("Produto (opcional)"), dose],
        remedio: () => [produto("Remédio"), dose, campo("Para quê (opcional)", "motivo", "", { ...inteira, sugestoes: d.motivos })],
        vacina: () => [produto("Vacina"), dose],
        cura: () => [campo("O que foi curado", "motivo", "", { sugestoes: d.motivos, dica: "umbigo, bicheira…" }), produto("Produto (opcional)")],
        pesagem: () => [],
        diagnostico: () => [],
        outro: () => [campo("Qual manejo", "nome", "", { sugestoes: d.nomes, dica: "castração, desmama…" }), produto("Produto (opcional)")],
      }[tipo]();
      // o que quase nunca se usa fica escondido até pedir
      const extras = [tipo === "iatf" && !iatf && campo("Nome da IATF", "nome", "", { ...inteira, dica: `IATF ${d.hoje}` }), campo("Observação", "observacao", "", inteira)].filter(Boolean);
      const maisOpcoes = h("button.ligacao", { type: "button", onclick: () => { for (const c of extras) c.hidden = false; maisOpcoes.remove(); extras[0].entrada.focus(); } }, extras.length > 1 ? "Nome e observação" : "Observação");
      for (const c of extras) c.hidden = true;
      const fazenda = d.fazendas.some((f) => f.id === d.fazenda_id) ? d.fazenda_id : d.fazendas.length === 1 ? d.fazendas[0].id : "";
      const forma = h("form", { onsubmit: async (e) => {
        e.preventDefault();
        const v = valores(forma), r = await pagina("iniciar", { ...v, tipo, fazenda_id: Number(v.fazenda_id) || null, ...(iatf ? { iatf_id: iatf.id, dia } : {}) }, { quieto: true });
        if (r.erro === null) return fechar();
        erro.hidden = false;
        erro.textContent = r.erro;
      } }, iatf && [etapas, previsao],
      h("div.forma", { style: "margin-top:18px" }, campos,
        (tipo !== "iatf" || iatf) && campo("Data", "data", d.hoje), campo("Categoria dos sem perfil", "categoria", tipo === "iatf" ? "Vaca" : "", { sugestoes: tipo === "iatf" ? ["Vaca", "Novilha"] : d.categorias, classe: tipo === "iatf" && !iatf ? ".inteira" : "" }),
        d.fazendas.length > 1 && campo("Fazenda", "fazenda_id", fazenda, { ...inteira, opcoes: [...(fazenda ? [] : [["", "Escolha"]]), ...d.fazendas.map((f) => [f.id, f.nome])] }),
        extras),
      d.fazendas.length === 1 && h("input", { type: "hidden", name: "fazenda_id", value: String(fazenda) }), erro,
      h("div.botoes", { style: "column-gap:22px" }, maisOpcoes, iatf && h("button.ligacao", { type: "button", onclick: async () => { if (await confirmar("Encerrar esta IATF?", "Ela sai desta tela. As datas já lançadas continuam no perfil de cada animal.", "Encerrar")) { fechar(); pagina("encerrar_iatf", { iatf_id: iatf.id }); } } }, "Encerrar esta IATF"),
        h("button.botao.forte.fim", { type: "submit" }, "Começar")));
      return forma;
    });
  }
  return {
    el: [cena, ultimos, pe],
    atualizar(dados, estado) {
      d = dados;
      const escolhendo = !d.andando && !d.finalizado;
      trocar(cena.extra, [escolhendo, d.tipos, d.iatfs, d.fazendas], () => escolhendo && [
        h("div.escolhas", d.tipos.map(([t, nome]) => h("button", { onclick: () => comecar(t, nome) }, nome))),
        d.iatfs.length > 0 && h("div.escolhas.menor", { style: "margin-top:20px" }, d.iatfs.map((i) => h("button", { onclick: () => comecar("iatf", "IATF", i) }, `${i.nome}  ·  D${i.proxima} ${i.quando === "hoje" ? "é hoje" : `em ${i.quando}`}`)))]);
      cena.mostrar(estado.painel, d.andando ? [d.animais, d.na_etapa ? `de ${d.animais + d.faltando}` : d.animais === 1 ? "animal" : "animais"] : null, { maximo: 240 });
      pe.hidden = escolhendo;
      texto.hidden = !d.andando || !!d.pede;
      peso.hidden = d.pede !== "pesagem";
      resultado.hidden = d.pede !== "diagnostico";
      if (peso.dono !== estado.painel.n) { peso.dono = estado.painel.n; peso.value = ""; }       // o que se digitou era do animal anterior
      if (!peso.hidden) peso.focus();
      ultimos.hidden = !d.andando;
      ultimos.mostrar(d.ultimos || [], (p) => [["Abrir o perfil", () => pagina("ficha", { animal_id: p.animal_id })], ["Tirar deste manejo", () => pagina("apagar", { item_id: p.id }), { perigo: true }]],
        [d.pode_apagar && ["Apagar último", "volta", () => pagina("apagar")], d.animais > (d.ultimos || []).length && [`Ver todos (${d.animais})`, "lista", () => pagina("ver_animais")]]);
      trocar(fim, [d.andando, d.finalizado, d.faltando, d.pede], () => d.pede ? h("button.botao", { onclick: () => pagina("pular") }, "Pular") : d.andando ? [
        d.faltando > 0 && h("button.botao", { onclick: () => pagina("ver_animais", { lista: "faltando" }) }, `Faltando ${d.faltando}`), h("button.botao.forte", { onclick: finalizar }, "Finalizar")]
        : d.finalizado ? h("button.botao.forte", { onclick: () => pagina("outro") }, "Outro manejo") : null);
    },
    foco: () => { for (const c of [texto, peso]) if (!c.hidden) c.focus(); },
    desfazer: () => pagina("apagar"),
    menu: () => [["Manejos feitos", () => pagina("anteriores")], ["Lançar no Fertili…", () => pagina("lancar_no_fertili")]],
  };
};

// ======================= Animais =======================
TELAS.animais = () => {
  let d;
  const busca = caixaDeBusca((texto) => pagina("buscar", { texto, fazenda_id: d.fazenda_id }));
  const fazenda = h("select", { "aria-label": "Fazenda", onchange: () => pagina("buscar", { texto: busca.entrada.value, fazenda_id: Number(fazenda.value) || null }) });
  const tabela = criarTabela({ aoAbrir: (id) => pagina("ficha", { animal_id: id }), acoes: (ids) => [["Completar perfil…", () => pagina("completar", { ids })], ["Transferir…", () => pagina("transferir", { ids }), ".forte"]],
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

// ======================= Fazendas =======================
TELAS.fazendas = () => {
  const tabela = criarTabela({ aoAbrir: (id) => pagina("editar", { fazenda_id: id }), vazio: () => [h("b", "Nenhuma fazenda ainda"), "Cadastre a primeira para começar o rebanho."] });
  const el = lista(tabela);
  return { el, tabela, atualizar(d) {
    el.titulo(d.total, d.total === 1 ? "fazenda" : "fazendas", "", [["Voltar", () => acao("app.abrir", { pagina: "animais" })], ["Nova fazenda", () => pagina("nova"), ".forte"]]);
    tabela.atualizar(d.tabela);
  } };
};
