# BuscaPet API — Backend

API REST do aplicativo **BuscaPet** (adoption, lost & found de animais), construída com **FastAPI + SQLAlchemy + Alembic + SQLite**.

Este documento registra o **diagnóstico completo** do projeto e a **justificativa de cada correção/implementação** realizada, organizada por área: erros de lógica, privacidade (LGPD), acessibilidade, novas funcionalidades e infraestrutura.

---

## Sumário

1. [Como rodar o projeto](#como-rodar-o-projeto)
2. [Fase 1 — Erros de lógica corrigidos](#fase-1--erros-de-lógica-corrigidos)
3. [Fase 2 — Evolução do banco de dados](#fase-2--evolução-do-banco-de-dados)
4. [Fase 3 — Privacidade e LGPD](#fase-3--privacidade-e-lgpd)
5. [Fase 4 — Interações e notificações (novo canal de contato)](#fase-4--interações-e-notificações-novo-canal-de-contato)
6. [Categorias — carrossel de espécies](#categorias--carrossel-de-espécies)
7. [Fase 5 — Acessibilidade](#fase-5--acessibilidade)
8. [Fase 6 — Infraestrutura e qualidade](#fase-6--infraestrutura-e-qualidade)
9. [Mudanças de contrato (breaking changes) para o front](#mudanças-de-contrato-breaking-changes-para-o-front)
10. [Referência de endpoints](#referência-de-endpoints)
11. [Pendências / próximos passos](#pendências--próximos-passos)

---

## Como rodar o projeto

```bash
# 1. Criar/ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate          # Windows

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Configurar variáveis de ambiente
copy .env.example .env          # e preencha a SECRET_KEY

# 4. Criar o schema do banco
alembic upgrade head

# 5. Criar o usuário administrador (interativo, senha oculta)
python create_admin.py --name "Admin" --email admin@buscapet.com

# 6. Subir a API
uvicorn main:app --reload
```

A documentação interativa (OpenAPI/Swagger) fica em `http://127.0.0.1:8000/docs`.

### Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | — (**obrigatória**) | Chave de assinatura dos tokens JWT |
| `ALGORITHM` | `HS256` | Algoritmo JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validade do access token |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Validade do refresh token |
| `DATABASE_URL` | `sqlite:///./buscapet.db` | URL SQLAlchemy do banco |
| `CORS_ORIGINS` | `*` | Origens liberadas, separadas por vírgula |
| `AUTH_RATE_LIMIT` | `10/minute` | Limite de chamadas das rotas de autenticação |

---

## Fase 1 — Erros de lógica corrigidos

### 1.1 — `GET /auth/refresh` gerava token inválido

- **Antes:** a rota recebia o objeto `User` (retorno do `verify_access_token`) e o passava direto para `create_access_token(user_id)`. O claim `sub` recebia `str(<objeto User>)`, ex.: `"<models.User object at 0x...>"`. Na próxima requisição, `int(sub)` lançava `ValueError` não tratado → **500**.
- **Correção:** usa `user.id`; além disso `int()` agora é protegido e devolve `401` em vez de estourar.
- **Justificativa:** o refresh token é o mecanismo que mantém o usuário logado com segurança; um token renovado inutilizável força re-login constante ou induz o front a guardar credenciais por mais tempo do que o necessário — dois problemas de usabilidade e segurança ao mesmo tempo.

### 1.2 — Access token e refresh token eram intercambiáveis

- **Antes:** ambos tinham exatamente as mesmas claims (`sub`, `exp`); bastava mudar a duração. Um refresh token de 7 dias funcionava como access token em **todas** as rotas.
- **Correção:** claim `type` (`"access"` / `"refresh"`) incluída e validada no decode; `verify_access_token` só aceita `type=access`, e a rota de refresh só aceita `type=refresh`.
- **Justificativa:** a distinção é a base do modelo de tokens de curta duração. Sem ela, um token roubado do armazenamento de longa duração dá acesso total por 7 dias, anulando o benefício do access token de 60 minutos.

### 1.3 — `POST /pets` criava o anúncio e devolvia erro 500

- **Antes:** a rota declarava `response_model=PetRead`, mas retornava `{"message", "pet", "id"}`. O Pydantic rejeitava o retorno (`ResponseValidationError`) **depois** do `commit()` — o anúncio era gravado e o cliente recebia 500, sem saber se a operação havia ocorrido.
- **Correção:** a rota retorna o próprio anúncio criado (com `201 Created`).
- **Justificativa:** consistência entre declaração e resposta é o que permite ao front confiar na API. Um 500 pós-commit corrompe o fluxo de criação: o usuário reenvia o formulário e gera duplicidades.

### 1.4 — Registro público aceitava `admin: true` (escalação de privilégio)

- **Antes:** `UserSchema` (usado em `POST /auth/register`) expunha o campo `admin`. Qualquer pessoa podia se cadastrar como administradora e acessar a listagem de todos os usuários com e-mails.
- **Correção:** o campo `admin` foi removido do schema de registro; administradores passam a existir apenas via script `create_admin.py` (operação local, pelo dono do sistema).
- **Justificativa:** é a vulnerabilidade mais grave do projeto. Um anúncio de adoção é público por natureza; se qualquer visitante virar admin, todos os dados pessoais da base ficam expostos — violação direta da LGPD (art. 12, segurança e prevenção).

### 1.5 — Código de status incorreto nas falhas de autenticação

- **Antes:** login/login-form com credencial inválida retornavam `400 Bad Request`.
- **Correção:** `401 Unauthorized`.
- **Justificativa:** `401` é o código semanticamente correto para credenciais inválidas e é o que bibliotecas cliente (interceptadores de token, por exemplo) usam para disparar o fluxo de renovação de sessão. Com `400`, o front não consegue distinguir "credencial errada" de "payload malformado".

### 1.6 — Credencial JWT fixada no código (`tests.py`)

- **Antes:** um token assinado e válido até ~2027 estava escrito no arquivo `tests.py`.
- **Correção:** arquivo removido e substituído por suíte pytest com login dinâmico; `SECRET_KEY` do `.env` foi rotacionada.
- **Justificativa:** token versionado em código é credencial vazada — quem obtiver o repositório herda acesso válido por meses. A rotação da `SECRET_KEY` invalida tudo que foi assinado antes.

### 1.7 — `PUT /users/me` aceitava `dict` cru

- **Antes:** sem schema de validação; troca de e-mail sem checar unicidade (`IntegrityError` → 500); sem confirmação de senha; `avatar_url` não era atualizável.
- **Correção:** novo `UserUpdateSchema` com validação por campo; e-mail/senha só mudam mediante **senha atual confirmada**; unicidade checada antes do commit; `avatar_url` suportado.
- **Justificativa:** atualização de conta é a operação que mais toca dados pessoais. Exigir a senha atual para mudar e-mail/senha impede que uma sessão sequestrada troque a identidade do usuário — controle canônico de segurança de conta (LGPD art. 46, segurança).

### 1.8 — Duplicações e inconsistências de código

- `PetStatusUpdate` definido duas vezes (`schemas.py` e `pets_routes.py`); import de config duplicado em `auth_routes.py`; variável `user_id` recebendo um `User` em `users_routes.py`.
- **Justificativa:** duplicação de enum é fonte de divergência silenciosa — uma cópia evolui e a outra não, e a validação passa a diferir entre rotas. Código limpo é requisito de manutenibilidade, não estética.

---

## Fase 2 — Evolução do banco de dados

> Ambiente de desenvolvimento: o histórico de migração foi refeito em uma migração inicial única (`alembic upgrade head` recria o banco do zero).

### 2.1 — Remoção do `unique` de `users.name` e `pets.name`

- **Antes:** dois usuários chamados "Maria" ou dois pets chamados "Rex" causavam `IntegrityError` → 500 (o registro só validava e-mail).
- **Justificativa:** nomes próprios **não são identificadores**. A restrição impedia cadastros legítimos e empurrava o usuário a inventar nomes falsos para conseguir se registrar — exatamente o dado que precisamos que seja verdadeiro. O identificador único continua sendo o e-mail (usuário) e o `id` (anúncio).

### 2.2 — Enum de status ganhou o valor `resolved`

- **Antes:** o schema aceitava `resolved` para anúncios de perdido/achado, mas a coluna no banco só permitia `available/adopted/lost/found`. O `PATCH /pets/{id}/status` com `resolved` violava o `CHECK` → 500.
- **Justificativa:** schema e banco precisam descrever o mesmo domínio. "Resolvido" é o desfecho natural de um anúncio de pet perdido/achado; sem ele, esses anúncios ficavam presos em `available` para sempre, poluindo a listagem pública.

### 2.3 — Chaves estrangeiras com `ON DELETE CASCADE`

- **Antes:** FKs sem ação definida. Excluir a própria conta (`DELETE /users/me`) com quaisquer anúncios, comentários, curtidas, notificações ou moments lançava `IntegrityError` → 500. O direito de eliminação da LGPD era tecnicamente impossível de exercer.
- **Correção:** `ondelete="CASCADE"` em `interactions`, `notifications`, `moments` e `pets.user_id`; `cascade="all, delete-orphan"` nos relacionamentos do ORM; e `PRAGMA foreign_keys=ON` ativado por conexão (o SQLite **não** impõe FKs por padrão).
- **Justificativa:** LGPD **art. 18, VI** — direito à eliminação dos dados. A exclusão precisa ser completa e atômica: dados órfãos ou falha parcial seriam piores do que não oferecer o endpoint.

### 2.4 — Engine e timestamps

- `models.py` agora usa `config.DATABASE_URL` (estava hardcoded, ignorando o `.env` — inclusive com um *typo* no default: `buscape.db`); `alembic/env.py` de fato lê a variável (o comentário dizia que lia, mas não lia).
- Todos os `created_at` passam a ser gerados em **UTC**.
- **Justificativa:** configuração centralizada elimina divergência entre app, migrações e testes. UTC evita ambiguidade de auditoria: "criado às 20:00" sem fuso não permite reconstruir a ordem real dos eventos — e logs/registros com hora local quebram quando o servidor muda de fuso ou de horário de verão.

### 2.5 — Nova coluna `users.token_version`

- **Justificativa:** permite invalidar **todos** os tokens emitidos quando a senha muda (ver Fase 3.5). É a alternativa simples e robusta a blacklist de tokens, adequada ao porte do projeto.

### 2.6 — Fotos passam a ser objetos `{url, alt_text}`

- `Pet.photos` (JSON) e nova coluna `moments.alt_text` — justificativa detalhada na [Fase 5](#fase-5--acessibilidade).

---

## Fase 3 — Privacidade e LGPD

Mapa das implementações aos princípios/artigos da Lei nº 13.709/2018:

| Implementação | Fundamento LGPD |
|---|---|
| Contato do anunciante removido das rotas públicas | Art. 6º, III — **necessidade**: expor só o necessário para a finalidade |
| Comunicação via comentários + notificação in-app | Art. 6º, VII — **prevenção**: não publicar dado de contato que pode ser coletado em massa |
| Contato visível apenas a ADMIN (e ao próprio dono, em `/pets/me`) | Art. 46 — segurança; mediação de acesso a dados pessoais |
| `GET /users/me/export` — exportação de todos os dados | Art. 18, II — direito de **acesso aos dados**; art. 18, III — portabilidade |
| `DELETE /users/me` funcional com exclusão em cascata | Art. 18, VI — direito de **eliminação** |
| `forgot-password` responde sempre 200 genérico | Art. 6º, X — evitar **enumeração** de quais e-mails estão cadastrados |
| Rate limiting nas rotas de auth | Art. 47 — proteção contra acesso não autorizado (brute force/scrapping) |
| Política de senha + `EmailStr` | Art. 46 — medidas de segurança proporcionais |
| Troca de senha invalida tokens (`token_version`) | Art. 46 — contenção após comprometimento de credencial |
| `SECRET_KEY` obrigatória no startup (fail-fast) | Art. 46 — a app não pode subir silenciosamente assinando tokens com chave nula |

### 3.1 — Contato do anunciante não é mais público

- **Antes:** `GET /pets` e `GET /pets/{pet_id}` (sem login) devolviam o campo `contact` — telefone/e-mail de terceiros em texto livre, paginável de milhão em milhão por um scraper.
- **Agora:** `contact` só aparece: para **ADMIN** (`GET /pets/{pet_id}/contact`) e para o **próprio dono** (`GET /pets/me`). A comunidade se comunica por **comentários** que geram notificação no app (Fase 4).
- **Justificativa:** o anúncio precisa ser público; o **dado de contato** não. Isso reduz drasticamente a superfície de coleta em massa de dados pessoais e ainda protege o anunciante de spam e de contato fora do contexto do app.

### 3.2 — Recuperação de senha sem enumeração

- **Antes:** `404` quando o e-mail não existia (confirmava cadastros) e o e-mail vinha como **query parameter** (vaza em logs de servidor/proxy).
- **Agora:** e-mail no body (`ForgotPasswordSchema`), resposta **sempre** 200 com mensagem genérica.
- **Justificativa:** a resposta uniforme nega ao atacante o sinal "este e-mail existe", que é o que viabiliza phishing direcionado e credential stuffing.

### 3.3 — Rate limiting em `/auth/*`

- `10/minute` (configurável) em register, login, login-form e forgot-password, por IP.
- **Justificativa:** credenciais sem limite de tentativa são quebráveis por força bruta; é a barreira mínima esperada em qualquer endpoint de autenticação.

### 3.4 — Validação de entrada reforçada

- `EmailStr` em todos os e-mails (sintaxe validada de verdade); senha com mínimo de 8 caracteres e exigência de letra + número; limite de tamanho nos campos de texto.
- **Justificativa:** além da segurança, é qualidade de dado: a base deixa de aceitar "e-mails" sem @ e senhas de 1 caractere, que contaminam qualquer análise ou comunicação futura.

### 3.5 — Troca de senha invalida sessões antigas

- Claim `ver` (versão do token) comparada com `users.token_version`; ao trocar a senha o contador incrementa.
- **Justificativa:** sem isso, tokens de até 7 dias continuam válidos após a troca de senha — o usuário troca a senha justamente porque desconfia de vazamento, e a medida precisaria surtir efeito imediato.

### 3.6 — Exportação de dados do titular

- `GET /users/me/export` devolve perfil, anúncios, comentários, curtidas, notificações e moments em JSON.
- **Justificativa:** art. 18, II e III. É o direito de titular mais fácil de implementar numa API e o mais cobrado em auditorias.

---

## Fase 4 — Interações e notificações (novo canal de contato)

A decisão de produto adotada: **o contato entre adotante/anunciante acontece por comentários no anúncio**, com notificação in-app — não por telefone/e-mail expostos.

### Endpoints

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/pets/{pet_id}/comments` | Cria comentário (autenticado) e **notifica o autor do anúncio** |
| `GET` | `/pets/{pet_id}/comments` | Lista comentários (público, paginado, com nome do autor) |
| `DELETE` | `/pets/{pet_id}/comments/{comment_id}` | Remove (autor do comentário ou admin) |
| `POST` | `/pets/{pet_id}/like` | Curtir/descurtir (toggle); notifica o autor do anúncio |
| `GET` | `/users/me/notifications` | Notificações do usuário logado + contador de não lidas |
| `PATCH` | `/users/me/notifications/{id}/read` | Marca uma notificação como lida |
| `PATCH` | `/users/me/notifications/read-all` | Marca todas como lidas |

### Decisões de design

- **Auto-interação não notifica:** o autor não recebe notificação do próprio comentário/curtida no próprio anúncio.
- **Like é toggle** (`POST` repetido descurte) — evita endpoint de delete extra e UI de coração duplicada.
- **Mensagem da notificação inclui o nome do autor** (`"Maria comentou no anúncio do Rex"`) — suficiente para o usuário decidir abrir o app, sem expor conteúdo no push.

**Justificativa:** o modelo `Interaction` e `Notification` já existia no banco, mas as rotas eram stubs que retornavam `[]`. Sem esse fluxo, a decisão de privacidade da Fase 3 (esconder o contato) deixaria os anúncios sem canal de contato — as duas fases se completam.

---

## Categorias — carrossel de espécies

O carrossel da tela inicial representa as espécies mais comuns — **cães, gatos, pássaros e outros** — e, ao tocar em um avatar, a tela inicial passa a exibir apenas os anúncios daquela espécie.

### Decisão de modelagem (Opção B — sem tabela)

A tabela `categories` foi **removida** do banco. O carrossel é **derivado diretamente do enum `Pet.species`** (`dog`, `cat`, `bird`, `other`) na rota `GET /categories`.

**Justificativa:** a categoria e a espécie eram o mesmo domínio em dois lugares — a tabela era uma denormalização que podia divergir (`filter_key` era texto livre, aceitava `"cachorro"` ou `"dog "`). Derivando o carrossel do enum, **carrossel e filtro compartilham o mesmo domínio e nunca divergem**; a validação do filtro continua garantida pelo enum (espécie inválida → 422, e não lista vazia).

### Contrato

`GET /categories` (público, sem paginação — lista curta e fixa):

```json
[
  {"key": "dog",   "label": "Cães",     "icon": "🐶", "available_count": 3},
  {"key": "cat",   "label": "Gatos",    "icon": "🐱", "available_count": 1},
  {"key": "bird",  "label": "Pássaros", "icon": "🐦", "available_count": 0},
  {"key": "other", "label": "Outros",   "icon": "🐾", "available_count": 2}
]
```

- `key` — valor a enviar em `GET /pets?species={key}` (que já existe, é público e paginado);
- `label` — rótulo em pt-BR; use como **nome acessível** do item do carrossel (o avatar/ícone é decorativo);
- `icon` — emoji padrão; o app pode mapear `key` para o próprio asset de avatar;
- `available_count` — anúncios com status `available` daquela espécie (o mesmo conjunto que a listagem filtrada exibirá).

**Fluxo:** toque no avatar de "Gatos" → `GET /pets?species=cat` → a tela inicial exibe somente anúncios de gatos disponíveis.

Se um dia as categorias precisarem deixar de ser espécies (ex.: "adoção urgente"), a tabela volta como camada de navegação — mas enquanto categoria = espécie, o enum basta.

---

## Fase 5 — Acessibilidade

Para uma API backend, acessibilidade significa **documentação navegável, erros consistentes e dados que permitem interfaces acessíveis** no front.

### 5.1 — Metadados OpenAPI completos

- Tags com descrição, `summary`/`description` em todas as rotas, exemplos de request/response e erros documentados (`401/403/404`).
- **Justificativa:** o Swagger UI é a interface de referência da API. Sem descrições, a navegação por leitores de tela é uma lista de "PUT /pets/{pet_id}" sem contexto. Descrições em pt-BR e exemplos explícitos tornam a documentação utilizável por pessoas com deficiência visual — e por todo o resto do time.

### 5.2 — Texto alternativo nas fotos (`alt_text`)

- `Pet.photos` vira lista de `{url, alt_text}`; `Moment` ganha coluna `alt_text`.
- **Justificativa:** é a contribuição de acessibilidade mais concreta que um backend pode dar: **um leitor de tela não descreve uma foto de pet**. Sem `alt_text` no modelo, nenhum esforço de front-end resolve — o dado não existe. Um anúncio de adoção cuja foto não tem descrição é inacessível para o público exato que mais se beneficia de adoção assistida.

### 5.3 — Erros padronizados (RFC 7807, `application/problem+json`)

- Todo erro (HTTP e validação) retorna `{"type", "title", "status", "detail", "instance"}` — e o campo `detail` original é preservado para compatibilidade.
- **Justificativa:** mensagens soltas em formatos diferentes obrigam cada tela a adivinhar onde está o texto do erro; com RFC 7807, o front anuncia `title`/`detail` de forma uniforme para tecnologias assistivas.

### 5.4 — CORS liberado de forma controlada

- `CORSMiddleware` com origens vindas de `CORS_ORIGINS`.
- **Justificativa:** sem CORS, um eventual front web (inclusive ferramentas de teste acessíveis) não consegue consumir a API; liberar por variável de ambiente evita o `*` permanente em produção.

### 5.5 — Paginação + ordenação estável

- Todas as listas paginadas (`page`, `size`) com metadados (`total`, `page`, `size`) e ordenação determinística (`created_at DESC, id DESC`).
- **Justificativa:** paginação limita volume por resposta (performance em mobile) e **controle sobre coleta em massa** (privacidade); a ordenação estável garante que itens não "pullem" de posição entre páginas — o que desorienta qualquer usuário, e confunde profundamente usuários de leitores de tela.

---

## Fase 6 — Infraestrutura e qualidade

| Item | Justificativa |
|---|---|
| `requirements.txt` | Sem manifesto, o ambiente não é reproduzível — ninguém consegue subir o projeto do zero. |
| `.env.example` | Documenta as variáveis exigidas sem versionar segredos. |
| `SECRET_KEY` rotacionada | Invalida tokens assinados antes da correção (o token exposto em `tests.py` era válido até ~2027). |
| `create_admin.py` | Único caminho legítimo para criar administrador (o campo foi removido do registro público). |
| Suíte pytest (`tests/`) | Substitui o script `tests.py`: login dinâmico, banco de teste isolado, cobertura dos fluxos críticos (auth, refresh, pets, comentário→notificação, exclusão de conta, privacidade do contato). Permite refatorar sem medo. |
| Rate limit e limites de página configuráveis por env | Ajustar produção sem alterar código. |

---

## Mudanças de contrato (breaking changes) para o front

1. **`GET /pets`, `GET /pets/{pet_id}`, `GET /pets/{pet_id}/comments`** agora retornam **objeto paginado** (`{"items": [...], "page", "size", "total"}`) em vez de array.
2. **`POST /pets`** retorna `201` com o objeto do anúncio (antes `200` com mensagem).
3. **`PUT /pets/{pet_id}`** e **`PATCH /pets/{id}/status`** retornam o objeto do anúncio; o status agora vai no **body** (`{"status": "adopted"}`), não em query param.
4. **Campo `contact` removido** das respostas públicas de pet (ver `GET /pets/me` e `GET /pets/{pet_id}/contact`).
5. **`photos`** é lista de objetos `{url, alt_text}` (antes: lista de strings).
6. **`POST /forgot-password`**: e-mail no body; resposta sempre `200` (antes `404` quando inexistente).
7. **Erros** seguem RFC 7807 (`title`, `detail`, `status`, `instance`) — o campo `detail` continua presente.
8. **Login/refresh com credencial inválida** retorna `401` (antes `400`).
9. **`admin` não é mais aceito** no registro.
10. **`PUT /users/me`** exige `current_password` quando o body altera `email` ou `password`.

---

## Referência de endpoints

### Auth (`/auth`)
| Método | Rota | Acesso |
|---|---|---|
| `POST` | `/auth/register` | Público (rate-limited) |
| `POST` | `/auth/login` | Público (rate-limited) — access + refresh |
| `POST` | `/auth/login-form` | Público (rate-limited) — fluxo OAuth2 do Swagger |
| `GET` | `/auth/refresh` | Refresh token (claim `type=refresh`) |
| `POST` | `/auth/logout` | Autenticado |
| `POST` | `/auth/forgot-password` | Público — resposta genérica |

### Users (`/users`)
| Método | Rota | Acesso |
|---|---|---|
| `GET` | `/users` | Admin |
| `GET` | `/users/{user_id}` | Admin |
| `GET` | `/users/me` | Autenticado |
| `PUT` | `/users/me` | Autenticado (senha atual p/ e-mail/senha) |
| `DELETE` | `/users/me` | Autenticado — exclusão em cascata |
| `GET` | `/users/me/export` | Autenticado — exportação LGPD |

### Pets (`/pets`)
| Método | Rota | Acesso |
|---|---|---|
| `GET` | `/pets` | Público — paginado, filtros `type`, `species`, `city` |
| `GET` | `/pets/{pet_id}` | Público |
| `GET` | `/pets/me` | Autenticado — meus anúncios (com contato) |
| `POST` | `/pets` | Autenticado |
| `PUT` | `/pets/{pet_id}` | Autor ou admin |
| `PATCH` | `/pets/{pet_id}/status` | Autor ou admin — body `{"status": ...}` |
| `DELETE` | `/pets/{pet_id}` | Autor ou admin |
| `GET` | `/pets/{pet_id}/contact` | Admin |

### Interações / Notificações
Ver [Fase 4](#fase-4--interações-e-notificações-novo-canal-de-contato).

### Categories (`/categories`)
| Método | Rota | Acesso |
|---|---|---|
| `GET` | `/categories` | Público — carrossel de espécies com `available_count` (ver [Categorias](#categorias--carrossel-de-espécies)) |

### Stubs (a implementar)
`/articles` e `/moments` — ver Pendências. As antigas rotas stub `/interactions` e `/notifications` foram substituídas pelas implementações da Fase 4 (comentários, curtidas e notificações); a tabela `categories` foi removida em favor do carrossel derivado do enum de espécies.

---

## Pendências / próximos passos

- [ ] Implementar `/articles` e `/moments` (models já existem; `moments.alt_text` já preparado)
- [ ] Envio real de e-mail em `forgot-password` (fluxo de redefinição com token de uso único)
- [ ] Upload de imagens (hoje `photos` aceita URLs)
- [ ] Migração para banco relacional gerenciado (PostgreSQL) antes de produção
- [ ] Política de retenção e anonimização de anúncios de contas excluídas (opcional: manter anúncio sem vínculo)
- [ ] Deploy com `CORS_ORIGINS` e `SECRET_KEY` específicos de produção
