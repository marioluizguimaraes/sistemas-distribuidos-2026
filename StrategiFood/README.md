# StrategiFood

Marketplace de comida caseira, onde qualquer usuário compra e vende pratos, feito para as atividades de Sistemas Distribuídos:

- **Atividade 1:** API Gateway com JWT, HATEOAS e Swagger, na frente de duas APIs internas, mais um cliente web.
- **Atividade 2:** serviço SOAP com WSDL, testado no SoapUI e consumido por um cliente em outra linguagem.

A arquitetura e as decisões estão em [PLANEJAMENTO.md](PLANEJAMENTO.md).

| Serviço | Tecnologia | Endereço |
|---|---|---|
| `gateway/` | Django + DRF | `http://<ip>:8000`, Swagger em `/api/docs/` |
| `api-rest/` | Django + DRF | `http://127.0.0.1:8001` (só local) |
| `api-soap/` | Django + Spyne | `http://127.0.0.1:8002/ws/financeiro/` (só local), WSDL em `?wsdl` e cópia em [api-soap/wsdl/](api-soap/wsdl/financeiro.wsdl) |
| `database/` | SQLite | `strategifood.sqlite3`, compartilhado pelos três |

## Requisitos

- **Python 3.11.** O Spyne 2.14 não funciona no 3.12 ou mais novo.
- Java 17, só para rodar o `cliente-soap/`.

## Instalação

macOS ou Linux:

```bash
cd StrategiFood
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Windows:

```bat
cd StrategiFood
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Preparar o banco

Cria as tabelas, os usuários de teste e 4 pratos à venda para cada um. Pode ser rodado mais de uma vez sem duplicar nada.

```bash
./scripts/preparar-banco.sh    # macOS ou Linux
scripts\preparar-banco.bat     # Windows
```

Usuários de teste: `aluno` e `professor`, os dois com a senha `strategi123`. Qualquer pessoa também pode criar a própria conta pelo cliente web.

Para começar do zero, apague `database/strategifood.sqlite3` e rode o script de novo.

## Subir os serviços

```bash
./scripts/subir-tudo.sh        # macOS ou Linux, Ctrl+C encerra os três
scripts\subir-tudo.bat         # Windows, abre uma janela por serviço
```

Para conferir, abra `http://127.0.0.1:8000/api/docs/`.

## API Gateway

Documentação interativa (Swagger) em `http://<ip>:8000/api/docs/`. Faça login em `POST /api/auth/login/`, copie o `access` e use o botão **Authorize**. A especificação OpenAPI exportada está em [docs/swagger/openapi.yaml](docs/swagger/openapi.yaml).

| Método | Rota | Encaminha para |
|---|---|---|
| GET | `/api/` | gateway (links HATEOAS, muda se estiver logado) |
| POST | `/api/auth/login/` | gateway (token JWT de 2 horas) |
| POST | `/api/auth/cadastro/` | gateway (cria a conta e já devolve o token) |
| GET | `/api/pratos/` | api-rest (cardápio: pratos de outros usuários) |
| POST | `/api/pratos/` | api-rest (pôr um prato à venda) |
| GET | `/api/meus-pratos/` | api-rest |
| POST | `/api/pratos/{id}/pausar/` e `/reativar/` | api-rest |
| GET, POST | `/api/pedidos/` | api-rest (minhas compras / fazer pedido) |
| GET | `/api/pedidos/{id}/` | api-rest |
| GET | `/api/vendas/` | api-rest (minhas vendas) |
| GET | `/api/vendas/{id}/` | api-rest |
| POST | `/api/vendas/{id}/confirmar/` | api-rest e api-soap `emitirRecibo` |
| POST | `/api/vendas/{id}/cancelar/` | api-rest |
| GET | `/api/extrato/?inicio=&fim=` | api-soap `consultarExtrato` |

Um pedido pode ter pratos de vários vendedores: ele é dividido em uma **venda** por vendedor, e cada venda tem status e recibo próprios. Ninguém compra o próprio prato.

Toda resposta traz `_links` com as ações possíveis. Os links de uma venda dependem do status e de quem olha: com `CRIADO`, o vendedor recebe `confirmar` e `cancelar`, e o comprador só `cancelar`; com `CONFIRMADO`, os dois recebem `extrato`. Se o serviço SOAP estiver fora do ar na confirmação, o vendedor recebe `emitir_recibo` para tentar de novo. Nos pratos do próprio usuário, aparece `pausar` ou `reativar`.

Erros vêm sempre como `{"erro": "...", "codigo": "..."}`. Um SOAP Fault vira 400, 404 ou 409 com o código do Fault, e um serviço interno fora do ar vira 503.

## Cliente web

O [frontend/](frontend/) é HTML, CSS e JavaScript puros, sem build. Basta abrir o `frontend/index.html` no navegador (Chrome, Edge ou Firefox).

Se o gateway estiver em outra máquina, troque o endereço em [frontend/js/config.js](frontend/js/config.js) pelo IP do servidor, por exemplo `http://192.168.0.10:8000`.

Telas: entrar ou criar conta, cardápio (comprar), meus pratos (vender), minhas compras, minhas vendas e extrato.

O único endereço fixo no código é a raiz `/api/`. O menu é montado com os `_links` da raiz e os botões de cada venda e de cada prato com os `_links` deles. O painel **Última resposta da API**, no rodapé, mostra o JSON recebido, com os links.

## Testes do serviço SOAP (SoapUI)

O projeto fica em [docs/soapui/StrategiFood-Financeiro-soapui-project.xml](docs/soapui/StrategiFood-Financeiro-soapui-project.xml). Com os serviços no ar, a suíte `Financeiro` roda:

- **emitirRecibo:** um passo em Groovy faz o `aluno` comprar pratos do `professor` duas vezes pela api-rest, gerando duas vendas. Depois vêm 1 chamada válida e 5 inválidas (recibo repetido, venda não confirmada, venda inexistente, id não numérico, id ausente);
- **consultarExtrato:** 1 chamada válida (mês atual do usuário `aluno`, conferindo que há uma COMPRA) e 3 inválidas (período invertido, data fora do formato, id zero).

As chamadas válidas são checadas contra o WSDL (Schema Compliance). As inválidas conferem o `faultcode` esperado. Como as vendas são criadas na hora, a suíte pode ser repetida sem preparar o banco de novo.

No SoapUI: **File → Import Project**, escolha o arquivo e rode a suíte `Financeiro`. Pelo terminal:

```bash
/Applications/SoapUI-5.9.1.app/Contents/java/app/bin/testrunner.sh -r docs/soapui/StrategiFood-Financeiro-soapui-project.xml
```

A documentação do serviço, gerada pelo **Create Documentation** do SoapUI (botão direito na interface `FinanceiroService`), está em [docs/soapui/documentacao/FinanceiroService.html](docs/soapui/documentacao/FinanceiroService.html).

## Cliente SOAP em Java

O [cliente-soap/](cliente-soap/) consome o serviço SOAP (Python) a partir de Java. As classes de acesso são geradas pelo `wsimport` a partir de [api-soap/wsdl/financeiro.wsdl](api-soap/wsdl/financeiro.wsdl) durante o build. Requer Java 17 ou mais novo e Maven, e os serviços no ar.

```bash
cd cliente-soap
mvn -q compile exec:java                      # extrato válido + 2 chamadas inválidas
mvn -q compile exec:java -Dexec.args="5"      # também emite o recibo da venda confirmada 5
```

Para ver os envelopes SOAP enviados e recebidos, acrescente `-Dcom.sun.xml.ws.transport.http.client.HttpTransportPipe.dump=true`.

## Apresentação e entrega

- [docs/entrega/ROTEIRO-APRESENTACAO.md](docs/entrega/ROTEIRO-APRESENTACAO.md): preparação das duas máquinas, plano B e o roteiro das demonstrações das duas atividades.
- [docs/entrega/evidencias.html](docs/entrega/evidencias.html): modelo do PDF de evidências da Atividade 2 (4 páginas). Salve os prints em `docs/entrega/prints/` com os nomes indicados no arquivo, abra no Chrome e use **Salvar como PDF**.
