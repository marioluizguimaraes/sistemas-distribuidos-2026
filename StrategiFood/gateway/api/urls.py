from django.urls import path

from . import views

urlpatterns = [
    path("", views.RaizView.as_view(), name="raiz"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/cadastro/", views.CadastroView.as_view(), name="cadastro"),
    path("pratos/", views.PratosView.as_view(), name="pratos"),
    path("meus-pratos/", views.MeusPratosView.as_view(), name="meus-pratos"),
    path("pratos/<int:id>/pausar/", views.PausarPratoView.as_view(), name="prato-pausar"),
    path("pratos/<int:id>/reativar/", views.ReativarPratoView.as_view(), name="prato-reativar"),
    path("pedidos/", views.PedidosView.as_view(), name="pedidos"),
    path("pedidos/<int:id>/", views.PedidoView.as_view(), name="pedido"),
    path("vendas/", views.VendasView.as_view(), name="vendas"),
    path("vendas/<int:id>/", views.VendaView.as_view(), name="venda"),
    path("vendas/<int:id>/confirmar/", views.ConfirmarVendaView.as_view(), name="venda-confirmar"),
    path("vendas/<int:id>/cancelar/", views.CancelarVendaView.as_view(), name="venda-cancelar"),
    path("extrato/", views.ExtratoView.as_view(), name="extrato"),
]
