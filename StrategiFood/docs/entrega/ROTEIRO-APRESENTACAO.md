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

1. Cliente web sem login: o menu só tem os links que a raiz `/api/` devolve sem token. Abrir o painel **Última resposta da API** e mostrar os `_links`.
2. Entrar como `aluno` / `strategi123`. O menu muda, porque a raiz passa a devolver mais links.
3. Montar um pedido no cardápio. Em **Meus pedidos**, o pedido CRIADO tem os botões Confirmar e Cancelar, vindos dos `_links` do pedido.
4. Confirmar: o gateway muda o status na api-rest e pede o recibo à api-soap. O pedido volta com o recibo e só o link do extrato.
5. **Extrato**: os dados vêm do serviço SOAP, convertidos em JSON pelo gateway. Testar um período invertido para mostrar o erro traduzido.
6. Swagger em `/api/docs/`: chamar `/api/pedidos/` sem token (401), fazer login, colar o token em **Authorize** e chamar de novo.

## Demonstração da Atividade 2 (SOAP, até 10 minutos)

Tudo na máquina servidora.

1. **Serviço ativo:** abrir `http://127.0.0.1:8002/ws/financeiro/?wsdl` no navegador.
2. **Estrutura do WSDL:** `types` (os tipos `IdPositivo`, `Dinheiro`, `Recibo`, `Extrato`), `message`, `portType` com as operações `emitirRecibo` e `consultarExtrato`, `binding` SOAP 1.1 e `service` com o endereço.
3. **Chamada válida** no SoapUI: `consultarExtrato` com o usuário 1 e o mês atual. Mostrar Envelope, Body e o namespace `http://strategifood.com/financeiro`.
4. **Chamada inválida:** `emitirRecibo` com o pedido `999999` (Fault `Client.PedidoNaoEncontrado`) e `consultarExtrato` com data `17/12/2026` (Fault `Client.SchemaValidationError`, barrado pelo contrato antes de chegar ao código).
5. **Testes:** rodar a suíte `Financeiro` (todos verdes).
6. **Cliente em outra linguagem:** em `cliente-soap/`, rodar `mvn -q compile exec:java`. Com `-Dcom.sun.xml.ws.transport.http.client.HttpTransportPipe.dump=true`, o terminal mostra os envelopes trocados.
