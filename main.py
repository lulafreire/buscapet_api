from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from config import CORS_ORIGINS
from rate_limit import limiter
from routes import all_routers

DESCRIPTION = """
API do aplicativo **BuscaPet** — Rede de Adoção e Cuidado Animal.

Destaques de privacidade e acessibilidade:

- O **contato do anunciante não é público**: a comunicação acontece por
  comentários nos anúncios, com notificação in-app (o contato é visível apenas
  ao admin e ao próprio dono, em `/pets/me`).
- Erros padronizados em **RFC 7807** (`application/problem+json`).
- Todas as listagens são **paginadas**, com ordenação estável.
- Fotos de anúncios suportam **texto alternativo** (`alt_text`) para leitores de tela.
"""

TAGS_METADATA = [
    {
        "name": "Auth",
        "description": "Cadastro, autenticação JWT (access + refresh tokens distintos), logout e recuperação de senha.",
    },
    {
        "name": "Users",
        "description": "Conta do usuário: consulta, atualização (com confirmação de senha), exportação de dados (LGPD) e exclusão com cascata.",
    },
    {
        "name": "Pets",
        "description": "Anúncios de adoção e de pets perdidos/encontrados. O contato do anunciante não é retornado nas rotas públicas.",
    },
    {
        "name": "Interactions",
        "description": "Comentários e curtidas nos anúncios — canal de contato entre usuários, com notificação ao autor do anúncio.",
    },
    {
        "name": "Notifications",
        "description": "Notificações in-app do usuário logado (comentários e curtidas recebidos).",
    },
    {
        "name": "Articles",
        "description": "Artigos educativos (em implementação).",
    },
    {
        "name": "Categories",
        "description": "Carrossel de espécies da tela inicial (cães, gatos, pássaros e outros), derivado do enum de espécies e com contador de anúncios disponíveis. Toque no avatar → GET /pets?species={key}.",
    },
    {
        "name": "Moments",
        "description": "Publicações rápidas dos usuários (em implementação).",
    },
    {
        "name": "Uploads",
        "description": "Envio autenticado de imagens da galeria para armazenamento no banco e entrega pública por URL.",
    },
    {
        "name": "Root",
        "description": "Verificação de disponibilidade da API.",
    },
]

app = FastAPI(
    title="BuscaPet API",
    version="2.0.0",
    description=DESCRIPTION,
    openapi_tags=TAGS_METADATA,
)

# Rate limiting: as rotas de autenticação usam o limiter por decorador.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Erros padronizados em RFC 7807 / application/problem+json
def _problem(request: Request, status_code: int, title: str, detail, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        media_type="application/problem+json",
        headers=headers,
        content={
            "type": f"https://httpstatuses.io/{status_code}",
            "title": title,
            "status": status_code,
            "detail": detail,
            "instance": request.url.path,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    try:
        title = HTTPStatus(exc.status_code).phrase
    except ValueError:
        title = "Erro"
    return _problem(request, exc.status_code, title, exc.detail, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [
        {
            "field": ".".join(str(location) for location in error.get("loc", []) if location != "body"),
            "message": error.get("msg", "valor inválido"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "https://httpstatuses.io/422",
            "title": "Requisição inválida",
            "status": 422,
            "detail": "Um ou mais campos são inválidos.",
            "errors": errors,
            "instance": request.url.path,
        },
    )


for router in all_routers:
    app.include_router(router)


@app.get("/", tags=["Root"], summary="Status da API")
def root():
    return {"message": "BuscaPet API está no ar"}
