"""
HATEOAS: toda resposta do gateway traz _links com as ações possíveis a partir dali.
Os links do pedido dependem do status, então o cliente descobre o que pode fazer
seguindo os links, sem montar URL nem conhecer as regras de transição.
"""

from django.urls import reverse


def link(rota, metodo="GET", **kwargs):
    return {"href": reverse(rota, kwargs=kwargs or None), "method": metodo}


def links_raiz(autenticado):
    if not autenticado:
        return {
            "self": link("raiz"),
            "login": link("login", "POST"),
            "docs": link("docs"),
        }
    return {
        "self": link("raiz"),
        "pratos": link("pratos"),
        "pedidos": link("pedidos"),
        "criar_pedido": link("pedidos", "POST"),
        "extrato": link("extrato"),
        "docs": link("docs"),
    }


def com_links_pedido(pedido):
    """Recebe o pedido da api-rest e devolve a versão pública, com _links conforme o status."""
    pid = pedido["id"]
    links = {"self": link("pedido", id=pid), "pedidos": link("pedidos")}

    if pedido["status"] == "CRIADO":
        links["confirmar"] = link("pedido-confirmar", "POST", id=pid)
        links["cancelar"] = link("pedido-cancelar", "POST", id=pid)
    elif pedido["status"] == "CONFIRMADO":
        if pedido["recibo"]:
            links["extrato"] = link("extrato")
        else:
            # Confirmado, mas o serviço financeiro estava fora do ar: dá para tentar o recibo de novo.
            links["emitir_recibo"] = link("pedido-confirmar", "POST", id=pid)

    publico = {chave: valor for chave, valor in pedido.items() if chave != "usuario_id"}
    return {**publico, "_links": links}
