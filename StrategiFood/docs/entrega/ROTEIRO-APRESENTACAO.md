# Roteiro da apresentação

Duas máquinas: o **servidor** roda os três serviços, o SoapUI e o cliente Java. A **máquina principal** só abre o cliente web.

## Antes do dia (com internet)

Na máquina que vai ser o servidor:

1. Clonar o repositório e instalar Python 3.11, Java 17 ou mais novo, Maven e SoapUI.
2. Criar o ambiente e instalar as dependências (ver [README](../../README.md#instalação)).
3. Rodar uma vez `mvn -q compile` em `cliente-soap/`. O Maven baixa as dependências nessa hora; se o laboratório estiver sem internet no dia, o cliente Java só funciona se isso já tiver sido feito.
4. Fazer um ensaio completo seguindo as seções abaixo.

## No dia: servidor

```bash
./scripts/preparar-banco.sh      # Windows: scripts\preparar-banco.bat
./scripts/subir-tudo.sh          # Windows: scripts\subir-tudo.bat
```

- Descobrir o IP: `ipconfig` (Windows) ou `ipconfig getifaddr en0` (macOS).
- No Windows, quando o firewall perguntar sobre o Python, clicar em **Permitir acesso** (redes privadas e públicas).
- Só a porta 8000 (gateway) precisa ser acessível de fora. As portas 8001 e 8002 recusam conexões de outras máquinas de propósito.

## No dia: máquina principal

1. Abrir `http://<ip-do-servidor>:8000/api/docs/` no navegador. Se abrir, a rede e o firewall estão ok.
2. Trocar o endereço em `frontend/js/config.js` para `http://<ip-do-servidor>:8000`.
3. Abrir `frontend/index.html`.

**Plano B**, se a porta 8000 estiver bloqueada: rodar tudo na máquina principal, com `http://127.0.0.1:8000` no `config.js`.

## Demonstração da Atividade 1 (Gateway)

Use duas abas anônimas (ou dois navegadores), uma para quem compra e outra para quem vende.

1. Cliente web sem login: o menu só tem os links que a raiz `/api/` devolve sem token (entrar, criar conta, Swagger). Abrir o painel **Última resposta da API** e mostrar os `_links`.
2. **Criar conta** com um nome novo (ou deixar alguém da plateia criar). O menu muda, porque a raiz passa a devolver mais links.
3. Em **Meus pratos**, pôr um prato à venda. Ele não aparece no próprio cardápio: ninguém compra o próprio prato.
4. No **Cardápio**, pôr no carrinho pratos do `aluno` e do `professor` e fazer o pedido. Em **Minhas compras**, o pedido aparece dividido em duas vendas, uma por vendedor, só com o botão Cancelar.
5. Na outra aba, entrar como `professor` / `strategi123`. Em **Minhas vendas**, a mesma venda aparece com **Confirmar venda** e Cancelar: os `_links` mudam conforme quem olha.
6. Confirmar: o gateway muda o status na api-rest e pede o recibo à api-soap. A venda volta com o recibo e só o link do extrato.
7. **Extrato** dos dois lados: a mesma venda aparece como COMPRA para quem comprou e como VENDA para o professor, que recebe o subtotal. Testar um período invertido para mostrar o erro traduzido.
8. Swagger em `/api/docs/`: chamar `/api/pedidos/` sem token (401), fazer login, colar o token em **Authorize** e chamar de novo.

## Demonstração da Atividade 2 (SOAP, até 10 minutos)

Tudo na máquina servidora.

1. **Serviço ativo:** abrir `http://127.0.0.1:8002/ws/financeiro/?wsdl` no navegador.
2. **Estrutura do WSDL:** `types` (os tipos `IdPositivo`, `Dinheiro`, `TipoLancamento`, `Recibo`, `Lancamento`, `Extrato`), `message`, `portType` com as operações `emitirRecibo` e `consultarExtrato`, `binding` SOAP 1.1 e `service` com o endereço.
3. **Chamada válida** no SoapUI: `consultarExtrato` com o usuário 1 e o mês atual. Mostrar Envelope, Body, o namespace `http://strategifood.com/financeiro` e os lançamentos, cada um marcado como COMPRA ou VENDA.
4. **Chamada inválida:** `emitirRecibo` com a venda `999999` (Fault `Client.VendaNaoEncontrada`) e `consultarExtrato` com data `17/12/2026` (Fault `Client.SchemaValidationError`, barrado pelo contrato antes de chegar ao código).
5. **Testes:** rodar a suíte `Financeiro` (todos verdes).
6. **Cliente em outra linguagem:** em `cliente-soap/`, rodar `mvn -q compile exec:java`. Com `-Dcom.sun.xml.ws.transport.http.client.HttpTransportPipe.dump=true`, o terminal mostra os envelopes trocados.
