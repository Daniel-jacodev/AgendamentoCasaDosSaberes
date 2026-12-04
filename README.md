# Backend da Casa de Saberes Cego Aderaldo

API FastAPI para consultar a programação, solicitar uso de espaços e agendar visitas mediadas. A agenda pública ajuda o visitante a planejar a ida à Casa. A agenda de gestão permite que a equipe analise solicitações, organize horários e acompanhe o uso dos espaços. Os registros ficam no PostgreSQL e as contas ficam no Keycloak.

- [Executar localmente](#executar-localmente)
- [Integrar o frontend](#integrar-o-frontend)
- [Consultar contratos e regras da API](#contratos-e-regras-da-api)
- [Entender e testar o código](#manutenção-do-backend)

## Executar localmente

Para desenvolver, use Python 3.13 ou superior, Docker com Compose e Bash. Execute os comandos a partir da raiz do repositório.

```bash
cp -n .env.example .env
# Edite o .env com senhas e segredo de cliente próprios. Configure SMTP se for testar notificações.
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./scripts/start-db.sh
./scripts/start-keycloak.sh
./scripts/start-back.sh
```

O último comando mantém a API em primeiro plano, com recarga automática. Ele também inicia e aguarda o PostgreSQL caso o primeiro comando de inicialização do banco tenha sido omitido. O Keycloak tem uma inicialização separada para que seja possível trabalhar nas rotas públicas sem subir o provedor de identidade. Aguarde a importação do realm para testar cadastro e sessão.

| Serviço | Endereço padrão | Finalidade |
| --- | --- | --- |
| API | `http://127.0.0.1:8000` | Recebe requisições do frontend. |
| Swagger e OpenAPI | `http://127.0.0.1:8000/docs`, `/redoc` e `/openapi.json` | Permitem explorar operações e consultar tipos, enums e respostas. |
| PostgreSQL da API | `127.0.0.1:5432` | Guarda agenda, propostas e conteúdo publicado no volume `app-db-data`. |
| Keycloak | `http://localhost:8080/admin` | Permite gerenciar identidades e papéis. Usa o volume separado `keycloak-db-data`. |

A API cria as tabelas na inicialização e aplica os ajustes de compatibilidade implementados em `app/config/database.py`. Execute o comando abaixo para confirmar que a API consulta o banco. Uma agenda inicial vazia responde com `{"eventos":[]}`.

```bash
curl -i http://127.0.0.1:8000/eventos/aceitos
```

`Ctrl+C` encerra a API. `docker compose down` para os serviços Docker preservando os volumes. Consulte os comandos de logs e portas no [guia dos scripts](scripts/README.md) e o cadastro do realm no [guia do Keycloak](Documentação/Keycloak.md).

### Configuração por ambiente

| Variáveis | Uso |
| --- | --- |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Conexão da API ao PostgreSQL. Nome, usuário e senha também inicializam o banco local no Compose. |
| `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD`, `KEYCLOAK_DB_*` | Conta de administração inicial e banco do Keycloak local. |
| `KEYCLOAK_PORT`, `KEYCLOAK_HOSTNAME` | Porta no host e endereço público do Keycloak local. |
| `KEYCLOAK_SERVER_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`, `KEYCLOAK_CLIENT_SECRET` | Endereço alcançável pelo backend e credenciais do cliente. O ID do cliente é a audiência esperada do token. |
| `KEYCLOAK_ISSUER_URL` | Emissor esperado do token quando o endereço público do realm difere do endereço interno usado pela API. |
| `CORS_ORIGINS` | Origens dos frontends que chamarão a API pelo navegador. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_REPLY_TO` | Envio de notificações. A porta padrão é `587`. O remetente usa `SMTP_USER` quando `SMTP_FROM` está ausente. `SMTP_REPLY_TO` é opcional. |

## Integrar o frontend

### Endereço da API e CORS

No repositório do frontend `Casa-dos-saberes`, inicie o servidor com `API_URL=http://127.0.0.1:8000 ./scripts/iniciar.sh` e abra `http://127.0.0.1:3000`. O JavaScript chama o FastAPI diretamente. Em hospedagem estática, o endereço vem de `js/config.js`. Uma integração WordPress também pode definir `globalThis.csaConfig = { apiUrl: 'https://api.seusite.com.br' }` antes de carregar os scripts de configuração e acesso à API. Use um endereço acessível ao navegador e mantenha os segredos no backend.

As origens locais `http://127.0.0.1:3000` e `http://localhost:3000` são permitidas por padrão. Para outra porta ou domínio, defina no `.env` e reinicie a API. Cada origem contém protocolo, domínio e porta, quando aplicável.

```dotenv
CORS_ORIGINS=http://127.0.0.1:3000,http://localhost:3000,https://seusite.com.br
```

O middleware responde ao preflight do navegador, aceita os métodos `GET`, `POST`, `PUT`, `PATCH` e `DELETE` e permite os cabeçalhos `Authorization` e `Content-Type`. Ele expõe `Content-Disposition` para que o frontend possa usar o nome sugerido nos downloads.

### Sessão e permissões

A API delega cadastro, senhas e emissão de tokens ao Keycloak para centralizar o controle de acesso. A sessão do frontend é apresentada à API por meio do cabeçalho `Authorization: Bearer <access_token>`. A API verifica assinatura, expiração, emissor, audiência e presença de `sub`. Nas rotas marcadas como **Administrador**, ela também confere o papel de realm `administrador` em `realm_access.roles`. Atribua o papel no Keycloak e faça novo login para que ele apareça no token.

| Operação | Entrada e resultado | Finalidade |
| --- | --- | --- |
| `POST /usuarios` | JSON com `nome`, `email` e `senha` de 8 a 128 caracteres. Retorna `201` com `id`, `nome` e `email`. | Cria a identidade usada para entrar. |
| `POST /usuarios/login` | JSON com `email` e `senha`. Retorna tokens e validades. | Inicia a sessão usada nas operações protegidas. |
| `POST /usuarios/refresh` | JSON com `refresh_token`. Retorna novo par de tokens e validades. | Renova o acesso durante o uso do painel sem exigir nova senha. |
| `GET /usuarios/me` | Exige Bearer. Retorna `id`, `nome` e `email`. | Permite restaurar a identidade do usuário ao abrir o painel. |

Login e renovação retornam `access_token`, `refresh_token`, `expires_in`, `refresh_expires_in` e `token_type`. Use o access token no cabeçalho e reserve o refresh token para a rota de renovação. Após `401` numa operação protegida, o frontend pode renovar uma vez e repetir a operação com o novo token. Se a renovação for recusada, solicite novo login.

### Respostas e tratamento de erros

| HTTP | Significado para a integração |
| --- | --- |
| `200` / `201` | Consulta ou atualização realizada / registro criado. Use a resposta para atualizar o estado da interface. |
| `204` | Operação realizada com corpo vazio. |
| `400` | Entrada recusada pela operação, por exemplo PDF inválido ou acima do limite. |
| `401` | Credenciais recusadas, sessão expirada ou Bearer exigido e ausente ou inválido. |
| `403` | Token válido sem o papel exigido pela rota. |
| `404` | Registro, sala ou anexo solicitado indisponível. |
| `409` | Conflito de agenda, de transição de status ou e-mail já cadastrado. Atualize a disponibilidade se o conflito for de horário. |
| `422` | Campo ou regra de entrada inválida. `detail` pode ser texto ou uma lista com localização e mensagem do erro. |
| `502` / `503` | Falha na comunicação com o provedor de identidade ou configuração de cadastro ausente. |

### Exemplo de solicitação de evento

Escolha uma data futura e consulte as janelas para o espaço 5. O intervalo de exemplo abaixo vai das 18h às 20h. Use-o somente se estiver contido em uma janela devolvida pela consulta.

```bash
API_URL=http://127.0.0.1:8000
DIA=2027-06-15
curl -fsS "$API_URL/disponibilidade?espaco_id=5&data=$DIA"

curl -i "$API_URL/eventos/" \
  -H 'Content-Type: application/json' \
  -d "{
    \"titulo\": \"Mostra de curtas\",
    \"descricao\": \"Sessão de curtas seguida de conversa com o público.\",
    \"espaco_id\": 5,
    \"data_inicio\": \"${DIA}T18:00:00\",
    \"data_fim\": \"${DIA}T20:00:00\",
    \"email\": \"contato@example.com\"
  }"
```

Sem Bearer, o POST retorna `201` com o ID e o status `pendente`. Use esse ID na fila de gestão. Um evento confirmado passa a aparecer em `GET /eventos/aceitos`.

## Contratos e regras da API

As tabelas distinguem acesso **Público**, **Bearer** (token válido) e **Administrador** (token válido com o papel). Os endereços usam a barra final onde ela faz parte da rota.

### Disponibilidade e horários

O calendário de disponibilidade orienta a escolha de um horário antes do envio. A programação pública divulga o que já foi confirmado. A API usa os mesmos limites de expediente e duração na consulta e na gravação. No PostgreSQL, um bloqueio transacional por tabela serializa a verificação e a gravação para impedir pedidos simultâneos conflitantes.

| Rota pública | Agenda |
| --- | --- |
| `GET /disponibilidade?espaco_id=5&data=AAAA-MM-DD` | Agenda do espaço selecionado. |
| `GET /visitas/disponibilidade?data=AAAA-MM-DD` | Agenda de mediação, independente da agenda de eventos. |

As respostas incluem `data`, `bloqueios` e `horarios_reservaveis`. Cada intervalo tem `data_inicio` e `data_fim`. A consulta de espaços também retorna `espaco_id`, `duracao_minima_horas` e `duracao_maxima_horas`. Os bloqueios agrupam períodos sobrepostos ou contíguos de pedidos pendentes e confirmados. O usuário escolhe um intervalo inteiro dentro de uma janela livre. Horários consecutivos são permitidos.

O horário civil é o de Fortaleza (`America/Fortaleza`). Envie datas e horas como `AAAA-MM-DDTHH:mm:ss`. Se houver offset, a API converte para Fortaleza antes de comparar e salvar. As respostas usam o horário civil. O início precisa ser futuro, e o período precisa caber em um turno.

- **Eventos diurnos** duram de duas a três horas e ocorrem das 8h às 12h ou das 13h30 às 18h.
- **Evento noturno** dura de duas a três horas e ocorre das 18h às 21h.
- **Visitas mediadas** duram uma hora e ocorrem nos turnos diurnos.

O frontend pode consultar novamente a disponibilidade antes de enviar o pedido. Se outro pedido ocupar o intervalo até a gravação, a API responde `409`.

### Eventos e propostas

O fluxo de eventos reúne a proposta, a reserva e a decisão da equipe. Esse vínculo permite planejar o uso de cada espaço e divulgar apenas atividades confirmadas.

| ID | Espaço | Capacidade cadastrada |
| --- | --- | --- |
| 1 | Auditório | 30 |
| 2 | Quintal | 1.000 |
| 3 | Salas Expositivas (legado) | — |
| 4 | Varanda | 40 |
| 5 | Evento noturno | — |
| 6 | Sala 1 | — |
| 7 | Sala 2 | — |
| 9 | Lateral | 100 |

Os IDs são compartilhados com o frontend e persistidos nas reservas. Uma reserva no espaço legado 3 também ocupa Sala 1 e Sala 2, de IDs 6 e 7. As duas salas têm agendas independentes entre si.

Em solicitações públicas, a API usa a capacidade cadastrada do espaço como público estimado. Quando o espaço não tem capacidade cadastrada, o público estimado é de 50 pessoas. Eventos cadastrados pela equipe usam o valor informado.

| Rota | Acesso | Uso |
| --- | --- | --- |
| `GET /eventos/` | Público ou Bearer | Sem sessão, retorna programação pública. Com token, lista os registros completos para a gestão. |
| `GET /eventos/aceitos` | Público | Carrega a programação confirmada. |
| `GET /eventos/pendentes` | Bearer | Carrega a fila de análise por data e ID. |
| `GET /eventos/ordenados` | Bearer | Carrega todos os registros por data de início, com desempate por ID. |
| `POST /eventos/` | Público ou Bearer | Recebe uma proposta pública pendente ou cadastra um evento aceito com sessão. |
| `PUT /eventos/{id}` | Bearer | Atualiza dados e status com o contrato `EventoUpdate`. Uma alteração para `negado` exige `motivo_recusa`. |
| `PATCH /eventos/{id}/status` | Bearer | Registra a decisão com `{"status":"aceito"}`, `negado` ou `cancelado`. Para negar, informe `motivo_recusa` (até 1.000 caracteres), que será incluído no e-mail. |
| `GET /eventos/{id}/proposta` | Administrador | Baixa o PDF privado para análise. |
| `DELETE /eventos/{id}` | Bearer | Exclui o registro e retorna `204`. Use o status `cancelado` para preservar o histórico. |

As listagens retornam `{"eventos":[...]}`. A versão pública expõe título, descrição, classificação indicativa, espaço, status, início e fim, além dos identificadores. Cada ocorrência de uma série tem um `ocorrencia_id` próprio para usar como chave no calendário. Use o `id` do evento para operações de gestão na série.

Para criar, envie `titulo`, `descricao`, `espaco_id`, `data_inicio` e `data_fim` em JSON. Contato, classificação, estimativa de público e link complementar podem acompanhar a solicitação. O status inicial é definido pela sessão. O registro indica `origem` como `solicitacao_publica` ou `administrativo` quando identificável. Os campos `segmentos` e `pautas` aceitam listas, e `segmento` e `pauta` preservam a compatibilidade com clientes anteriores. Para mudar apenas o status, use o PATCH. O PUT recebe os campos obrigatórios da proposta e assume `pendente` se o status for omitido.

Para anexar a proposta, use `multipart/form-data` com o JSON como texto no campo `dados` e o PDF no campo `arquivo`. O backend verifica o tipo e o cabeçalho do PDF e limita o conteúdo a 3 MiB (3.145.728 bytes). O arquivo fica em `storage/private/` e seu ID aparece nas respostas completas. Mantenha esse diretório fora dos arquivos servidos pelo frontend.

Para uma série, envie `periodicidade` igual a `Semanal` ou `Mensal` e `data_fim_recorrencia` como `AAAA-MM-DD`, inclusive. A primeira ocorrência define o horário e a duração das demais. A repetição semanal usa o mesmo dia da semana. A mensal usa o mesmo dia do mês ou o último dia de meses mais curtos. O pedido pendente ocupa a primeira data enquanto a equipe analisa a proposta. Na confirmação, a API verifica a série completa. Estados `negado` e `cancelado` liberam os horários.

### Visitas mediadas

O fluxo de visitas permite à equipe reservar tempo de mediação e preparar o atendimento com antecedência. A solicitação registra o tamanho do grupo, os contatos e, quando aplicável, informações para planejar a acessibilidade.

| Rota | Acesso | Uso |
| --- | --- | --- |
| `GET /visitas/` e `GET /visitas/ordenadas` | Bearer | Carregam as visitas completas para a gestão. |
| `GET /visitas/pendentes` | Bearer | Carrega a fila de análise. |
| `GET /visitas/aceitas` | Público | Exibe ID, status e período das visitas aprovadas. |
| `POST /visitas/` | Público ou Bearer | Cria uma visita `pendente`. Um token com o papel de administrador cria a visita como `aprovada`. |
| `PATCH /visitas/{id}/horario` | Administrador | Remarca uma visita pendente ou aprovada com novos `data_inicio` e `data_fim`. |
| `PATCH /visitas/{id}/status` | Administrador | Aprova, nega ou cancela. |
| `DELETE /visitas/{id}` | Administrador | Mantém a operação antiga de cancelamento, preserva o registro e retorna `204`. |

As consultas retornam `{"visitas":[...]}`. No POST, envie `nome_responsavel`, `email`, `telefone`, `quantidade_pessoas`, `data_inicio` e `data_fim`. Campos opcionais incluem dados da instituição, composição do grupo e observações. Quando `possui_pcd` for verdadeiro, informe `quantidade_pcd` maior que zero. Use o status retornado para informar ao solicitante se o pedido aguarda análise ou foi aprovado.

Uma visita pendente pode mudar para `aprovada`, `negada` ou `cancelada`. Uma visita aprovada pode ser cancelada. Negativa e cancelamento liberam o horário e mantêm o registro. A remarcação revalida expediente, duração e conflitos.

### Exposições e formulário de visita

A vitrine ajuda o visitante a decidir o que conhecer. O editor permite à equipe publicar ou pausar exposições sem alterar o site. O formulário configurável permite ajustar as perguntas usadas no planejamento das visitas enquanto o contrato de agendamento continua estável.

| Rota | Acesso | Uso |
| --- | --- | --- |
| `GET /exposicoes/` | Público | Retorna `{"exposicoes":[...]}` com conteúdo ativo em ordem de sala. |
| `GET /exposicoes/administracao` | Administrador | Retorna salas e exposições, incluindo as pausadas. |
| `PUT /exposicoes/{sala_id}` | Administrador | Cria ou edita o conteúdo e pode atualizar a publicação na mesma operação. |
| `PUT /exposicoes/{sala_id}/status` | Administrador | Recebe `{"pausada":true}` para pausar ou `false` para reativar. |
| `GET /visitas/formulario` | Público | Obtém a lista publicada de perguntas na ordem de exibição. |
| `PUT /visitas/formulario` | Administrador | Substitui a configuração publicada e retorna a versão salva. |

O editor usa os IDs `1 = Sala expositiva 1`, `2 = Sala expositiva 2` e `4 = Varanda`. Cada sala tem uma exposição. Envie `nome` e, opcionalmente, `descricao`, `classificacao` e `pausada`. O primeiro PUT publica por padrão. Se `pausada` for omitido em uma edição, conserva-se o status atual. Sala desconhecida ou mudança de status em sala vazia retorna `404`.

A configuração usa `{"campos":[...]}`. Cada pergunta tem `id` único e `titulo`, com `dica`, `opcoes` e flags `opcional`, `complementar`, `multipla`, `outro` e `email` opcionais. Com opções, renderize seleção simples ou múltipla de acordo com as flags. Sem opções, renderize texto. Antes do primeiro salvamento, a API entrega as perguntas padrão. `{"campos":[]}` publica uma configuração vazia. Na integração, mapeie as respostas para `VisitaCreate` e preserve na tela os dados exigidos pelo POST. O frontend atual envia respostas sem campo próprio para `observacoes`, respeitando o limite de mil caracteres.

### Relatórios em PDF

A equipe pode exportar um recorte da agenda para acompanhar procura, horários e público previsto. O PDF conta status separadamente e usa agendamentos confirmados nos gráficos de distribuição e nos indicadores de público. Nos eventos, contabiliza ocorrências pela data em que começam, apresenta pautas e ranqueia até cinco ocorrências pelo público estimado. Nas visitas, inclui pessoas previstas, grupos com pessoas com deficiência e natureza da instituição.

Faça `GET /relatorios/agendamentos` com papel de administrador. Envie `tipo` igual a `eventos`, `visitas` ou `ambos` e as datas obrigatórias `data_inicio` e `data_fim` no formato `AAAA-MM-DD`. O período inclui os dois dias no fuso de Fortaleza. O filtro opcional `status` aceita `todos`, `aceito`, `pendente`, `negado` e `cancelado`. Para visitas, `aceito`, `negado` e `cancelado` correspondem a `aprovada`, `negada` e `cancelada`.

A resposta usa `application/pdf` e sugere um nome em `Content-Disposition`. Um período sem dados também retorna PDF. No navegador, leia o corpo como `Blob` para abrir ou salvar o arquivo. Aplique o mesmo tratamento binário ao baixar propostas.

### Notificações por e-mail

O serviço avisa o responsável quando a equipe aprova, altera, nega ou cancela uma solicitação, para que ele possa se organizar sem consultar o painel. A tarefa é agendada depois da gravação e usa SMTP com STARTTLS. A criação pública pendente fica disponível para análise no painel.

Em desenvolvimento, configure uma conta SMTP de teste para verificar o envio. Falta de configuração, de destinatário no evento ou falha do SMTP aparece nos logs. A alteração na agenda permanece gravada mesmo quando o envio falha. O processamento roda como tarefa em segundo plano do próprio processo da API.

## Manutenção do backend

| Local | Responsabilidade |
| --- | --- |
| `app/main.py` | Monta a API, aplica CORS e prepara o banco antes de atender requisições. |
| `app/config/` | Carrega parâmetros do ambiente, fornece uma sessão de banco por requisição e prepara tabelas e ajustes de compatibilidade. |
| `app/constants/` | Centraliza identificadores, catálogos e horários usados em mais de uma funcionalidade. |
| `app/controllers/` | Coordena os contratos HTTP e declara as dependências de autenticação e de banco. |
| `app/schemas/` | Valida entradas e delimita respostas. Schemas públicos restringem os dados divulgados em calendários. |
| `app/services/` | Aplica regras de agenda, recorrência, publicação, autenticação, relatório e notificação. As dependências de autorização ficam em `app/services/auth.py`. |
| `app/models/` | Define as entidades persistidas e as restrições de integridade do banco. |
| `docker/keycloak/` | Fornece a configuração de realm para inicializar o ambiente local. |
| `storage/private/` | Guarda os PDFs de propostas. Ao migrar uma instalação, preserve o volume de dados e o diretório privado com o caminho esperado pelo backend. |
| `tests/` | Exercita contratos e regras com SQLite em memória, relógio fixo e integrações externas simuladas. |

O fluxo de uma requisição passa pelo controller, pela validação de entrada e pelas dependências, segue para o serviço e o modelo quando há persistência e retorna pelo contrato de saída. Essa divisão permite alterar regras de negócio em um ponto compartilhado por formulário, calendário e painel.

Use `uv` para instalar as dependências de desenvolvimento e executar os testes.

```bash
uv sync
.venv/bin/python -m pytest -q
```

A suíte local usa SQLite. A inicialização e os bloqueios transacionais específicos do PostgreSQL podem ser conferidos no ambiente integrado. O [documento original de requisitos](Documentação/Requisitos%20-%20Sistema%20de%20Agendamento%20Casa%20de%20Saberes.pdf) dá o contexto do projeto. Para os contratos em execução, consulte `/openapi.json` e os schemas correspondentes em `app/schemas/`.
