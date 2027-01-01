# BuscaPet API

**Projeto acadêmico | Trabalho de Conclusão de Curso (TCC)**  
**Curso:** Curso Superior de Tecnologia em Análise e Desenvolvimento de Sistemas  
**Instituição:** Faculdade Anasps  
**Desenvolvedor:** Luiz Alberto Freire de Oliveira

## Apresentação

O **BuscaPet** é um projeto de sistema voltado à divulgação de animais disponíveis para adoção e de ocorrências de animais perdidos ou encontrados. A proposta é oferecer um ambiente digital organizado para publicar anúncios, consultar informações e facilitar a interação entre pessoas interessadas em ajudar animais.

Este repositório contém o **backend do BuscaPet**, desenvolvido como parte do Trabalho de Conclusão de Curso do Curso Superior de Tecnologia em Análise e Desenvolvimento de Sistemas da Faculdade Anasps. A aplicação disponibiliza uma **API REST** para gerenciamento dos dados e integração com interfaces clientes.

## Problema e justificativa

A divulgação de animais para adoção, perdidos ou encontrados depende da circulação de informações claras e acessíveis. O BuscaPet propõe reunir esses anúncios em uma estrutura consultável, com filtros por características dos animais e mecanismos de interação entre usuários.

Sob a perspectiva acadêmica, o projeto permite aplicar conhecimentos de desenvolvimento de sistemas, modelagem e persistência de dados, autenticação, construção de APIs, documentação e testes de software.

## Objetivos

### Objetivo geral

Desenvolver uma API REST para dar suporte a uma plataforma de divulgação e acompanhamento de anúncios relacionados à adoção e à localização de animais.

### Objetivos específicos

- Permitir o cadastro e a autenticação de usuários.
- Disponibilizar o cadastro, a consulta, a edição e a exclusão de anúncios de animais.
- Organizar os anúncios por espécie, tipo de publicação e cidade.
- Permitir o acompanhamento da situação dos anúncios.
- Oferecer interações por comentários e curtidas.
- Disponibilizar notificações relacionadas às interações recebidas.
- Estruturar o acesso aos dados por meio de endpoints documentados.
- Aplicar práticas de organização de código, validação de dados e testes automatizados.

## Público-alvo

O sistema é direcionado a pessoas interessadas em adotar animais, divulgar animais disponíveis para adoção ou compartilhar informações sobre animais perdidos e encontrados.

## Funcionalidades implementadas

### 1. Cadastro e autenticação

- Cadastro de usuários.
- Autenticação por login e emissão de tokens JWT.
- Renovação de sessão por refresh token.
- Encerramento de sessão.
- Consulta, atualização e exclusão da própria conta.
- Exportação dos dados associados à conta.
- Acesso administrativo a funcionalidades específicas de gerenciamento.

### 2. Publicação e gerenciamento de anúncios

- Cadastro de anúncios de animais por usuários autenticados.
- Consulta pública de anúncios e de seus detalhes.
- Listagem dos anúncios publicados pelo próprio usuário.
- Edição e exclusão de anúncios pelos responsáveis autorizados.
- Atualização da situação de um anúncio, incluindo desfechos de adoção ou resolução de casos de animais perdidos e encontrados.
- Associação de fotos aos anúncios por meio de URLs e descrições alternativas.

### 3. Busca e organização

- Consulta paginada de anúncios.
- Filtros por tipo de anúncio, espécie e cidade.
- Categorias por espécie: **cães, gatos, pássaros e outros**.
- Consulta à quantidade de anúncios disponíveis em cada categoria.

### 4. Interações entre usuários

- Publicação e consulta de comentários nos anúncios.
- Exclusão de comentários por usuários autorizados.
- Curtidas e remoção de curtidas em anúncios.
- Notificações internas sobre comentários e curtidas recebidos.
- Consulta de notificações, identificação das não lidas e marcação como lidas.

### 5. Organização do acesso e acessibilidade

- Diferenciação entre recursos públicos, autenticados e administrativos.
- Controle de acesso a dados de conta e informações de contato.
- Validação dos dados enviados à API.
- Suporte a descrições alternativas de imagens, úteis para interfaces acessíveis.
- Documentação interativa das rotas com OpenAPI/Swagger.

### 6. Conteúdo educativo e publicações

- Publicação, edição e remoção de artigos de cuidado animal por administradores.
- Consulta pública aos artigos.
- Publicação de momentos (fotos) pelos usuários, com descrições alternativas, legendas e nome do autor (`author_name`) na leitura.
- Curtidas em momentos, com contagem e indicação de curtida do próprio usuário.
- Edição e remoção de momentos restritas ao autor ou a administradores.

### 7. Upload de imagens e onboarding de perfil

- Envio autenticado de imagens da galeria em `POST /uploads/image` (`multipart/form-data`, campo `file`).
- Validação do formato real por magic bytes (JPG, PNG, GIF, WebP e HEIC), limite padrão de 5 MB e armazenamento no banco de dados (PostgreSQL Neon em produção), sem depender do disco efêmero do Render.
- Entrega pública da imagem em `GET /uploads/{id}`, com `Cache-Control: immutable`.
- Campo `users.onboarding_completed`: começa falso e passa a verdadeiro quando o usuário salva o perfil (`PUT /users/me`), permitindo ao app abrir o perfil apenas no primeiro acesso.

## Tecnologias utilizadas

| Tecnologia | Aplicação no projeto |
|---|---|
| **Python** | Linguagem de programação do backend |
| **FastAPI** | Desenvolvimento dos endpoints da API REST |
| **SQLAlchemy** | Mapeamento objeto-relacional e acesso aos dados |
| **Alembic** | Gerenciamento de migrações do banco de dados |
| **SQLite** | Banco de dados relacional utilizado no desenvolvimento e nos testes |
| **PostgreSQL (Neon)** | Banco de dados relacional gerenciado utilizado em produção |
| **psycopg2** | Driver de conexão da aplicação com o PostgreSQL |
| **Render** | Hospedagem da API em ambiente de produção |
| **JWT** | Autenticação baseada em tokens |
| **Pydantic** | Definição e validação dos dados da API |
| **Pytest** | Execução de testes automatizados |
| **OpenAPI / Swagger UI** | Documentação e exploração interativa dos endpoints |

## Arquitetura da solução

O backend segue uma abordagem baseada em **API REST**, na qual clientes enviam requisições HTTP para acessar os recursos do sistema. O FastAPI disponibiliza as rotas; os esquemas de dados realizam a validação das entradas e saídas; o SQLAlchemy realiza a comunicação com o banco relacional; e o Alembic gerencia a evolução do esquema de dados.

Os recursos principais são organizados em torno de **usuários, animais/anúncios, categorias, comentários, curtidas, notificações, artigos, momentos e imagens enviadas pela galeria**.

## Principais endpoints

| Grupo | Rotas de referência | Finalidade |
|---|---|---|
| Autenticação | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Cadastro e gerenciamento de sessões |
| Usuários | `/users/me`, `/users/me/export` | Consulta, gerenciamento e exportação de dados da conta |
| Anúncios | `/pets`, `/pets/{pet_id}`, `/pets/me` | Publicação, consulta e gerenciamento de anúncios |
| Situação do anúncio | `/pets/{pet_id}/status` | Atualização da situação do animal |
| Comentários | `/pets/{pet_id}/comments` | Interações textuais em anúncios |
| Curtidas | `/pets/{pet_id}/like` | Interação por curtidas |
| Notificações | `/users/me/notifications` | Acompanhamento das interações recebidas |
| Categorias | `/categories` | Listagem de espécies e quantidades disponíveis |
| Artigos | `/articles` | Conteúdo educativo (escrita administrativa, leitura pública) |
| Momentos | `/moments`, `/moments/{moment_id}/like` | Publicações dos usuários (com `author_name`) e curtidas |
| Uploads | `/uploads/image`, `/uploads/{image_id}` | Envio autenticado de imagens e entrega pública com cache |

> A relação completa de métodos, parâmetros, esquemas e respostas pode ser consultada na documentação interativa da API.

## Como executar o projeto localmente

### Pré-requisitos

- Python instalado.
- Git, para clonar o repositório.
- Terminal ou ambiente de desenvolvimento compatível.

### 1. Clonar o repositório

```bash
 git clone https://github.com/lulafreire/buscapet_api.git
 cd buscapet_api
```

### 2. Criar e ativar o ambiente virtual

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\activate
```

**Linux/macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar o ambiente

Crie um arquivo `.env` a partir de `.env.example` e configure as variáveis necessárias, especialmente `SECRET_KEY`.

A variável `DATABASE_URL` aceita tanto SQLite (`sqlite:///./buscapet.db`), para desenvolvimento e testes, quanto PostgreSQL (`postgresql://usuario:senha@host/banco?sslmode=require`), como o banco gerenciado do Neon utilizado em produção.

Para o upload de imagens, opcionalmente defina `PUBLIC_BASE_URL` (ex.: `https://buscapet-api-jrdp.onrender.com`) para montar as URLs públicas retornadas; sem ela, o backend deriva do host/proxy da requisição (forçando HTTPS em domínios `onrender.com`). O limite de tamanho pode ser ajustado em `UPLOAD_MAX_BYTES` (padrão: 5 MB / `5242880`).

### 5. Preparar o banco de dados

```bash
alembic upgrade head
```

### 6. Iniciar a aplicação

```bash
uvicorn main:app --reload
```

A documentação interativa estará disponível em:

**http://127.0.0.1:8000/docs**

Para cadastrar um administrador localmente, o projeto também disponibiliza o script `create_admin.py`.

## Banco de dados e implantação

Em produção, a API é hospedada no **Render** e utiliza um banco **PostgreSQL** gerenciado no **Neon**:

- **Banco de dados:** PostgreSQL do Neon, acessado via `DATABASE_URL` com SSL obrigatório (`sslmode=require`) e driver `psycopg2`. As credenciais ficam apenas em variáveis de ambiente, não sendo versionadas no repositório.
- **Esquema de dados:** criado e evoluído pelas migrações do Alembic, executadas automaticamente no comando de inicialização do serviço (`alembic upgrade head`) antes de subir o servidor Uvicorn.
- **Compatibilidade local:** o código mantém suporte ao SQLite para desenvolvimento e testes automatizados, além do PostgreSQL para produção.
- **Datas e fusos:** os registros de data e hora são armazenados em UTC com fuso horário (`timestamptz` no PostgreSQL).
- **Conexões:** o pool de conexões valida conexões ociosas antes de reutilizá-las, acomodando a suspensão automática do compute do Neon e a hibernação do plano gratuito do Render.
- **Imagens:** as fotos enviadas pela galeria são armazenadas na tabela `images` do próprio banco (Neon em produção), criada pela migração `c7b2f4a91d3e`, e servidas por `GET /uploads/{id}`. O disco local do Render não é usado.

A documentação interativa da API em produção está disponível em:

**https://buscapet-api-jrdp.onrender.com/docs**

> No plano gratuito do Render, a primeira requisição após um período de inatividade pode demorar alguns instantes, enquanto o serviço é reativado.

## Testes e documentação

O projeto conta com testes automatizados utilizando **Pytest**, contemplando fluxos como autenticação, gerenciamento de anúncios, interações, notificações, artigos, momentos (incluindo `author_name`), upload de imagens, onboarding de perfil e operações de conta. A documentação OpenAPI, acessível pelo Swagger UI, permite consultar os contratos da API e experimentar requisições durante o desenvolvimento e a avaliação acadêmica.

## Escopo atual e possibilidades de evolução

A API já contempla o núcleo de autenticação, anúncios, categorias, interações, notificações, artigos e momentos. Como possibilidades de continuidade do projeto, destacam-se:

- Integração de envio de e-mails para recuperação de senha.
- Ampliação das práticas de monitoramento e escalabilidade da implantação em produção.

Esses itens são apresentados como **possibilidades futuras**, não como funcionalidades concluídas.

## Considerações finais

O BuscaPet representa a aplicação prática de conhecimentos adquiridos no Curso Superior de Tecnologia em Análise e Desenvolvimento de Sistemas, reunindo conceitos de arquitetura de software, APIs REST, persistência de dados, autenticação, validação, documentação e testes.

Além de seu caráter acadêmico, a proposta possui uma finalidade social: contribuir para a organização e a divulgação de informações que possam apoiar a adoção responsável e a localização de animais.

---

**BuscaPet API**  
Trabalho de Conclusão de Curso | Tecnologia em Análise e Desenvolvimento de Sistemas  
**Faculdade Anasps**  
**Luiz Alberto Freire de Oliveira**
