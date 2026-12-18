/*
 * Cliente web do StrategiFood. Fala só com o API Gateway.
 *
 * HATEOAS: o único endereço fixo aqui é a raiz "/api/". O menu é montado com os
 * _links da raiz e os botões de cada pedido com os _links daquele pedido, então
 * o que aparece na tela é sempre o que o gateway diz que pode ser feito.
 */
(() => {
  "use strict";

  const GATEWAY = window.STRATEGIFOOD.GATEWAY_URL.replace(/\/$/, "");
  const RAIZ = { href: "/api/", method: "GET" };
  const CHAVE_TOKEN = "strategifood.token";
  const CHAVE_USUARIO = "strategifood.usuario";

  const $conteudo = document.getElementById("conteudo");
  const $menu = document.getElementById("menu");
  const $sessao = document.getElementById("sessao");
  const $aviso = document.getElementById("aviso");

  let links = {};        // _links da raiz: definem o menu e as telas disponíveis
  let carrinho = {};     // prato_id -> { prato, quantidade }

  // Rótulos das ações que podem vir nos _links de um pedido.
  const ACOES = {
    confirmar: { texto: "Confirmar pedido", estilo: "botao--primario" },
    emitir_recibo: { texto: "Emitir recibo", estilo: "botao--primario" },
    cancelar: { texto: "Cancelar", estilo: "botao--perigo" },
    extrato: { texto: "Ver no extrato", estilo: "botao--secundario" },
  };

  // ------------------------------------------------------------ utilidades

  /** Cria um elemento. Texto entra sempre por textContent, nunca como HTML. */
  function el(tag, atributos = {}, ...filhos) {
    const no = document.createElement(tag);
    for (const [nome, valor] of Object.entries(atributos)) {
      if (nome === "class") no.className = valor;
      else if (nome.startsWith("on")) no.addEventListener(nome.slice(2), valor);
      else if (valor !== false && valor != null) no.setAttribute(nome, valor === true ? "" : valor);
    }
    for (const filho of filhos.flat()) {
      if (filho == null || filho === false) continue;
      no.append(filho instanceof Node ? filho : document.createTextNode(String(filho)));
    }
    return no;
  }

  const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  const dinheiro = (valor) => moeda.format(Number(valor));
  const dataHora = (iso) => new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  const data = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString("pt-BR");

  let temporizadorAviso;
  function avisar(texto, tipo = "sucesso") {
    $aviso.textContent = texto;
    $aviso.className = `aviso aviso--${tipo}`;
    $aviso.hidden = false;
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => { $aviso.hidden = true; }, 4500);
  }

  function mostrar(...nos) {
    $conteudo.replaceChildren(...nos);
  }

  function carregando(texto = "Carregando...") {
    mostrar(el("p", { class: "vazio" }, texto));
  }

  // ------------------------------------------------------------ chamadas ao gateway

  class ErroApi extends Error {
    constructor(mensagem, status) {
      super(mensagem);
      this.status = status;
    }
  }

  function registrarResposta(link, status, dados) {
    document.getElementById("painel-api-resumo").textContent = `· ${link.method} ${link.href} → ${status}`;
    document.getElementById("painel-api-corpo").textContent = JSON.stringify(dados, null, 2);
  }

  /** Segue um link HATEOAS ({ href, method }) e devolve o JSON da resposta. */
  async function seguir(link, corpo, query) {
    const token = localStorage.getItem(CHAVE_TOKEN);
    const opcoes = { method: link.method, headers: {} };
    if (token) opcoes.headers.Authorization = `Bearer ${token}`;
    if (corpo !== undefined) {
      opcoes.headers["Content-Type"] = "application/json";
      opcoes.body = JSON.stringify(corpo);
    }
    const url = GATEWAY + link.href + (query ? `?${new URLSearchParams(query)}` : "");

    let resposta;
    try {
      resposta = await fetch(url, opcoes);
    } catch {
      throw new ErroApi(`Não foi possível falar com o gateway em ${GATEWAY}. Confira se ele está no ar e o endereço em js/config.js.`, 0);
    }
    const dados = await resposta.json().catch(() => ({}));
    registrarResposta(link, resposta.status, dados);

    if (resposta.status === 401 && token) {
      encerrarSessao();
      throw new ErroApi("Sua sessão expirou. Entre de novo.", 401);
    }
    if (!resposta.ok) throw new ErroApi(mensagemDeErro(dados, resposta.status), resposta.status);
    return dados;
  }

  /** Monta uma mensagem legível a partir de {"erro", "detalhes"} do gateway. */
  function mensagemDeErro(dados, status) {
    const partes = [dados.erro || `Erro ${status}.`];
    const coletar = (valor) => {
      if (typeof valor === "string") partes.push(valor);
      else if (Array.isArray(valor)) valor.forEach(coletar);
      else if (valor && typeof valor === "object") Object.values(valor).forEach(coletar);
    };
    coletar(dados.detalhes);
    return partes.join(" ");
  }

  // ------------------------------------------------------------ sessão e menu

  function encerrarSessao() {
    localStorage.removeItem(CHAVE_TOKEN);
    localStorage.removeItem(CHAVE_USUARIO);
    carrinho = {};
  }

  async function carregarRaiz() {
    const raiz = await seguir(RAIZ);
    links = raiz._links;
    desenharMenu();
  }

  function desenharMenu() {
    const logado = Boolean(links.pratos);
    const itens = [
      ["pratos", "#/cardapio", "Cardápio"],
      ["pedidos", "#/pedidos", "Meus pedidos"],
      ["extrato", "#/extrato", "Extrato"],
    ];
    $menu.replaceChildren(
      ...itens
        .filter(([rel]) => links[rel])
        .map(([, hash, texto]) => el("a", { href: hash, class: location.hash === hash ? "ativo" : "" }, texto)),
      links.docs ? el("a", { href: GATEWAY + links.docs.href, target: "_blank", rel: "noopener" }, "API (Swagger)") : null,
    );
    $sessao.replaceChildren(
      logado
        ? el("span", {}, localStorage.getItem(CHAVE_USUARIO) || "",
            el("button", { class: "botao botao--link", onclick: sair }, "Sair"))
        : "",
    );
  }

  async function sair() {
    encerrarSessao();
    await iniciar("#/login");
  }

  // ------------------------------------------------------------ telas

  function telaLogin() {
    const erro = el("p", { class: "erro", hidden: true });
    const formulario = el("form", { class: "cartao login", onsubmit: entrar },
      el("h1", {}, "Entrar"),
      el("p", { class: "dica" }, "Usuários de teste: aluno ou professor, senha strategi123."),
      el("label", {}, "Usuário", el("input", { name: "username", autocomplete: "username", required: true, autofocus: true })),
      el("label", {}, "Senha", el("input", { name: "password", type: "password", autocomplete: "current-password", required: true })),
      erro,
      el("button", { class: "botao botao--primario", type: "submit" }, "Entrar"),
    );

    async function entrar(evento) {
      evento.preventDefault();
      const campos = Object.fromEntries(new FormData(formulario));
      try {
        const resposta = await seguir(links.login, campos);
        localStorage.setItem(CHAVE_TOKEN, resposta.access);
        localStorage.setItem(CHAVE_USUARIO, resposta.usuario);
        links = resposta._links;
        location.hash = "#/cardapio";
      } catch (e) {
        erro.textContent = e.message;
        erro.hidden = false;
      }
    }

    mostrar(formulario);
  }

  async function telaCardapio() {
    carregando("Carregando cardápio...");
    const resposta = await seguir(links.pratos);
    const resumo = el("aside", { class: "cartao carrinho" });

    function desenharCarrinho() {
      const itens = Object.values(carrinho);
      const total = itens.reduce((soma, i) => soma + i.quantidade * i.prato.preco, 0);
      resumo.replaceChildren(
        el("h2", {}, "Seu pedido"),
        itens.length
          ? el("ul", { class: "lista-itens" },
              itens.map((i) => el("li", {}, `${i.quantidade}× ${i.prato.nome}`, el("span", {}, dinheiro(i.quantidade * i.prato.preco)))))
          : el("p", { class: "vazio" }, "Escolha os pratos no cardápio."),
        el("p", { class: "total" }, "Total dos itens", el("strong", {}, dinheiro(total))),
        el("p", { class: "dica" }, "A taxa de serviço de 10% entra no recibo, na confirmação."),
        el("button", {
          class: "botao botao--primario",
          disabled: !itens.length || !resposta._links.criar_pedido,
          onclick: fazerPedido,
        }, "Fazer pedido"),
      );
    }

    function alterar(prato, delta) {
      const atual = carrinho[prato.id]?.quantidade || 0;
      const nova = Math.max(0, atual + delta);
      if (nova) carrinho[prato.id] = { prato, quantidade: nova };
      else delete carrinho[prato.id];
      desenharPratos();
      desenharCarrinho();
    }

    const grade = el("div", { class: "grade" });
    function desenharPratos() {
      grade.replaceChildren(...resposta.pratos.map((prato) => {
        const quantidade = carrinho[prato.id]?.quantidade || 0;
        return el("article", { class: "cartao prato" },
          el("h3", {}, prato.nome),
          el("p", { class: "descricao" }, prato.descricao),
          el("div", { class: "prato__rodape" },
            el("strong", {}, dinheiro(prato.preco)),
            el("div", { class: "quantidade" },
              el("button", { class: "botao botao--icone", "aria-label": `Tirar ${prato.nome}`, disabled: !quantidade, onclick: () => alterar(prato, -1) }, "−"),
              el("span", { "aria-label": "Quantidade" }, quantidade),
              el("button", { class: "botao botao--icone", "aria-label": `Adicionar ${prato.nome}`, onclick: () => alterar(prato, 1) }, "+"),
            ),
          ),
        );
      }));
    }

    async function fazerPedido() {
      const itens = Object.values(carrinho).map((i) => ({ prato_id: i.prato.id, quantidade: i.quantidade }));
      try {
        const pedido = await seguir(resposta._links.criar_pedido, { itens });
        carrinho = {};
        avisar(`Pedido #${pedido.id} criado. Confirme para gerar o recibo.`);
        location.hash = "#/pedidos";
      } catch (e) {
        avisar(e.message, "erro");
      }
    }

    desenharPratos();
    desenharCarrinho();
    mostrar(el("h1", {}, "Cardápio"), el("div", { class: "cardapio" }, grade, resumo));
  }

  async function telaPedidos() {
    carregando("Carregando pedidos...");
    const resposta = await seguir(links.pedidos);

    if (!resposta.pedidos.length) {
      mostrar(el("h1", {}, "Meus pedidos"),
        el("p", { class: "vazio" }, "Você ainda não fez nenhum pedido. ", el("a", { href: "#/cardapio" }, "Ver o cardápio")));
      return;
    }
    mostrar(el("h1", {}, "Meus pedidos"), el("div", { class: "pedidos" }, resposta.pedidos.map(cartaoPedido)));
  }

  function cartaoPedido(pedido) {
    const acoes = Object.entries(pedido._links).filter(([rel]) => ACOES[rel]);

    async function executar(rel, link) {
      if (rel === "extrato") {
        location.hash = "#/extrato";
        return;
      }
      try {
        const atualizado = await seguir(link);
        avisar(rel === "cancelar" ? `Pedido #${pedido.id} cancelado.` : `Recibo ${atualizado.recibo.numero} emitido.`);
      } catch (e) {
        avisar(e.message, "erro");
      }
      await telaPedidos();
    }

    return el("article", { class: "cartao pedido" },
      el("header", { class: "pedido__topo" },
        el("h2", {}, `Pedido #${pedido.id}`),
        el("span", { class: `etiqueta etiqueta--${pedido.status.toLowerCase()}` }, pedido.status),
      ),
      el("p", { class: "dica" }, `Feito em ${dataHora(pedido.criado_em)}`),
      el("ul", { class: "lista-itens" },
        pedido.itens.map((i) => el("li", {}, `${i.quantidade}× ${i.prato}`, el("span", {}, dinheiro(i.quantidade * i.preco_unitario))))),
      pedido.recibo
        ? el("div", { class: "recibo" },
            el("div", { class: "recibo__titulo" }, el("strong", {}, `Recibo ${pedido.recibo.numero}`), el("span", { class: "dica" }, `Emitido em ${dataHora(pedido.recibo.emitido_em)}`)),
            el("p", {}, "Subtotal", el("span", {}, dinheiro(pedido.recibo.subtotal))),
            el("p", {}, "Taxa de serviço (10%)", el("span", {}, dinheiro(pedido.recibo.taxa_servico))),
            el("p", { class: "total" }, "Total", el("strong", {}, dinheiro(pedido.recibo.total))))
        : el("p", { class: "total" }, "Total dos itens", el("strong", {}, dinheiro(pedido.total_itens))),
      acoes.length
        ? el("div", { class: "acoes" },
            acoes.map(([rel, link]) => el("button", {
              class: `botao ${ACOES[rel].estilo}`,
              title: `${link.method} ${link.href}`,
              onclick: () => executar(rel, link),
            }, ACOES[rel].texto)))
        : null,
    );
  }

  async function telaExtrato() {
    const hoje = new Date();
    const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const formulario = el("form", { class: "filtro", onsubmit: (e) => { e.preventDefault(); consultar(); } },
      el("label", {}, "De", el("input", { type: "date", name: "inicio", value: iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)), required: true })),
      el("label", {}, "Até", el("input", { type: "date", name: "fim", value: iso(hoje), required: true })),
      el("button", { class: "botao botao--primario", type: "submit" }, "Consultar"),
    );
    const resultado = el("div");

    async function consultar() {
      resultado.replaceChildren(el("p", { class: "vazio" }, "Consultando o serviço financeiro..."));
      try {
        const extrato = await seguir(links.extrato, undefined, Object.fromEntries(new FormData(formulario)));
        resultado.replaceChildren(
          el("div", { class: "resumo" },
            el("div", { class: "cartao" }, el("span", {}, "Período"), el("strong", {}, `${data(extrato.data_inicio)} a ${data(extrato.data_fim)}`)),
            el("div", { class: "cartao" }, el("span", {}, "Pedidos"), el("strong", {}, extrato.quantidade_pedidos)),
            el("div", { class: "cartao" }, el("span", {}, "Total gasto"), el("strong", {}, dinheiro(extrato.total_gasto))),
          ),
          extrato.recibos.length
            ? el("table", { class: "tabela" },
                el("thead", {}, el("tr", {}, [["Recibo"], ["Pedido"], ["Emitido em"], ["Subtotal", "num"], ["Taxa", "num"], ["Total", "num"]].map(([t, c]) => el("th", { class: c }, t)))),
                el("tbody", {}, extrato.recibos.map((r) => el("tr", {},
                  el("td", {}, r.numero),
                  el("td", {}, `#${r.pedido_id}`),
                  el("td", {}, dataHora(r.emitido_em)),
                  el("td", { class: "num" }, dinheiro(r.subtotal)),
                  el("td", { class: "num" }, dinheiro(r.taxa_servico)),
                  el("td", { class: "num" }, dinheiro(r.total)),
                ))))
            : el("p", { class: "vazio" }, "Nenhum recibo no período."),
        );
      } catch (e) {
        resultado.replaceChildren(el("p", { class: "erro" }, e.message));
      }
    }

    mostrar(el("h1", {}, "Extrato"),
      el("p", { class: "dica" }, "Consulta feita pelo gateway no serviço SOAP (operação consultarExtrato)."),
      formulario, resultado);
    await consultar();
  }

  // ------------------------------------------------------------ rotas

  const TELAS = {
    "#/cardapio": { rel: "pratos", tela: telaCardapio },
    "#/pedidos": { rel: "pedidos", tela: telaPedidos },
    "#/extrato": { rel: "extrato", tela: telaExtrato },
  };

  async function rotear() {
    const logado = Boolean(links.pratos);
    let rota = TELAS[location.hash];

    if (!logado) {
      if (location.hash !== "#/login") {
        location.hash = "#/login"; // o hashchange chama rotear de novo
        return;
      }
      desenharMenu();
      telaLogin();
      return;
    }
    if (!rota || !links[rota.rel]) {
      location.hash = "#/cardapio";
      return;
    }
    desenharMenu();
    try {
      await rota.tela();
    } catch (e) {
      if (e.status === 401) return iniciar("#/login");
      mostrar(el("p", { class: "erro" }, e.message));
    }
  }

  async function iniciar(hash) {
    try {
      // Token expirado: seguir() já limpou a sessão, então a segunda tentativa vai sem token.
      await carregarRaiz().catch((e) => (e.status === 401 ? carregarRaiz() : Promise.reject(e)));
    } catch (e) {
      mostrar(el("div", { class: "cartao" }, el("h1", {}, "Gateway indisponível"), el("p", { class: "erro" }, e.message)));
      return;
    }
    if (hash && location.hash !== hash) location.hash = hash;
    else await rotear();
  }

  window.addEventListener("hashchange", rotear);
  iniciar();
})();
