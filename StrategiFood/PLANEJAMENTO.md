# StrategiFood: planejamento

Um único projeto atende as duas atividades da disciplina. O escopo é o mínimo que cumpre os requisitos obrigatórios das duas.

| Atividade | O que ela pede | Onde é atendida |
|---|---|---|
| 1: REST + API Gateway | Gateway com HATEOAS, JWT e Swagger, ao menos 2 APIs internas e um cliente web | `gateway/`, `api-rest/` e `api-soap/`, todos em Django, e o `frontend/` (HTML, CSS e JS) |
| 2: Serviço SOAP | Servidor SOAP com WSDL, 2 operações, cliente em outra linguagem, testes no SoapUI | `api-soap/` (Django + Spyne), testada no SoapUI e consumida pelo `cliente-soap/` (Java) |

O domínio é um restaurante: o usuário vê o cardápio, faz um pedido, confirma (o que gera o recibo) e consulta o extrato dos gastos.

## 1. Arquitetura

```
 Máquina principal                 Servidor (máquina do laboratório)
┌──────────────────┐   HTTP/JSON   ┌─────────────────────────────────────────────┐
│ frontend/        │ ────────────▶ │ gateway/  (Django, 0.0.0.0:8000)            │
│ HTML + CSS + JS  │  Bearer JWT   │  JWT · HATEOAS · Swagger em /api/docs/      │
└──────────────────┘               │      │                        │             │
                                   │      │ HTTP/JSON              │ SOAP/XML    │
                                   │      ▼                        ▼             │
                                   │ api-rest/                 api-soap/         │
                                   │ (Django, 127.0.0.1:8001)  (Django + Spyne,  │
                                   │ cardápio e pedidos         127.0.0.1:8002)  │
                                   │      │                    recibo e extrato  │
                                   │      └──────────┬─────────────┘             │
                                   │                 ▼                           │
                                   │     database/strategifood.sqlite3           │
                                   └─────────────────────────────────────────────┘
```

- São três projetos Django independentes, cada um com seu `manage.py` e sua porta.
- O frontend só conhece o gateway. O gateway escolhe o destino pela rota chamada: cardápio e pedidos vão para a `api-rest` (JSON), recibo e extrato vão para a `api-soap` (XML, via zeep).
- As duas APIs internas escutam só em `127.0.0.1`, então só o gateway as alcança. Com isso não é preciso chave interna nem autenticação entre serviços.
- Só o gateway monta os links HATEOAS e só ele valida o JWT.
- Como o servidor SOAP é Python, o gateway (também Python) não conta como o "cliente em linguagem diferente" da Atividade 2. Esse papel é do `cliente-soap/`, em Java.

## 2. Banco de dados único (SQLite)

### 2.1 Onde fica e como os projetos o encontram

O arquivo fica em `StrategiFood/database/strategifood.sqlite3`, fora de qualquer projeto. Os três `settings.py` apontam para ele da mesma forma:

```python
DB_PATH = os.environ.get(
    "STRATEGIFOOD_DB",
    BASE_DIR.parent / "database" / "strategifood.sqlite3",
)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DB_PATH,
        "OPTIONS": {"timeout": 20},  # espera em vez de falhar se outro processo estiver gravando
    }
}
```

A variável `STRATEGIFOOD_DB` só é necessária se o arquivo for movido.

### 2.2 Quem cria cada tabela

Para três projetos dividirem um arquivo sem conflito de migrations, cada tabela tem um único dono:

| Projeto | Tabelas que cria (`migrate`) | Como acessa o resto |
|---|---|---|
| `gateway/` | as do `django.contrib.auth` (`auth_user` e auxiliares) | não lê tabelas de domínio, fala com as APIs |
| `api-rest/` | `prato`, `pedido`, `item_pedido`, `recibo` | models normais |
| `api-soap/` | nenhuma (não roda `migrate`) | models com `managed = False` e o mesmo `db_table`, só para ler e gravar |

A tabela `recibo` é criada pela `api-rest` para que todas as migrations de domínio fiquem num só lugar. Quem grava nela é a `api-soap`.

### 2.3 Modelo

```
auth_user (Django)          prato
├ id                        ├ id
├ username                  ├ nome
└ password                  ├ descricao
      ▲                     ├ preco
      │ usuario_id          └ disponivel
      │                           ▲
pedido                            │ prato_id
├ id            ◀── pedido_id ── item_pedido
├ usuario_id                      ├ id
├ status                          ├ quantidade
└ criado_em                       └ preco_unitario
      ▲
      │ pedido_id (único)
recibo
├ id
├ numero
├ subtotal
├ taxa_servico
├ total
└ emitido_em
```

| Tabela | Coluna | Tipo | Observação |
|---|---|---|---|
| `prato` | id | inteiro, PK | |
| | nome | texto | |
| | descricao | texto | |
| | preco | decimal(8,2) | |
| | disponivel | booleano | só pratos disponíveis aparecem no cardápio |
| `pedido` | id | inteiro, PK | |
| | usuario_id | inteiro | id do `auth_user`. Sem FK no Django porque a tabela de usuários é de outro projeto |
| | status | texto | `CRIADO`, `CONFIRMADO` ou `CANCELADO` |
| | criado_em | data e hora | |
| `item_pedido` | id | inteiro, PK | |
| | pedido_id | FK → pedido | |
| | prato_id | FK → prato | |
| | quantidade | inteiro | maior que zero |
| | preco_unitario | decimal(8,2) | copiado do prato no momento do pedido |
| `recibo` | id | inteiro, PK | |
| | pedido_id | FK → pedido, único | um recibo por pedido |
| | numero | texto | ex.: `SF-2026-000042` |
| | subtotal | decimal(10,2) | soma de quantidade × preço unitário |
| | taxa_servico | decimal(10,2) | 10% do subtotal |
| | total | decimal(10,2) | subtotal + taxa |
| | emitido_em | data e hora | usada no filtro do extrato |

Ficou de fora de propósito: restaurante (é um só), endereço, entrega, pagamento e cadastro de usuário pelo app. Nenhuma das duas atividades pede isso.

### 2.4 Dados iniciais

Um script `scripts/preparar-banco.sh` (e `.bat`) faz, na ordem:

1. `migrate` no `gateway/` e na `api-rest/`;
2. cria dois usuários de teste no gateway (`aluno` e `professor`, senha `strategi123`);
3. roda `python manage.py seed` na `api-rest/`, que cadastra uns 8 pratos.

O arquivo `.sqlite3` fica no `.gitignore`. Quem clonar o repositório roda o script e tem o banco pronto.

## 3. Componentes

### 3.1 `api-rest/`: cardápio e pedidos (Django + Django REST Framework)

| Método | Rota | Uso |
|---|---|---|
| GET | `/pratos/` | cardápio (só disponíveis) |
| GET | `/pedidos/?usuario_id=` | pedidos do usuário |
| POST | `/pedidos/` | cria pedido com `usuario_id` e itens (`prato_id`, `quantidade`) |
| GET | `/pedidos/{id}/` | detalhe com itens e, se existir, o recibo |
| PATCH | `/pedidos/{id}/` | muda o status (`CONFIRMADO` ou `CANCELADO`, só a partir de `CRIADO`) |

Como o recibo está no mesmo banco, o detalhe do pedido já o devolve junto. Não é preciso uma operação SOAP só para buscar recibo.

### 3.2 `api-soap/`: recibo e extrato (Django + Spyne)

- Spyne (`spyne.server.django.DjangoApplication`) exposto em `/ws/financeiro/`, WSDL em `/ws/financeiro/?wsdl`. O Spyne está entre as opções citadas no enunciado e exige que o grupo declare tipos, namespace e operações à mão, o que atende à restrição de não usar um framework que abstraia o SOAP por completo.
- Protocolo `Soap11` na entrada e na saída, com validação `lxml` para rejeitar XML fora do contrato.
- Namespace: `http://strategifood.com/financeiro`.
- Atenção: o Spyne é antigo e tem problemas conhecidos com Python 3.12 ou mais novo. Fixar Python 3.11 e conferir isso na etapa 1, antes de escrever as operações.

| Operação | Entrada | O que faz | Saída | SOAP Fault quando |
|---|---|---|---|---|
| `emitirRecibo` | `pedidoId` | lê o pedido e os itens no banco, calcula os valores e grava o recibo | `Recibo`: numero, pedidoId, subtotal, taxaServico, total, emitidoEm | pedido não existe, pedido não está `CONFIRMADO`, recibo já emitido |
| `consultarExtrato` | `usuarioId`, `dataInicio`, `dataFim` | lê os recibos do usuário no período | `Extrato`: lista de `Recibo`, quantidadePedidos, totalGasto | `dataInicio` depois de `dataFim`, data em formato inválido |

As falhas usam `spyne.model.fault.Fault` com `faultcode` (ex.: `Client.PedidoNaoEncontrado`, `Client.PeriodoInvalido`) e mensagem, para que o SoapUI mostre um `<soap:Fault>` legível na apresentação.

O WSDL gerado também é salvo em `api-soap/wsdl/financeiro.wsdl`, para a entrega e para gerar o cliente Java.

### 3.3 `gateway/`: API Gateway (Django + DRF)

| Necessidade | Biblioteca |
|---|---|
| JWT | `djangorestframework-simplejwt` |
| Swagger/OpenAPI | `drf-spectacular` (`/api/docs/`) |
| Chamar a `api-rest` | `requests` |
| Chamar a `api-soap` | `zeep` |
| Frontend em outra máquina | `django-cors-headers` |

| Método | Rota do gateway | Destino |
|---|---|---|
| POST | `/api/auth/login/` | gateway: devolve o token (validade de 2 horas, sem refresh) |
| GET | `/api/` | raiz com links HATEOAS para o que o usuário pode fazer |
| GET | `/api/pratos/` | api-rest |
| GET, POST | `/api/pedidos/` | api-rest |
| GET | `/api/pedidos/{id}/` | api-rest |
| POST | `/api/pedidos/{id}/confirmar/` | api-rest (status `CONFIRMADO`) e depois api-soap `emitirRecibo` |
| POST | `/api/pedidos/{id}/cancelar/` | api-rest (status `CANCELADO`) |
| GET | `/api/extrato/?inicio=&fim=` | api-soap `consultarExtrato` |

Todas, exceto login e documentação, exigem `Authorization: Bearer <token>`. O `usuario_id` repassado às APIs vem sempre do token, nunca do corpo da requisição. O gateway também confere que o pedido pertence ao usuário do token.

HATEOAS: cada resposta traz `_links`, e os links mudam conforme o estado do pedido. O cliente não monta URLs, só segue os links.

```json
{
  "id": 42,
  "status": "CRIADO",
  "itens": [{ "prato": "Feijoada", "quantidade": 2, "preco_unitario": "28.90" }],
  "recibo": null,
  "_links": {
    "self":      { "href": "/api/pedidos/42/", "method": "GET" },
    "confirmar": { "href": "/api/pedidos/42/confirmar/", "method": "POST" },
    "cancelar":  { "href": "/api/pedidos/42/cancelar/", "method": "POST" },
    "pedidos":   { "href": "/api/pedidos/", "method": "GET" }
  }
}
```

Depois de confirmado, `confirmar` e `cancelar` somem, `recibo` vem preenchido e aparece o link `extrato`. Erros das APIs internas são traduzidos: SOAP Fault vira 400 com a mensagem do Fault, e serviço fora do ar vira 503.

### 3.4 `frontend/`: cliente web (HTML, CSS e JS puros)

- Telas: login, cardápio com carrinho, meus pedidos (com recibo quando houver) e extrato por período.
- `fetch` com o token guardado no `localStorage`. Resposta 401 volta para o login.
- Os botões de ação (confirmar, cancelar) são desenhados a partir dos `_links`. É assim que o HATEOAS fica visível na apresentação.
- `js/config.js` guarda a URL do gateway (`http://<IP-do-servidor>:8000`), a única coisa que muda no dia.

### 3.5 `cliente-soap/`: cliente consumidor da Atividade 2 (Java)

O `wsimport` (JAX-WS) gera as classes a partir do `financeiro.wsdl`, e um `Main` executa um recibo válido, um extrato válido e duas chamadas inválidas (pedido inexistente e período invertido), imprimindo o resultado e a mensagem de cada Fault. Um cliente Java gerado a partir de um WSDL produzido em Python é a prova direta de interoperabilidade e serve de roteiro para a demonstração de 10 minutos.

## 4. Estrutura de pastas

```
StrategiFood/
├── PLANEJAMENTO.md
├── README.md                 como instalar e subir tudo
├── database/                 strategifood.sqlite3 (fora do git)
├── gateway/                  Django, porta 8000
├── api-rest/                 Django, porta 8001
├── api-soap/                 Django + Spyne, porta 8002
│   └── wsdl/financeiro.wsdl
├── cliente-soap/             Java + Maven (wsimport)
├── frontend/                 index.html, css/, js/
├── docs/
│   ├── soapui/               projeto SoapUI e documentação exportada
│   ├── swagger/              openapi.yaml exportado do gateway
│   └── evidencias.pdf        entrega da Atividade 2 (até 4 páginas)
└── scripts/                  preparar-banco e subir-tudo (.sh e .bat)
```

Um único `requirements.txt` na raiz do StrategiFood atende os três projetos Django, com um só ambiente virtual.

## 5. Etapas

Cada etapa termina em um ou mais commits, o que gera o histórico de evolução pedido na Atividade 2.

| # | Etapa | Pronto quando |
|---|---|---|
| 1 | Esqueleto dos três projetos Django apontando para o banco único, `requirements.txt`, `.gitignore` | os três sobem nas portas 8000, 8001 e 8002 e o Spyne importa sem erro no Python 3.11 |
| 2 | `api-rest/`: models, migrations, seed, endpoints e `preparar-banco` | cardápio e pedidos funcionam via curl |
| 3 | `api-soap/`: models `managed = False`, `emitirRecibo`, `consultarExtrato` e Faults | `?wsdl` abre e as 2 operações respondem no SoapUI |
| 4 | SoapUI: casos válidos e inválidos com asserções e exportação da documentação | suíte toda verde e documentação em `docs/soapui/` |
| 5 | `cliente-soap/` em Java | o roteiro da demo roda no terminal com chamadas válidas e Faults |
| 6 | Gateway: login JWT, roteamento para as duas APIs, HATEOAS, tradução de erros e Swagger | fluxo login → pedido → confirmar → extrato pelo `/api/docs/` |
| 7 | Frontend | fluxo completo pelo navegador, sem erro no console |
| 8 | Ensaio em duas máquinas e entregas (PDF de evidências, link do GitHub) | frontend numa máquina usando o servidor em outra, pelo IP |

A etapa 3 depende da 2 só pelas tabelas. Depois disso, SOAP (3 a 5) e gateway (6) podem ser feitos em paralelo por pessoas diferentes do grupo.

## 6. Cuidados para a apresentação no laboratório

- Só o gateway escuta em `0.0.0.0:8000`. As APIs internas ficam em `127.0.0.1`, e o SoapUI e o cliente Java rodam na máquina servidora.
- `ALLOWED_HOSTS` e `CORS_ALLOWED_ORIGINS` do gateway lidos de variável de ambiente, para não editar código no dia.
- Testar antes se o firewall do laboratório libera a porta 8000. Plano B: tudo numa máquina só.
- Conferir Python 3.11 e Java 17 na máquina servidora, ou levar tudo instalado.
- Rodar `preparar-banco` antes da apresentação para começar com usuários e pratos cadastrados.

## 7. Justificativa técnica (rascunho para o PDF)

SOAP foi adequado ao serviço financeiro porque recibo e extrato pedem um contrato rígido e tipado: o WSDL fixa os campos, os tipos decimais e as falhas possíveis, e um consumidor em outra linguagem (Java) gera o cliente a partir dele sem combinar formato à parte. Cardápio e pedidos ficaram em REST porque são consumidos pelo navegador e se beneficiam de JSON e HATEOAS.

Dificuldade técnica: o primeiro WSDL gerado pelo Spyne declarava os campos de resposta como opcionais e anuláveis, e o wsimport gerava getters `JAXBElement` no Java. Os campos foram declarados obrigatórios (`minOccurs="1"`, `nillable="false"`). Também foi preciso fixar o Python 3.11, porque o Spyne 2.14 não funciona no 3.13. Texto final em `docs/entrega/evidencias.html`.

## 8. Pontos em aberto

- Nomes dos integrantes do grupo (vão no README e no PDF).
- Os scripts `.bat` ainda não foram testados em Windows.
- Se o GitHub será este repositório (`sistemas-distribuidos-2026`) ou um só para o StrategiFood. Um repositório próprio deixa a entrega mais limpa.
- O formato de entrega da Atividade 2 cita "Projeto servidor Java", mas as regras aceitam Python com Spyne. Vale confirmar com o professor. Se não for aceito, só a `api-soap/` muda de linguagem.
