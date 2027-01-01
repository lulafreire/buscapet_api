import os

from dotenv import load_dotenv

load_dotenv()

# Fail-fast: sem a chave de assinatura, a API não pode subir.
# Assim evitamos tokens assinados com SECRET_KEY=None, que seria uma falha grave.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY não definida. Crie o arquivo .env a partir de .env.example "
        "e gere uma chave, por exemplo com: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
    )

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# URL centralizada: usada pela aplicação (models.py) e pelas migrações (alembic/env.py)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./buscapet.db")

# Normalizações da URL PostgreSQL:
# - Render/Heroku antigos usam "postgres://", que o SQLAlchemy 2 não aceita;
# - o SQLAlchemy 2.1 usa psycopg (v3) como padrão para "postgresql://",
#   então apontamos explicitamente para o psycopg2 (requirements.txt).
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len("postgresql://"):]

# CORS controlado por variável de ambiente
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]

# Rate limiting das rotas de autenticação
AUTH_RATE_LIMIT = os.getenv("AUTH_RATE_LIMIT", "10/minute")

# URL pública da API usada para montar as URLs das imagens enviadas.
# Em produção (Render), defina PUBLIC_BASE_URL=https://buscapet-api-jrdp.onrender.com
# ou deixe vazio para derivar do host/proxy da requisição.
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

# Tamanho máximo aceito no upload de imagens (padrão: 5 MB)
UPLOAD_MAX_BYTES = int(os.getenv("UPLOAD_MAX_BYTES", str(5 * 1024 * 1024)))
