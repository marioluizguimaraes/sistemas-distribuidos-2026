from django.urls import path

from restaurante import views

urlpatterns = [
    path("pratos/", views.pratos),
    path("pratos/<int:prato_id>/", views.prato_detalhe),
    path("pedidos/", views.pedidos),
    path("pedidos/<int:pedido_id>/", views.pedido_detalhe),
    path("vendas/", views.vendas),
    path("vendas/<int:venda_id>/", views.venda_detalhe),
]
