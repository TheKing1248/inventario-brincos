// Peças usadas em todas as telas. Todo texto entra por textContent: nada do que o usuário digita vira HTML.
"use strict";

/** h("div.classe", {onclick, title}, filho, "texto", [mais filhos]) cria um elemento. */
function h(nome, atributos, ...filhos) {
  const [marca, ...classes] = nome.split(".");
  const el = document.createElement(marca || "div");
  if (classes.length) el.className = classes.join(" ");
  if (atributos && (atributos instanceof Node || typeof atributos !== "object" || Array.isArray(atributos))) {
    filhos.unshift(atributos);
    atributos = null;
  }
  for (const [chave, valor] of Object.entries(atributos || {})) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (chave.startsWith("on")) el.addEventListener(chave.slice(2), valor);
    else if (chave in el && typeof valor !== "string") el[chave] = valor;
    else if (chave === "value") el.value = valor;
    else el.setAttribute(chave, valor);
  }
  el.append(...filhos.flat(3).filter((f) => f !== null && f !== undefined && f !== false && f !== ""));
  return el;
}

// Ícones do conjunto Lucide (licença ISC)
const ICONES = {
  certo: '<path d="M20 6 9 17l-5-5"/>', x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  mais: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
  cabo: '<path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>',
  computador: '<rect width="18" height="12" x="3" y="4" rx="2"/><path d="M2 20h20"/>',
  celular: '<rect width="14" height="20" x="5" y="2" rx="2"/><path d="M12 18h.01"/>',
  levar: '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>', trazer: '<path d="M17 7 7 17"/><path d="M17 17H7V7"/>',
  bastao: '<rect x="9" y="9.5" width="6" height="12.5" rx="3"/><path d="M8.5 6a5 5 0 0 1 7 0"/><path d="M5.5 3a9.2 9.2 0 0 1 13 0"/>',
  balanca: '<circle cx="12" cy="5" r="3"/><path d="M6.5 8a2 2 0 0 0-1.9 1.46L2.1 18.5A2 2 0 0 0 4 21h16a2 2 0 0 0 1.92-2.54L19.4 9.5A2 2 0 0 0 17.48 8Z"/>',
  bluetooth: '<path d="m7 7 10 10-5 5V2l5 5L7 17"/>', busca: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  volta: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>', lista: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  atencao: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>', sobe: '<path d="m18 15-6-6-6 6"/>', desce: '<path d="m6 9 6 6 6-6"/>',
  casa: '<path d="m3 11 9-8 9 8"/><path d="M5 9.5V21h14V9.5"/>', esquerda: '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>', novo: '<path d="M5 12h14"/><path d="M12 5v14"/>', lapis: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
};
/** Todos têm o mesmo traço. Só o sinal de certo pequeno é mais grosso, para se ver. */
function icone(nome, tamanho = 20, traco = 2.2) {
  const caixa = document.createElement("template");
  caixa.innerHTML = `<svg width="${tamanho}" height="${tamanho}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${traco}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES[nome]}</svg>`;
  return caixa.content.firstChild;
}

const CORES = { Amarelo: "#f4c20d", Azul: "#2f6fde", Vermelho: "#d6362b", Verde: "#2f9e54", Laranja: "#ef7d1a", Branco: "#ffffff", Preto: "#1d1d1f", Rosa: "#f08db8", Roxo: "#8446c2" };
const TINTA_ESCURA = new Set(["Amarelo", "Branco", "Rosa", "Laranja"]);
const bolinha = (cor) => h("i.bolinha", { style: `background:${CORES[cor] || "#999"}` });
const tinta = (cor) => `background:${CORES[cor]};color:${TINTA_ESCURA.has(cor) ? "#241a00" : "#fff"}`;

/** Troca o conteúdo de um elemento só se ele mudou: mantém rolagem, foco e o clique em andamento. */
function trocar(el, chave, filhos) {
  const marca = JSON.stringify(chave);
  if (el._marca === marca) return;
  if (el._marca !== undefined) el._trocadoEm = performance.now();
  el._marca = marca;
  el.replaceChildren(...[filhos()].flat(3).filter(Boolean));
}

/** Brinco numa linha ou cartão pequeno: o que importa grande, o resto pequeno. */
const brinco = (p) => h("span.n", p.cor_brinco && bolinha(p.cor_brinco), p.prefixo && h("small", p.prefixo), p.numero);

// ---------- menu suspenso ----------
let menuAberto = null;
function fecharMenu() {
  menuAberto?.remove();
  menuAberto = null;
}
/** itens: [texto, ação, {marcado, perigo, desligado}] ou "-"; ou um elemento pronto. Item falso é ignorado. */
function abrirMenu(ancora, itens) {
  fecharMenu();
  const conteudo = itens instanceof Node ? [itens] : itens.filter(Boolean).filter((it, i, t) => it !== "-" || (i > 0 && i < t.length - 1 && t[i - 1] !== "-"))
    .map((it) => it instanceof Node ? it : it === "-" ? h("hr") : h("button" + (it[2]?.perigo ? ".perigo" : "") + (it[2]?.forte ? ".forte" : ""), { disabled: !!it[2]?.desligado, onclick: () => { fecharMenu(); it[1](); } }, it[0], it[2]?.marcado && icone("certo", 18, 3)));
  const menu = menuAberto = h("div.menu", { role: "menu" }, conteudo);
  document.body.append(menu);
  const a = ancora.getBoundingClientRect(), m = menu.getBoundingClientRect();
  menu.style.left = Math.max(10, Math.min(a.left, innerWidth - m.width - 14)) + "px";
  menu.style.top = Math.max(10, a.bottom + 8 + m.height > innerHeight ? a.top - m.height - 8 : a.bottom + 8) + "px";
  if (!(itens instanceof Node)) menu.querySelector("button")?.focus();
}
addEventListener("pointerdown", (e) => { if (menuAberto && !menuAberto.contains(e.target)) fecharMenu(); }, true);

/** O alto do menu do bastão e do da balança: como o aparelho está agora. Muda sozinho enquanto o menu está aberto.
 *  linhas() devolve [nome, valor, pede atenção]; as vazias não aparecem. */
function fichaDoAparelho(titulo, linhas) {
  const tabela = h("dl"), el = h("div.aparelho", h("b", titulo), tabela);
  el.atualizar = () => trocar(tabela, linhas().filter(Boolean), () => linhas().filter(Boolean).map(([nome, valor, alerta]) => h("div" + (alerta ? ".alerta" : ""), h("dt", nome), h("dd", valor))));
  el.atualizar();
  return el;
}
/** O botão do bastão e o da balança: o nome e, embaixo, como o aparelho está. É um elemento só, porque o peso muda o tempo todo. */
function botaoDoAparelho(nome, desenho, abrir) {
  const como = h("small"), el = h("button.aparelhos", { type: "button", onclick: () => abrir(el) }, icone(desenho), h("span", h("b", nome), como));
  el.mostrar = (situacao, ligado, alerta) => {
    if (como.textContent !== situacao) como.textContent = situacao;
    el.classList.toggle("ligado", ligado);
    el.classList.toggle("alerta", !!alerta);
    el.setAttribute("aria-label", `${nome}, ${situacao}`);
  };
  return el;
}
const SINAL = { forte: "Forte", bom: "Bom", fraco: "Fraco, chegue mais perto" };
const linhaDaBateria = (n) => ["Bateria", n == null ? "Não informa" : `${n}%`, n != null && n <= 20];
const linhaDoSinal = (s) => s && ["Sinal", SINAL[s], s === "fraco"];

/** As cores de brinco; devolve o elemento com .cor sempre atual. */
function paleta(cores, atual, aoEscolher) {
  const el = h("div.cores");
  el.cor = atual;
  el.escolher = (cor) => {
    el.cor = cor;
    for (const b of el.children) b.classList.toggle("on", b.title === cor);
  };
  el.append(...cores.map((c) => h("button", { type: "button", title: c, "aria-label": c, style: tinta(c), onclick: () => { el.escolher(c); aoEscolher?.(c); } })));
  el.escolher(atual);
  return el;
}

/** Botão com a cor do brinco: abre a paleta. acaoCor grava a escolha. */
function botaoDeCor(classe, aoEscolher) {
  const el = h("button" + classe, { title: "Cor do brinco (setas para cima e para baixo trocam)" });
  el.mudar = (cor, cores) => {
    el._cor = cor;
    el._cores = cores;
    el.style.cssText = tinta(cor);
    el.textContent = cor;
  };
  el.passo = (n) => aoEscolher(el._cores[(el._cores.indexOf(el._cor) + n + el._cores.length) % el._cores.length]);
  el.addEventListener("click", (e) => { e.preventDefault(); abrirMenu(el, paleta(el._cores, el._cor, (c) => { fecharMenu(); aoEscolher(c); })); });
  return el;
}
/** Setas para cima e para baixo no campo do número trocam a cor. */
const setasTrocamCor = (campo, botao) => campo.addEventListener("keydown", (e) => {
  const passo = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (passo) { e.preventDefault(); botao.passo(passo); }
});

/** Botões de escolha única. opcoes: [[valor, rótulo], ...] */
function trilho(opcoes, atual, aoEscolher) {
  const el = h("div.trilho", { role: "group" });
  el.mudar = (opcoes, atual) => trocar(el, [opcoes, atual], () => opcoes.map(([v, r]) =>
    h("button" + (v === atual ? ".on" : ""), { type: "button", "aria-pressed": String(v === atual), onclick: () => aoEscolher(v) }, r)));
  el.mudar(opcoes, atual);
  return el;
}

/** Interruptor com rótulo. */
const chave = (texto, ligada, aoMudar) => h("button.chave" + (ligada ? ".on" : ""), { type: "button", role: "switch", "aria-checked": String(ligada), onclick: aoMudar }, h("i"), texto);

// ---------- campos ----------
/** Campo com rótulo. opcoes: {sugestoes, opcoes: [[valor, rótulo]], desligado, classe, tipo} */
function campo(rotulo, nome, valor, opcoes = {}) {
  let entrada;
  if (opcoes.opcoes) {
    entrada = h("select", { name: nome, disabled: !!opcoes.desligado }, opcoes.opcoes.map(([v, r]) => h("option", { value: v }, r || "\u00a0")));
    entrada.value = valor ?? "";
  } else {
    entrada = h("input", { name: nome, value: valor ?? "", disabled: !!opcoes.desligado, autocomplete: "off", spellcheck: "false", placeholder: opcoes.dica || "" });
    if (opcoes.sugestoes) sugerir(entrada, opcoes.sugestoes);
  }
  const el = h("label.entrada" + (opcoes.classe || ""), rotulo, entrada);
  el.entrada = entrada;
  return el;
}
/** {nome: valor} de todos os campos dentro do elemento. */
const valores = (el) => Object.fromEntries([...el.querySelectorAll("input[name], select[name]")].filter((e) => !e.disabled).map((e) => [e.name, e.value]));

/** Sugestões enquanto se digita: o que já foi usado antes. */
function sugerir(entrada, lista) {
  let caixa = null, marcado = -1;
  const fechar = () => { caixa?.remove(); caixa = null; marcado = -1; };
  const escolher = (texto) => { entrada.value = texto; fechar(); entrada.dispatchEvent(new Event("change", { bubbles: true })); };
  const abrir = (tudo) => {
    fechar();
    const texto = entrada.value.trim().toLowerCase();
    const achados = lista.filter((s) => tudo || !texto || s.toLowerCase().includes(texto)).filter((s) => s !== entrada.value).slice(0, 40);
    if (!achados.length) return;
    const r = (entrada.closest("label") || entrada).getBoundingClientRect();
    caixa = h("div.sugestoes", { style: `left:${r.left}px;width:${r.width}px` }, achados.map((s) =>
      h("button", { type: "button", onpointerdown: (e) => { e.preventDefault(); escolher(s); } }, s)));
    document.body.append(caixa);
    const alto = caixa.offsetHeight;
    caixa.style.top = (r.bottom + 6 + alto > innerHeight ? r.top - alto - 6 : r.bottom + 6) + "px";
  };
  entrada.addEventListener("focus", () => abrir(true));
  entrada.addEventListener("input", () => abrir(false));
  entrada.addEventListener("blur", fechar);
  entrada.addEventListener("keydown", (e) => {
    if (!caixa) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const itens = caixa.children;
      itens[marcado]?.classList.remove("on");
      marcado = (marcado + (e.key === "ArrowDown" ? 1 : -1) + itens.length) % itens.length;
      itens[marcado].classList.add("on");
      itens[marcado].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter" && marcado >= 0) {
      e.preventDefault();
      e.stopPropagation();
      escolher(caixa.children[marcado].textContent);
    } else if (e.key === "Escape") {
      e.stopPropagation();
      fechar();
    }
  });
}

/** Espera a digitação parar antes de agir. */
function comCalma(funcao, ms = 140) {
  let relogio;
  return (...a) => { clearTimeout(relogio); relogio = setTimeout(() => funcao(...a), ms); };
}

// ---------- tabela ----------
const ALTURA_DA_LINHA = 54;
const textoDe = (v) => v && typeof v === "object" ? `${v.prefixo} ${v.numero}` : String(v ?? "");
/** Números como números, datas dd/mm/aaaa como datas, o resto como texto. */
function chaveDeOrdem(v) {
  const texto = textoDe(v).trim(), data = texto.match(/^(\d\d)\/(\d\d)\/(\d{4})(?: (\d\d):(\d\d))?$/);
  if (data) return [1, `${data[3]}${data[2]}${data[1]}${data[4] || ""}${data[5] || ""}`];
  const numero = texto.replace(/ /g, "");
  return numero && !isNaN(numero) ? [0, Number(numero)] : [2, texto.toLocaleLowerCase("pt-BR")];
}
function comparar(a, b) {
  const [ta, va] = chaveDeOrdem(a), [tb, vb] = chaveDeOrdem(b);
  return ta - tb || (typeof va === "string" ? va.localeCompare(vb, "pt-BR", { numeric: true }) : va - vb);
}

/**
 * Lista grande: só as linhas visíveis existem na página, então milhares de brincos rolam sem engasgar.
 * Clicar no título ordena. opcoes: {aoAbrir(id, linha), acoes(ids) => [[rótulo, ação, classe]], vazio}
 * Com "acoes", cada linha tem uma caixa de marcar, e a barra de ações aparece quando há marcadas.
 */
function criarTabela(opcoes) {
  let dados = { colunas: [], linhas: [] }, linhas = [], ordem = null, marcadas = new Set(), ultima = null;
  const titulos = h("div.titulos"), espaco = h("div"), corpo = h("div.corpo", { tabindex: -1 }, espaco), barra = h("div.selecao", { hidden: true }), vazio = h("div.vazio", { hidden: true });
  const el = h("div.tabela", titulos, corpo, vazio, barra);
  let moldes = "";

  function ordenar() {
    linhas = dados.linhas.slice();
    const c = ordem ? dados.colunas.indexOf(ordem.coluna) : -1;
    if (c >= 0) linhas.sort((a, b) => comparar(a.valores[c], b.valores[c]) * (ordem.invertida ? -1 : 1));
  }
  function desenharTitulos() {
    // o brinco tem a bolinha da cor e o número maior: ocupa mais que as letras dele
    const larguras = dados.colunas.map((c, i) => {
      const maior = dados.linhas.slice(0, 300).reduce((m, l) => Math.max(m, textoDe(l.valores[i]).length + (l.valores[i]?.numero ? 5 : 0)), c.length);
      const numero = dados.linhas.slice(0, 300).some((l) => l.valores[i]?.numero);      // brinco e chip nunca ficam cortados
      return `minmax(${numero ? 168 : Math.max(38, Math.ceil(c.length * 7.4))}px, ${Math.min(34, Math.max(7, maior))}fr)`;
    });
    moldes = (opcoes.acoes ? "24px " : "") + larguras.join(" ");
    titulos.style.gridTemplateColumns = moldes;
    const todas = linhas.length > 0 && marcadas.size === linhas.length;
    titulos.replaceChildren(...[opcoes.acoes && h("button.marca" + (todas ? ".on" : ""), { title: "Marcar todos", onclick: () => { marcadas = new Set(todas ? [] : linhas.map((l) => l.id)); desenhar(); } }, icone("certo", 15, 4)),
      ...dados.colunas.map((c) => h("button", { onclick: () => { ordem = { coluna: c, invertida: ordem?.coluna === c && !ordem.invertida }; ordenar(); desenhar(); } }, c,
        ordem?.coluna === c && icone(ordem.invertida ? "desce" : "sobe", 14, 3)))].filter(Boolean));
  }
  function marcar(l, i, e) {
    if (e.shiftKey && ultima !== null) for (let k = Math.min(i, ultima); k <= Math.max(i, ultima); k++) marcadas.add(linhas[k].id);
    else marcadas.has(l.id) ? marcadas.delete(l.id) : marcadas.add(l.id);
    ultima = i;
    desenhar();
  }
  function desenharLinhas() {
    const de = Math.max(0, Math.floor(corpo.scrollTop / ALTURA_DA_LINHA) - 6), ate = Math.min(linhas.length, de + Math.ceil(corpo.clientHeight / ALTURA_DA_LINHA) + 14);
    const novas = [];
    for (let i = de; i < ate; i++) {
      const l = linhas[i];
      novas.push(h("div.linha" + (l.tom ? `.t-${l.tom}.${l.tom}` : "") + (marcadas.has(l.id) ? ".on" : ""), {
        style: `top:${i * ALTURA_DA_LINHA}px;grid-template-columns:${moldes}`,
        onclick: (e) => opcoes.acoes && (e.target.closest(".marca") || e.metaKey || e.ctrlKey || e.shiftKey) ? marcar(l, i, e) : opcoes.aoAbrir?.(l.id, l, e.currentTarget),
      }, opcoes.acoes && h("span.marca", icone("certo", 15, 4)), l.valores.map((v, c) => v && typeof v === "object" ? brinco(v) : h("span" + (c === 1 ? ".sit" : ""), { title: String(v) }, String(v)))));
    }
    espaco.style.height = linhas.length * ALTURA_DA_LINHA + (marcadas.size ? 80 : 0) + "px";
    espaco.replaceChildren(...novas);
  }
  function desenhar() {
    desenharTitulos();
    desenharLinhas();
    corpo.hidden = titulos.hidden = !linhas.length;
    vazio.hidden = !!linhas.length;
    vazio.replaceChildren(...[opcoes.vazio?.() ?? "Nada aqui."].flat());
    barra.hidden = !marcadas.size;
    if (marcadas.size) barra.replaceChildren(h("span", `${marcadas.size} ${marcadas.size === 1 ? "marcado" : "marcados"}`),
      ...opcoes.acoes([...marcadas]).map(([r, f, c]) => h("button.botao" + (c || ""), { onclick: f }, r)));
  }
  el.atualizar = (novos) => {
    const marca = JSON.stringify(novos);
    if (marca === el._marca) return;
    el._marca = marca;
    dados = novos;
    const existem = new Set(dados.linhas.map((l) => l.id));
    marcadas = new Set([...marcadas].filter((id) => existem.has(id)));       // a leitura do bastão não desmarca nada
    ordenar();
    desenhar();
  };
  el.marcarTodas = () => { if (opcoes.acoes) { marcadas = new Set(linhas.map((l) => l.id)); desenhar(); } };
  el.desmarcar = () => { const havia = marcadas.size > 0; marcadas.clear(); if (havia) desenhar(); return havia; };
  el.marcadas = () => [...marcadas];
  corpo.addEventListener("scroll", desenharLinhas);
  new ResizeObserver(desenharLinhas).observe(corpo);
  return el;
}

// ---------- mapa ----------
const RAIO_DA_TERRA = 6371008.8;        // metros
/** O maior de 1, 2, 5, 10, 20… que cabe no limite: o tamanho da régua. */
function medidaRedonda(limite) {
  const base = 10 ** Math.floor(Math.log10(limite));
  return [5, 2, 1].map((n) => n * base).find((n) => n <= limite);
}
const distancia = (m) => m >= 1000 ? `${(m / 1000).toLocaleString("pt-BR")} km` : `${m} m`;

/**
 * Mapa em escala, desenhado aqui mesmo: funciona sem internet e as coordenadas não saem do computador.
 * Arrastar move, a roda do mouse aproxima. pontos: [{id, tipo, cor, observacao, latitude, longitude}]
 */
function criarMapa(aoAbrir) {
  const NS = "http://www.w3.org/2000/svg", MARGEM = [110, 56], ESCALA_MAXIMA = 12;
  const s = (nome, atributos, ...filhos) => {
    const e = document.createElementNS(NS, nome);
    for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
    e.append(...filhos);
    return e;
  };
  const desenho = s("svg", { role: "group", "aria-label": "Mapa dos pontos" }), regua = h("div.regua", h("i"), h("span"));
  const botao = (sinal, titulo, f) => h("button", { type: "button", title: titulo, "aria-label": titulo, onclick: f }, sinal);
  const el = h("div.mapa", desenho, h("div.norte", { title: "O norte fica para cima" }, "N"), regua,
    h("div.zoom", botao("+", "Aproximar", () => aproximar(1.6)), botao("−", "Afastar", () => aproximar(1 / 1.6)), botao("Ver tudo", "Mostrar todos os pontos", () => { enquadrar(); desenhar(); })));
  const medir = document.createElement("canvas").getContext("2d");
  let pontos = [], centro = { x: 0, y: 0 }, escala = 1, solto = true, arrasto = null, moveu = false, marca = null;
  const largura = () => el.clientWidth, altura = () => el.clientHeight;

  /** Latitude e longitude viram metros a leste e ao sul do meio dos pontos. Numa fazenda, a curva da Terra não aparece. */
  function projetar(lista) {
    if (!lista.length) return [];
    const grau = Math.PI / 180, meio = (c) => (Math.min(...lista.map((p) => p[c])) + Math.max(...lista.map((p) => p[c]))) / 2;
    const lat0 = meio("latitude"), lon0 = meio("longitude"), cos = Math.cos(lat0 * grau);
    return lista.map((p) => ({ ...p, x: (p.longitude - lon0) * grau * RAIO_DA_TERRA * cos, y: (lat0 - p.latitude) * grau * RAIO_DA_TERRA }));
  }
  function enquadrar() {
    if (!pontos.length || !largura()) return;
    const xs = pontos.map((p) => p.x), ys = pontos.map((p) => p.y), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    centro = { x: (x0 + x1) / 2, y: (y0 + y1) / 2 };
    escala = Math.min((largura() - 2 * MARGEM[0]) / Math.max(x1 - x0, 60), (altura() - 2 * MARGEM[1]) / Math.max(y1 - y0, 60), ESCALA_MAXIMA);
    solto = true;
  }
  function aproximar(fator, px = largura() / 2, py = altura() / 2) {
    const nova = Math.min(ESCALA_MAXIMA, Math.max(escala * fator, 1e-5)), dx = px - largura() / 2, dy = py - altura() / 2;
    centro = { x: centro.x + dx / escala - dx / nova, y: centro.y + dy / escala - dy / nova };
    escala = nova;
    solto = false;
    desenhar();
  }
  function desenhar() {
    if (el.hidden || !largura()) return;
    const L = largura(), A = altura();
    desenho.setAttribute("viewBox", `0 0 ${L} ${A}`);
    const visiveis = pontos.map((p) => ({ p, x: (p.x - centro.x) * escala + L / 2, y: (p.y - centro.y) * escala + A / 2 })).filter((v) => v.x > -20 && v.y > -20 && v.x < L + 20 && v.y < A + 20);
    medir.font = "600 15px Archivo, sans-serif";
    const ocupado = visiveis.map((v) => [v.x - 11, v.y - 11, v.x + 11, v.y + 11]);
    const cabe = (c, i) => c[0] > 4 && c[1] > 4 && c[2] < L - 4 && c[3] < A - 4 && !ocupado.some((o, k) => k !== i && c[0] < o[2] && c[2] > o[0] && c[1] < o[3] && c[3] > o[1]);
    desenho.replaceChildren(...visiveis.map(({ p, x, y }, i) => {
      let nome = p.observacao || p.tipo;
      if (nome.length > 26) nome = nome.slice(0, 25).trimEnd() + "…";
      const w = medir.measureText(nome).width + 4;
      const lugar = [[x + 15, y - 10, "start", x + 17, y + 5], [x - 15 - w, y - 10, "end", x - 17, y + 5], [x - w / 2, y - 34, "middle", x, y - 19], [x - w / 2, y + 14, "middle", x, y + 29]]
        .map(([cx, cy, ...resto]) => [[cx, cy, cx + w, cy + 20], ...resto]).find(([c]) => cabe(c, i));
      if (lugar) ocupado.push(lugar[0]);
      const inteiro = [p.tipo, p.observacao].filter(Boolean).join(": ");
      const g = s("g", { class: "ponto", role: "button", tabindex: "0", "aria-label": inteiro }, s("title", {}, inteiro), s("circle", { cx: x, cy: y, r: 22, class: "alvo" }), s("circle", { cx: x, cy: y, r: 10, fill: p.cor }));
      if (lugar) g.append(s("text", { x: lugar[2], y: lugar[3], "text-anchor": lugar[1] }, nome));
      g.addEventListener("click", () => { if (!moveu) aoAbrir(p.id); });
      g.addEventListener("keydown", (e) => { if (e.key === "Enter") aoAbrir(p.id); });
      return g;
    }));
    const m = medidaRedonda(150 / escala);
    regua.firstChild.style.width = `${m * escala}px`;
    regua.lastChild.textContent = distancia(m);
  }
  desenho.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = el.getBoundingClientRect();
    aproximar(Math.exp(-Math.max(-60, Math.min(60, e.deltaY)) * (e.ctrlKey ? 0.012 : 0.005)), e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  // o movimento é ouvido na página: redesenhar o mapa no meio não pode soltar o que está sendo arrastado
  desenho.addEventListener("pointerdown", (e) => { if (e.button === 0) { arrasto = { x: e.clientX, y: e.clientY, cx: centro.x, cy: centro.y }; moveu = false; } });
  const mover = (e) => {
    if (!arrasto) return;
    if (!el.isConnected || !e.buttons) { arrasto = null; return; }
    if (!moveu && Math.hypot(e.clientX - arrasto.x, e.clientY - arrasto.y) < 5) return;
    moveu = true;
    solto = false;
    centro = { x: arrasto.cx - (e.clientX - arrasto.x) / escala, y: arrasto.cy - (e.clientY - arrasto.y) / escala };
    desenhar();
  };
  desenho.addEventListener("pointerdown", () => { addEventListener("pointermove", mover); addEventListener("pointerup", () => { arrasto = null; removeEventListener("pointermove", mover); }, { once: true }); });
  new ResizeObserver(() => { if (solto) enquadrar(); desenhar(); }).observe(el);
  el.atualizar = (novos) => {
    const atual = JSON.stringify(novos);
    if (atual === marca) return;
    marca = atual;
    const ids = (l) => l.map((p) => p.id).sort().join();
    const mudaram = ids(novos) !== ids(pontos);
    pontos = projetar(novos);
    if (mudaram) enquadrar();                       // corrigir uma observação não tira o mapa do lugar
    desenhar();
  };
  return el;
}
