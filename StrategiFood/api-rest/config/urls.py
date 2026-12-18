from django.urls import path

from restaurante import views

urlpatterns = [
    path("pratos/", views.pratos),
    path("pedidos/", views.pedidos),
    path("pedidos/<int:pedido_id>/", views.pedido_detalhe),
]
