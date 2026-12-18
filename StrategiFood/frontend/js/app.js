/*
 * Cliente web do StrategiFood. Fala só com o API Gateway.
 *
 * Qualquer usuário compra e vende: cadastra pratos em "Meus pratos", compra no
 * cardápio e confirma as vendas recebidas em "Minhas vendas".
 *
 * HATEOAS: o único endereço fixo aqui é a raiz "/api/". O menu é montado com os
 * _links da raiz e os botões de cada venda e de cada prato com os _links deles,
 * então o que aparece na tela é sempre o que o gateway diz que pode ser feito.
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

  // Rótulos das ações que podem vir nos _links de uma venda ou de um prato.
  const ACOES = {
    confirmar: { texto: "Confirmar venda", estilo: "botao--primario" },
    emitir_recibo: { texto: "Emitir recibo", estilo: "botao--primario" },
    cancelar: { texto: "Cancelar", estilo: "botao--perigo" },
    extrato: { texto: "Ver no extrato", estilo: "botao--secundario" },
    pausar: { texto: "Pausar vendas", estilo: "botao--secundario" },
    reativar: { texto: "Voltar a vender", estilo: "botao--primario" },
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
  const etiqueta = (texto, tipo) => el("span", { class: `etiqueta etiqueta--${tipo || texto.toLowerCase()}` }, texto);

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

  /** Botões para as ações conhecidas que vieram nos _links. */
  function botoesDeAcao(_links, executar) {
    const acoes = Object.entries(_links).filter(([rel]) => ACOES[rel]);
    if (!acoes.length) return null;
    return el("div", { class: "acoes" },
      acoes.map(([rel, link]) => el("button", {
        class: `botao ${ACOES[rel].estilo}`,
        title: `${link.method} ${link.href}`,
        onclick: () => executar(rel, link),
      }, ACOES[rel].texto)));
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
    $aviso.hidden = true;
  }

  async function carregarRaiz() {
    const raiz = await seguir(RAIZ);
    links = raiz._links;
    desenharMenu();
  }

  const MENU = [
    ["pratos", "#/cardapio", "Cardápio"],
    ["meus_pratos", "#/meus-pratos", "Meus pratos"],
    ["pedidos", "#/compras", "Minhas compras"],
    ["vendas", "#/vendas", "Minhas vendas"],
    ["extrato", "#/extrato", "Extrato"],
  ];

  function desenharMenu() {
    const logado = Boolean(links.pratos);
    $menu.replaceChildren(
      ...MENU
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

  // ------------------------------------------------------------ telas: entrar e criar conta

  function telaAcesso(modo) {
    const cadastro = modo === "cadastro";
    const erro = el("p", { class: "erro", hidden: true });
    const formulario = el("form", { class: "cartao login", onsubmit: enviar },
      el("h1", {}, cadastro ? "Criar conta" : "Entrar"),
      el("p", { class: "dica" }, cadastro
        ? "Com a conta você compra pratos de outras pessoas e vende os seus."
        : "Usuários de teste: aluno ou professor, senha strategi123."),
      el("label", {}, "Usuário", el("input", { name: "username", autocomplete: "username", required: true, autofocus: true, minlength: cadastro ? 3 : null })),
      el("label", {}, "Senha", el("input", {
        name: "password", type: "password", required: true,
        autocomplete: cadastro ? "new-password" : "current-password", minlength: cadastro ? 6 : null,
      })),
      cadastro ? el("p", { class: "dica" }, "A senha precisa ter pelo menos 6 caracteres.") : null,
      erro,
      el("button", { class: "botao botao--primario", type: "submit" }, cadastro ? "Criar conta" : "Entrar"),
      links.cadastro
        ? el("p", { class: "dica alternar" }, cadastro ? "Já tem conta? " : "Ainda não tem conta? ",
            el("a", { href: cadastro ? "#/login" : "#/cadastro" }, cadastro ? "Entrar" : "Criar conta"))
        : null,
    );

    async function enviar(evento) {
      evento.preventDefault();
      const campos = Object.fromEntries(new FormData(formulario));
      try {
        const resposta = await seguir(cadastro ? links.cadastro : links.login, campos);
        localStorage.setItem(CHAVE_TOKEN, resposta.access);
        localStorage.setItem(CHAVE_USUARIO, resposta.usuario);
        links = resposta._links;
        if (cadastro) avisar(`Conta ${resposta.usuario} criada.`);
        location.hash = "#/cardapio";
      } catch (e) {
        erro.textContent = e.message;
        erro.hidden = false;
      }
    }

    mostrar(formulario);
  }

  // ------------------------------------------------------------ tela: cardápio (comprar)

  async function telaCardapio() {
    carregando("Carregando cardápio...");
    const resposta = await seguir(links.pratos);
    const resumo = el("aside", { class: "cartao carrinho" });

    function desenharCarrinho() {
      const itens = Object.values(carrinho);
      const total = itens.reduce((soma, i) => soma + i.quantidade * i.prato.preco, 0);
      const vendedores = new Set(itens.map((i) => i.prato.vendedor));
      resumo.replaceChildren(
        el("h2", {}, "Seu pedido"),
        itens.length
          ? el("ul", { class: "lista-itens" },
              itens.map((i) => el("li", {}, `${i.quantidade}× ${i.prato.nome}`, el("span", {}, dinheiro(i.quantidade * i.prato.preco)))))
          : el("p", { class: "vazio" }, "Escolha os pratos no cardápio."),
        el("p", { class: "total" }, "Total dos itens", el("strong", {}, dinheiro(total))),
        el("p", { class: "dica" },
          vendedores.size > 1
            ? `O pedido vira ${vendedores.size} vendas, uma por vendedor. Cada vendedor confirma a sua.`
            : "O vendedor confirma a venda. A taxa de serviço de 10% entra no recibo."),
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
      if (!resposta.pratos.length) {
        grade.replaceChildren(el("p", { class: "vazio" }, "Ainda não há pratos de outras pessoas à venda."));
        return;
      }
      grade.replaceChildren(...resposta.pratos.map((prato) => {
        const quantidade = carrinho[prato.id]?.quantidade || 0;
        return el("article", { class: "cartao prato" },
          el("h3", {}, prato.nome),
          el("p", { class: "vendedor" }, `por ${prato.vendedor}`),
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
        avisar(`Pedido #${pedido.id} feito. Agora o vendedor confirma.`);
        location.hash = "#/compras";
      } catch (e) {
        avisar(e.message, "erro");
      }
    }

    desenharPratos();
    desenharCarrinho();
    mostrar(el("h1", {}, "Cardápio"),
      el("p", { class: "dica" }, "Pratos que outras pessoas estão vendendo. Os seus ficam em Meus pratos."),
      el("div", { class: "cardapio" }, grade, resumo));
  }

  // ------------------------------------------------------------ tela: meus pratos (vender)

  async function telaMeusPratos() {
    carregando("Carregando seus pratos...");
    const resposta = await seguir(links.meus_pratos);

    const erro = el("p", { class: "erro", hidden: true });
    const formulario = resposta._links.cadastrar_prato
      ? el("form", { class: "cartao form-prato", onsubmit: cadastrar },
          el("h2", {}, "Vender um prato"),
          el("label", {}, "Nome", el("input", { name: "nome", required: true, maxlength: 100 })),
          el("label", {}, "Descrição", el("input", { name: "descricao", maxlength: 200 })),
          el("label", {}, "Preço (R$)", el("input", { name: "preco", type: "number", min: "0.01", step: "0.01", required: true })),
          erro,
          el("button", { class: "botao botao--primario", type: "submit" }, "Pôr à venda"),
        )
      : null;

    async function cadastrar(evento) {
      evento.preventDefault();
      try {
        const prato = await seguir(resposta._links.cadastrar_prato, Object.fromEntries(new FormData(formulario)));
        avisar(`${prato.nome} está à venda.`);
        await telaMeusPratos();
      } catch (e) {
        erro.textContent = e.message;
        erro.hidden = false;
      }
    }

    async function executar(prato, rel, link) {
      try {
        await seguir(link);
        avisar(rel === "pausar" ? `${prato.nome} saiu do cardápio.` : `${prato.nome} voltou ao cardápio.`);
      } catch (e) {
        avisar(e.message, "erro");
      }
      await telaMeusPratos();
    }

    const lista = resposta.pratos.length
      ? el("div", { class: "grade" }, resposta.pratos.map((prato) =>
          el("article", { class: "cartao prato" },
            el("header", { class: "pedido__topo" },
              el("h3", {}, prato.nome),
              prato.disponivel ? etiqueta("À VENDA", "confirmado") : etiqueta("PAUSADO", "cancelado")),
            el("p", { class: "descricao" }, prato.descricao),
            el("strong", {}, dinheiro(prato.preco)),
            botoesDeAcao(prato._links, (rel, link) => executar(prato, rel, link)),
          )))
      : el("p", { class: "vazio" }, "Você ainda não vende nenhum prato.");

    mostrar(el("h1", {}, "Meus pratos"),
      el("div", { class: "meus-pratos" }, el("div", {}, lista), formulario));
  }

  // ------------------------------------------------------------ vendas (usadas em compras e em vendas)

  function blocoVenda(venda, papel, aoMudar) {
    async function executar(rel, link) {
      if (rel === "extrato") {
        location.hash = "#/extrato";
        return;
      }
      try {
        const atualizada = await seguir(link);
        avisar(rel === "cancelar" ? `Venda #${venda.id} cancelada.` : `Recibo ${atualizada.recibo.numero} emitido.`);
      } catch (e) {
        avisar(e.message, "erro");
      }
      await aoMudar();
    }

    const recibo = venda.recibo;
    return el("section", { class: "venda" },
      el("header", { class: "pedido__topo" },
        el("strong", {}, papel === "comprador" ? `Vendedor: ${venda.vendedor}` : `Comprador: ${venda.comprador}`),
        etiqueta(venda.status)),
      el("ul", { class: "lista-itens" },
        venda.itens.map((i) => el("li", {}, `${i.quantidade}× ${i.prato}`, el("span", {}, dinheiro(i.quantidade * i.preco_unitario))))),
      recibo
        ? el("div", { class: "recibo" },
            el("div", { class: "recibo__titulo" }, el("strong", {}, `Recibo ${recibo.numero}`), el("span", { class: "dica" }, `Emitido em ${dataHora(recibo.emitido_em)}`)),
            el("p", {}, "Subtotal", el("span", {}, dinheiro(recibo.subtotal))),
            el("p", {}, "Taxa de serviço (10%)", el("span", {}, dinheiro(recibo.taxa_servico))),
            el("p", { class: "total" }, "Total pago", el("strong", {}, dinheiro(recibo.total))),
            papel === "vendedor" ? el("p", { class: "dica" }, "Você recebe o subtotal; a taxa fica com a plataforma.") : null)
        : el("p", { class: "total" }, "Total dos itens", el("strong", {}, dinheiro(venda.total_itens))),
      venda.status === "CRIADO" && papel === "comprador" ? el("p", { class: "dica" }, "Aguardando o vendedor confirmar.") : null,
      botoesDeAcao(venda._links, executar),
    );
  }

  async function telaCompras() {
    carregando("Carregando suas compras...");
    const resposta = await seguir(links.pedidos);
    const titulo = el("h1", {}, "Minhas compras");

    if (!resposta.pedidos.length) {
      mostrar(titulo, el("p", { class: "vazio" }, "Você ainda não comprou nada. ", el("a", { href: "#/cardapio" }, "Ver o cardápio")));
      return;
    }
    mostrar(titulo, el("div", { class: "pedidos" }, resposta.pedidos.map((pedido) =>
      el("article", { class: "cartao pedido" },
        el("header", { class: "pedido__topo" },
          el("h2", {}, `Pedido #${pedido.id}`),
          el("span", { class: "dica" }, dataHora(pedido.criado_em))),
        pedido.vendas.length > 1 ? el("p", { class: "dica" }, `${pedido.vendas.length} vendedores, uma venda para cada.`) : null,
        pedido.vendas.map((venda) => blocoVenda(venda, "comprador", telaCompras)),
      ))));
  }

  async function telaVendas() {
    carregando("Carregando suas vendas...");
    const resposta = await seguir(links.vendas);
    const titulo = el("h1", {}, "Minhas vendas");

    if (!resposta.vendas.length) {
      mostrar(titulo, el("p", { class: "vazio" }, "Ninguém comprou seus pratos ainda. ", el("a", { href: "#/meus-pratos" }, "Ver meus pratos")));
      return;
    }
    mostrar(titulo,
      el("p", { class: "dica" }, "Confirme a venda para emitir o recibo pelo serviço financeiro (SOAP)."),
      el("div", { class: "pedidos" }, resposta.vendas.map((venda) =>
        el("article", { class: "cartao pedido" },
          el("header", { class: "pedido__topo" },
            el("h2", {}, `Venda #${venda.id}`),
            el("span", { class: "dica" }, `Pedido #${venda.pedido_id} · ${dataHora(venda.criado_em)}`)),
          blocoVenda(venda, "vendedor", telaVendas),
        ))));
  }

  // ------------------------------------------------------------ tela: extrato (SOAP)

  async function telaExtrato() {
    const hoje = new Date();
    const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const formulario = el("form", { class: "filtro", onsubmit: (e) => { e.preventDefault(); consultar(); } },
      el("label", {}, "De", el("input", { type: "date", name: "inicio", value: iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)), required: true })),
      el("label", {}, "Até", el("input", { type: "date", name: "fim", value: iso(hoje), required: true })),
      el("button", { class: "botao botao--primario", type: "submit" }, "Consultar"),
    );
    const resultado = el("div");
    const cartao = (rotulo, valor) => el("div", { class: "cartao" }, el("span", {}, rotulo), el("strong", {}, valor));

    async function consultar() {
      resultado.replaceChildren(el("p", { class: "vazio" }, "Consultando o serviço financeiro..."));
      try {
        const extrato = await seguir(links.extrato, undefined, Object.fromEntries(new FormData(formulario)));
        resultado.replaceChildren(
          el("div", { class: "resumo" },
            cartao("Período", `${data(extrato.data_inicio)} a ${data(extrato.data_fim)}`),
            cartao(`Gasto em ${extrato.quantidade_compras} compra(s)`, dinheiro(extrato.total_gasto)),
            cartao(`Recebido em ${extrato.quantidade_vendas} venda(s)`, dinheiro(extrato.total_recebido)),
          ),
          extrato.lancamentos.length
            ? el("table", { class: "tabela" },
                el("thead", {}, el("tr", {}, [["Tipo"], ["Recibo"], ["Pedido"], ["Emitido em"], ["Subtotal", "num"], ["Taxa", "num"], ["Total", "num"]].map(([t, c]) => el("th", { class: c }, t)))),
                el("tbody", {}, extrato.lancamentos.map((l) => el("tr", {},
                  el("td", {}, etiqueta(l.tipo)),
                  el("td", {}, l.numero),
                  el("td", {}, `#${l.pedido_id}`),
                  el("td", {}, dataHora(l.emitido_em)),
                  el("td", { class: "num" }, dinheiro(l.subtotal)),
                  el("td", { class: "num" }, dinheiro(l.taxa_servico)),
                  el("td", { class: "num" }, dinheiro(l.total)),
                ))))
            : el("p", { class: "vazio" }, "Nenhum recibo no período."),
        );
      } catch (e) {
        resultado.replaceChildren(el("p", { class: "erro" }, e.message));
      }
    }

    mostrar(el("h1", {}, "Extrato"),
      el("p", { class: "dica" }, "Compras e vendas com recibo, consultadas pelo gateway no serviço SOAP (operação consultarExtrato). Nas vendas, você recebe o subtotal."),
      formulario, resultado);
    await consultar();
  }

  // ------------------------------------------------------------ rotas

  const TELAS = {
    "#/cardapio": { rel: "pratos", tela: telaCardapio },
    "#/meus-pratos": { rel: "meus_pratos", tela: telaMeusPratos },
    "#/compras": { rel: "pedidos", tela: telaCompras },
    "#/vendas": { rel: "vendas", tela: telaVendas },
    "#/extrato": { rel: "extrato", tela: telaExtrato },
  };

  async function rotear() {
    const logado = Boolean(links.pratos);
    const rota = TELAS[location.hash];

    if (!logado) {
      const acesso = location.hash === "#/cadastro" && links.cadastro ? "cadastro" : "login";
      if (location.hash !== `#/${acesso}`) {
        location.hash = `#/${acesso}`; // o hashchange chama rotear de novo
        return;
      }
      desenharMenu();
      telaAcesso(acesso);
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
