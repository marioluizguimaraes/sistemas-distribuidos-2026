from django.urls import path

from . import views

urlpatterns = [
    path("", views.RaizView.as_view(), name="raiz"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("pratos/", views.PratosView.as_view(), name="pratos"),
    path("pedidos/", views.PedidosView.as_view(), name="pedidos"),
    path("pedidos/<int:id>/", views.PedidoView.as_view(), name="pedido"),
    path("pedidos/<int:id>/confirmar/", views.ConfirmarPedidoView.as_view(), name="pedido-confirmar"),
    path("pedidos/<int:id>/cancelar/", views.CancelarPedidoView.as_view(), name="pedido-cancelar"),
    path("extrato/", views.ExtratoView.as_view(), name="extrato"),
]
