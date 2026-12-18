"""
HATEOAS: toda resposta do gateway traz _links com as ações possíveis a partir dali.
Os links de uma venda dependem do status e de quem está olhando (comprador ou
vendedor), então o cliente descobre o que pode fazer seguindo os links, sem montar
URL nem conhecer as regras de transição.

Aqui também os ids de usuário das APIs internas viram nomes de usuário.
"""

from django.contrib.auth.models import User
from django.urls import reverse


def link(rota, metodo="GET", **kwargs):
    return {"href": reverse(rota, kwargs=kwargs or None), "method": metodo}


def nomes(ids):
    """{id: username} para os ids informados (auth_user é do gateway)."""
    return dict(User.objects.filter(id__in=set(ids)).values_list("id", "username"))


def links_raiz(autenticado):
    if not autenticado:
        return {
            "self": link("raiz"),
            "login": link("login", "POST"),
            "cadastro": link("cadastro", "POST"),
            "docs": link("docs"),
        }
    return {
        "self": link("raiz"),
        "pratos": link("pratos"),
        "meus_pratos": link("meus-pratos"),
        "pedidos": link("pedidos"),
        "vendas": link("vendas"),
        "extrato": link("extrato"),
        "docs": link("docs"),
    }


def prato_publico(prato, usuarios):
    """Prato do cardápio: troca vendedor_id pelo nome do vendedor."""
    publico = {chave: valor for chave, valor in prato.items() if chave not in ("vendedor_id", "disponivel")}
    return {**publico, "vendedor": usuarios.get(prato["vendedor_id"])}


def com_links_meu_prato(prato):
    """Prato do próprio usuário: pausar se está à venda, reativar se está pausado."""
    pid = prato["id"]
    links = {"meus_pratos": link("meus-pratos")}
    if prato["disponivel"]:
        links["pausar"] = link("prato-pausar", "POST", id=pid)
    else:
        links["reativar"] = link("prato-reativar", "POST", id=pid)
    publico = {chave: valor for chave, valor in prato.items() if chave != "vendedor_id"}
    return {**publico, "_links": links}


def com_links_venda(venda, usuario_id, usuarios):
    """Venda vista por usuario_id. O vendedor confirma; os dois podem cancelar enquanto está CRIADO."""
    vid = venda["id"]
    sou_vendedor = venda["vendedor_id"] == usuario_id
    links = {"self": link("venda", id=vid)}
    if sou_vendedor:
        links["vendas"] = link("vendas")
    else:
        links["pedido"] = link("pedido", id=venda["pedido_id"])

    if venda["status"] == "CRIADO":
        if sou_vendedor:
            links["confirmar"] = link("venda-confirmar", "POST", id=vid)
        links["cancelar"] = link("venda-cancelar", "POST", id=vid)
    elif venda["status"] == "CONFIRMADO":
        if venda["recibo"]:
            links["extrato"] = link("extrato")
        elif sou_vendedor:
            # Confirmada, mas o serviço financeiro estava fora do ar: dá para tentar o recibo de novo.
            links["emitir_recibo"] = link("venda-confirmar", "POST", id=vid)

    publico = {chave: valor for chave, valor in venda.items() if chave not in ("comprador_id", "vendedor_id")}
    return {
        **publico,
        "comprador": usuarios.get(venda["comprador_id"]),
        "vendedor": usuarios.get(venda["vendedor_id"]),
        "_links": links,
    }


def com_links_pedido(pedido, usuario_id):
    """Pedido do comprador, com as vendas (uma por vendedor) e os links de cada uma."""
    usuarios = nomes([pedido["comprador_id"]] + [v["vendedor_id"] for v in pedido["vendas"]])
    publico = {chave: valor for chave, valor in pedido.items() if chave not in ("comprador_id", "vendas")}
    return {
        **publico,
        "vendas": [com_links_venda(v, usuario_id, usuarios) for v in pedido["vendas"]],
        "_links": {"self": link("pedido", id=pedido["id"]), "pedidos": link("pedidos")},
    }
