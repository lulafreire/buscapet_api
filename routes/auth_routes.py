from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from sqlalchemy.orm import Session

from config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    REFRESH_TOKEN_EXPIRE_DAYS,
    SECRET_KEY,
)
from dependencies import open_session, verify_access_token, verify_refresh_token
from models import User
from rate_limit import AUTH_RATE_LIMIT, limiter
from schemas import ForgotPasswordSchema, LoginSchema, UserCreate
from security import bcrypt_context, hash_password

router = APIRouter(prefix="/auth", tags=["Auth"])


# Criar token JWT
def create_access_token(
    user: User,
    token_type: str = "access",
    duration: timedelta | None = None,
) -> str:
    """
    Cria um token JWT para o usuário autenticado.

    Claims:
    - `sub`: id do usuário (sempre string numérica)
    - `type`: "access" | "refresh" — tipos distintos e não intercambiáveis
    - `ver`: versão da senha do usuário — tokens antigos morrem na troca de senha
    - `exp`: expiração
    """
    if duration is None:
        if token_type == "refresh":
            duration = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        else:
            duration = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    expire = datetime.now(timezone.utc) + duration
    to_encode = {
        "sub": str(user.id),
        "type": token_type,
        "ver": user.token_version or 0,
        "exp": expire,
    }
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def user_authenticated(email: str, password: str, session: Session):
    user = session.query(User).filter(User.email == email).first()
    if not user:
        return False
    elif not bcrypt_context.verify(password, user.password_hash):
        return False
    return user


@router.post("/register", summary="Cadastro de novo usuário")
@limiter.limit(AUTH_RATE_LIMIT)
async def register_user(
    request: Request,
    user_schema: UserCreate,
    session: Session = Depends(open_session),
):
    """
    Cria um novo usuário. O e-mail é o identificador único; o campo `admin`
    NÃO é aceito — administradores são criados apenas via `create_admin.py`.
    """
    existing = session.query(User).filter(User.email == user_schema.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Já existe um usuário com este email.")

    new_user = User(
        name=user_schema.name,
        email=user_schema.email.lower(),  # e-mails normalizados em minúsculas
        password_hash=hash_password(user_schema.password),  # senha nunca é armazenada em claro
        avatar_url=user_schema.avatar_url,
    )
    session.add(new_user)
    session.commit()
    return {
        "message": "Usuário cadastrado com sucesso!",
        "user": {"name": new_user.name, "email": new_user.email},
    }


@router.post("/login", summary="Autenticação (access + refresh token)")
@limiter.limit(AUTH_RATE_LIMIT)
async def login(
    request: Request,
    login_schema: LoginSchema,
    session: Session = Depends(open_session),
):
    """
    Autentica o usuário e devolve um access token (curta duração) e um
    refresh token (longa duração, aceito apenas em /auth/refresh).
    """
    user = user_authenticated(login_schema.email.lower(), login_schema.password, session)
    if not user:
        # A mensagem é genérica de propósito: não revela se o e-mail existe.
        raise HTTPException(status_code=401, detail="Email ou senha inválidos.")

    return {
        "access_token": create_access_token(user),
        "refresh_token": create_access_token(user, token_type="refresh"),
        "token_type": "bearer",
    }


# Rota para testar os endpoints protegidos por autenticação na seção DOCS
@router.post("/login-form", summary="Login no formato OAuth2 (usado pelo Swagger)")
@limiter.limit(AUTH_RATE_LIMIT)
async def login_form(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(open_session),
):
    """
    Mesmo comportamento de /auth/login, porém no formato de formulário OAuth2,
    permitindo usar o botão "Authorize" da documentação interativa.
    """
    user = user_authenticated(form_data.username.lower(), form_data.password, session)
    if not user:
        raise HTTPException(status_code=401, detail="Email ou senha inválidos.")

    return {
        "access_token": create_access_token(user),
        "refresh_token": create_access_token(user, token_type="refresh"),
        "token_type": "bearer",
    }


@router.get("/refresh", summary="Renova o access token usando o refresh token")
async def refresh_token(
    user: User = Depends(verify_refresh_token),
    session: Session = Depends(open_session),
):
    """
    Recebe um refresh token (claim `type=refresh`) e devolve um novo access token.
    Correção da Fase 1.1: antes, o id do usuário era serializado errado no token.
    """
    access_token = create_access_token(user)
    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.post("/logout", summary="Logout")
async def logout(user: User = Depends(verify_access_token)):
    """
    O token é descartado pelo cliente (ReactNative). A troca de senha
    (que incrementa `token_version`) é o mecanismo de revogação server-side.
    """
    return {"message": "Logout realizado com sucesso."}


@router.post("/forgot-password", summary="Solicita redefinição de senha")
@limiter.limit(AUTH_RATE_LIMIT)
async def forgot_password(
    request: Request,
    payload: ForgotPasswordSchema,
    session: Session = Depends(open_session),
):
  
    user = session.query(User).filter(User.email == payload.email.lower()).first()
    if user:
        pass
        # TODO (pendência): enviar e-mail real com link/token de
        # redefinição de uso único. Por enquanto a rota apenas confirma o fluxo.
    return {
        "message": "Se este e-mail estiver cadastrado, enviaremos as instruções de redefinição."
    }
