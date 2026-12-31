// Liga tudo: pede o estado ao programa, desenha o que mudou e cuida do teclado.
"use strict";

const $ = (id) => document.getElementById(id);
const ponte = () => window.pywebview.api;
let estado = null, conteudo = null, conteudoN = null, versao = 0;
let tela = null, telaNome = null, menuPrincipal = null;
const abertas = new Map();              // janelas pedidas pelo programa: id -> {veu, desenho}
const locais = [];                      // janelas que só existem na tela (opções, confirmações)

const janelaAberta = () => locais.length > 0 || abertas.size > 0;

// ======================= conversa com o programa =======================
/** Pede uma ação e redesenha. Devolve {valor, erro}; o erro aparece num aviso, a menos que quieto. */
async function acao(nome, dados, { quieto = false } = {}) {
  let r;
  try { r = JSON.parse(await ponte().chamar(nome, dados || {}, conteudoN)); }
  catch (e) { avisar("O programa não respondeu. Tente de novo.", "erro"); return { valor: null, erro: String(e) }; }
  if (!r) return { valor: null, erro: "" };
  receber(r);
  if (r.erro && !quieto) avisar(r.erro, "erro");
  return { valor: r.valor, erro: r.erro };
}
/** Abre a janela do sistema e, se algo foi escolhido, segue com o caminho. */
async function comArquivo(tipo, nome, pasta, depois) {
  const caminho = await ponte().escolher_arquivo(tipo, nome, pasta);
  if (!caminho) return false;
  await depois(caminho);
  return true;
}
function receber(r) {
  if (!r.estado || r.versao < versao) return;                    // uma resposta mais nova já chegou
  versao = r.versao;
  estado = r.estado;
  if (estado.conteudo) { conteudo = estado.conteudo; conteudoN = estado.conteudo_n; }
  desenhar();
}
async function acompanhar() {
  await acao("estado");
  for (;;) {
    try {
      const nova = await ponte().esperar(versao);
      if (nova < 0) return;                           // o programa está fechando
      if (nova > versao) await acao("estado");
    } catch (e) {                                     // uma falha não pode deixar a tela parada enquanto o bastão grava
      avisar("A tela não pôde ser atualizada. Tentando de novo.", "erro");
      await new Promise((ok) => setTimeout(ok, 1000));
    }
  }
}

// ======================= desenho =======================
function desenhar() {
  if (estado.fase === "inicio") return desenharAbertura();
  const nome = ["entrada", "saida", "conferencia"].includes(estado.pagina) ? "estoque" : estado.pagina;
  const chaveDaTela = `${estado.pagina}`;
  if (telaNome !== chaveDaTela) {
    fecharMenu();
    while (locais.length) locais[0].fechar();
    telaNome = chaveDaTela;
    tela = TELAS[nome]();
    $("pagina").replaceChildren(...tela.el);
    setTimeout(focar, 0);
  }
  document.body.dataset.pagina = estado.pagina;
  document.body.dataset.grupo = estado.modo || "";
  const cor = estado.painel?.cor || tela.cor?.(conteudo.pagina) || "espera";
  document.body.dataset.cor = cor;
  tingir();
  desenharTopo();
  desenharAparelhos();
  menuAberto?.querySelector(".aparelho")?.atualizar();
  tela.atualizar(conteudo.pagina, estado);
  desenharJanelas();
  if (estado.aviso && estado.aviso.n !== desenhar.aviso) { desenhar.aviso = estado.aviso.n; avisar(estado.aviso.texto, estado.aviso.cor); }
}

/** A barra de título da janela acompanha a cor da tela. */
function tingir() {
  const cor = getComputedStyle(document.body).getPropertyValue("--fundo").trim();
  if (tingir.atual === cor) return;
  tingir.atual = cor;
  ponte().tingir?.(cor, document.body.dataset.cor === "repetido");
}

const MARCAR_COMO = { resultado: "conferencia", fazendas: "animais", diferencas: "celular", historico: "manejo" };
/** O bastão e a balança, em todas as páginas: dois botões iguais, cada um com o seu menu. */
const botaoDoBastao = botaoDoAparelho("Bastão", "bastao", abrirBastao), botaoDaBalanca = botaoDoAparelho("Balança", "balanca", abrirBalanca);
function desenharAparelhos() {
  const c = estado.conexao, b = estado.balanca, fraca = c.bateria != null && c.bateria <= 20, ligado = c.estado === "conectado";
  botaoDoBastao.mostrar(ligado ? c.cabo ? "No cabo" : c.bateria == null ? "Ligado" : fraca ? `Bateria ${c.bateria}%` : `Ligado · ${c.bateria}%`
    : c.caiu ? "Caiu" : { procurando: "Buscando…", conectando: "Buscando…" }[c.estado] || "Desligado", ligado, c.caiu || (ligado && fraca));
  if (b) botaoDaBalanca.mostrar(b.procurando || b.estado === "procurando" ? "Buscando…" : b.estado !== "conectado" ? "Desligada" : b.kg ? `${b.kg} kg` : "Ligada", b.estado === "conectado");
}
function abrirBastao(el) {
  const c = estado.conexao, parado = c.estado === "desconectado" || c.estado === "erro", ligado = c.estado === "conectado";
  abrirMenu(el, [fichaDoAparelho("Bastão", linhasDoBastao), "-", parado ? ["Conectar", () => acao("app.procurar_bastao"), { forte: true }] : ["Escolher outro bastão", () => acao("app.procurar_bastao")],
    ["Conectar ao abrir o programa", () => acao("app.alternar_conectar_auto"), { marcado: estado.conectar_auto }], ["Dados recebidos do bastão", () => acao("app.abrir", { pagina: "monitor" })],
    c.responde && ["Apagar as leituras do bastão…", () => acao("app.apagar_guardadas"), { perigo: true }], !parado && [ligado ? "Desconectar" : "Parar de procurar", () => acao("app.desconectar_bastao")]]);
}
function linhasDoBastao() {
  const c = estado.conexao, ligado = c.estado === "conectado";
  return [["Situação", ligado ? c.cabo ? "Ligado no cabo USB" : "Ligado" : c.caiu ? "Caiu, procurando de novo" : c.estado === "conectando" ? "Conectando…" : c.estado === "procurando" ? "Procurando…" : "Desligado", c.caiu],
    ligado && !c.cabo && linhaDaBateria(c.bateria), ligado && !c.cabo && linhaDoSinal(c.sinal), ["Última leitura", c.ultima || "Nenhuma ainda"]];
}
function desenharTopo() {
  const atual = MARCAR_COMO[estado.pagina] || estado.pagina;
  trocar($("topo"), [atual, estado.pagina, estado.modo], () => [
    estado.modo && [h("button.item.casa", { title: "Voltar aos dois botões do início", onclick: () => acao("app.abrir", { pagina: "inicio" }) }, icone("casa"), "Início"), h("hr")],
    ...estado.paginas.map(([p, rotulo]) => h("button.item" + (p === atual ? ".on" : ""), { onclick: () => acao("app.abrir", { pagina: p }), "aria-current": p === atual ? "page" : null }, rotulo)),
    h("div.dupla", botaoDoBastao, botaoDaBalanca),
    h("button.redondo" + (atual === "celular" ? ".on" : ""), { title: "Celular e backup", "aria-label": "Celular e backup", "aria-current": atual === "celular" ? "page" : null, onclick: () => acao("app.abrir", { pagina: "celular" }) }, icone("celular")),
    menuPrincipal = h("button.redondo", { title: "Mais opções", "aria-label": "Mais opções", onclick: abrirMais }, icone("mais"))]);
}
function abrirMais() {
  abrirMenu(menuPrincipal, [...(tela.menu?.() || []), "-", ["Backup…", () => acao("app.abrir_backup")], ["Procurar versão nova…", () => acao("app.abrir_atualizacao", { procurar: true })], ["Relatórios…", () => acao("app.abrir_relatorios")], ["Sessões anteriores", () => acao("app.abrir", { pagina: "sessoes" })], "-",
    ["Som a cada leitura", () => acao("app.alternar_som"), { marcado: estado.som }], ["Modo debug", () => acao("app.alternar_debug"), { marcado: estado.debug }]]);
}

// ---------- janelas ----------
function moldura(classe, filhos, fechar, rotulo) {
  const cartao = h("div.cartao" + (classe ? "." + classe : ""), { role: "dialog", "aria-modal": "true", "aria-label": rotulo || null }, filhos, h("button.redondo.x", { type: "button", title: "Fechar", "aria-label": "Fechar", onclick: fechar }, icone("x")));
  const veu = h("div.veu", { onpointerdown: (e) => { if (e.target === veu) fechar(); } }, cartao);
  $("janelas").append(veu);
  return veu;
}
const focarNela = (veu, foco) => setTimeout(() => {
  if (!veu.isConnected) return;
  foco ? foco() : veu.querySelector(".botao.forte")?.focus({ preventScroll: true });
}, 0);

function desenharJanelas() {
  const ids = new Set(conteudo.janelas.map((j) => j.id));
  let fechou = false;
  for (const [id, a] of abertas) if (!ids.has(id)) { a.desenho.aoFechar?.(); a.veu.remove(); abertas.delete(id); fechou = true; }
  for (const { id, tipo, dados } of conteudo.janelas) {
    if (!abertas.has(id)) {
      fecharMenu();
      const j = (nome, d, opcoes) => acao(`janela:${id}.${nome}`, d, opcoes), desenho = JANELAS[tipo](dados, j);
      const veu = moldura(desenho.classe, desenho.el, () => j("fechar"), tipo);
      abertas.set(id, { veu, desenho, marca: null, fechar: () => j("fechar") });
      focarNela(veu, desenho.foco);
    }
    const a = abertas.get(id), marca = JSON.stringify(dados);
    if (a.marca !== marca) { a.marca = marca; a.desenho.atualizar?.(dados); }
  }
  if (fechou && !janelaAberta()) focar();
}

/** Janela que só existe na tela: montar(fechar) devolve o conteúdo. */
function abrirLocal(titulo, montar, classe, aoFechar) {
  const eu = { fechar() { if (!veu.isConnected) return; veu.remove(); locais.splice(locais.indexOf(eu), 1); aoFechar?.(); if (!janelaAberta()) focar(); } };
  const corpo = h("div.miolo"), veu = moldura(classe, [h("h2", titulo), corpo], eu.fechar, titulo);
  corpo.append(...[montar(eu.fechar)].flat());
  locais.push(eu);
  const primeiro = corpo.querySelector("input:not(:disabled)");
  focarNela(veu, primeiro && !corpo.querySelector("select") ? () => primeiro.focus() : null);
  return eu;
}
/** Pergunta de sim ou não. Devolve uma promessa com true ou false. */
const confirmar = (titulo, texto, sim, perigo) => new Promise((responder) => {
  let resposta = false;
  abrirLocal(titulo, (fechar) => [h("p", { style: "font-size:18.5px;margin:0" }, texto), h("div.botoes", h("button.botao.fim", { onclick: fechar }, "Cancelar"), h("button.botao.forte" + (perigo ? ".perigo" : ""), { onclick: () => { resposta = true; fechar(); } }, sim))], "estreito", () => responder(resposta));
});

function avisar(texto, cor) {
  const el = h("div" + (cor ? `.t-${cor}` : ""), texto);
  $("avisos").replaceChildren(el);
  setTimeout(() => el.remove(), Math.max(3200, texto.length * 75));
}

// ---------- abertura ----------
function desenharAbertura() {
  const e = estado, r = e.interrupcao;
  trocar($("topo"), "abertura", () => []);
  const restaurar = () => comArquivo("abrir_db", "", "", (caminho) => acao("inicio.restaurar", { caminho }));
  const comecar = (como) => acao("inicio.comecar", { como });
  trocar($("pagina"), e, () => h("div.abertura",
    h("h1", r ? "O programa fechou sozinho" : e.falha || e.problema ? "Problema nos dados" : "Inventário de Brincos"),
    r && [h("p", r.texto), r.ultimo && h("p", r.ultimo)],
    (e.falha || e.problema) && [h("p", e.falha || e.problema), e.restaurar && h("p", "O melhor é pôr no lugar o backup mais recente. Os arquivos atuais não são apagados.")],
    !r && !e.falha && !e.problema && [h("div.barra", h("i", { style: `width:${100 * e.etapa / e.etapas}%` })), h("p", { style: "font-size:16px" }, e.texto)],
    h("div.botoes", r && [h("button.botao.forte", { onclick: () => comecar("retomar") }, "Continuar de onde parou"), h("button.botao", { onclick: () => comecar("finalizar") }, "Finalizar essa sessão")],
      e.restaurar && h("button.botao" + (r ? "" : ".forte"), { onclick: restaurar }, "Restaurar um backup…"), e.abrir_assim && h("button.botao", { onclick: () => comecar("retomar") }, "Abrir assim mesmo"))));
  if (r) document.querySelector(".botao.forte")?.focus();
}

// ======================= teclado =======================
function focar() {
  if (!janelaAberta()) tela?.foco?.();
}
addEventListener("keydown", (e) => {
  if (!estado || estado.fase !== "pronto") return;
  const comando = e.metaKey || e.ctrlKey, digitando = e.target.matches?.("input, select, textarea");
  if (e.key === "Escape") {
    if (menuAberto) return fecharMenu();
    if (locais.length) return locais.at(-1).fechar();
    if (abertas.size) return [...abertas.values()].at(-1).fechar();
    if (tela.tabela?.desmarcar()) return;
    return focar();
  }
  if (menuAberto && ["ArrowDown", "ArrowUp"].includes(e.key)) {
    const itens = [...menuAberto.querySelectorAll("button")], i = itens.indexOf(document.activeElement);
    itens[(i + (e.key === "ArrowDown" ? 1 : -1) + itens.length) % itens.length]?.focus();
    return e.preventDefault();
  }
  if (janelaAberta()) return;
  if (comando && /^[0-9]$/.test(e.key)) {
    e.preventDefault();
    const pagina = e.key === "0" ? "inicio" : estado.paginas[e.key - 1]?.[0];
    return pagina && acao("app.abrir", { pagina });
  }
  if (comando && e.key.toLowerCase() === "z" && !e.shiftKey) {
    if (digitando && e.target.value) return;        // no meio da digitação, desfaz o que foi digitado
    e.preventDefault();
    return e.repeat ? null : tela.desfazer?.();     // tecla presa não apaga várias leituras
  }
  if (comando && e.key.toLowerCase() === "a" && !digitando && tela.tabela) { e.preventDefault(); return tela.tabela.marcarTodas(); }
  if (e.key === "F4") { e.preventDefault(); return tela.f4?.(); }
  // digitar em qualquer lugar vai para o campo da página, sem precisar clicar nele
  if (!comando && !e.altKey && !digitando && !menuAberto && /^[\p{L}\p{N}]$/u.test(e.key)) focar();
});
addEventListener("contextmenu", (e) => { if (!e.target.matches("input")) e.preventDefault(); });
addEventListener("resize", fecharMenu);

if (window.pywebview?.api?.chamar) acompanhar();
else addEventListener("pywebviewready", acompanhar);

// Só no rodapé, onde ficam Finalizar e Começar. Botão que acabou de aparecer embaixo do ponteiro não recebe o segundo clique de um clique duplo (Finalizar, depois "Continuar lendo").
document.addEventListener("click", (e) => {
  for (let el = e.target; el; el = el.parentElement)
    if (el._trocadoEm && performance.now() - el._trocadoEm < 450 && el.closest("footer")) { e.stopPropagation(); e.preventDefault(); return; }
}, true);
