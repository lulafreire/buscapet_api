from typing import Optional

from fastapi import Depends, HTTPException, Request
from jose import JWTError, jwt
from sqlalchemy.orm import Session, sessionmaker

from config import ALGORITHM, SECRET_KEY
from models import User, db
from security import oauth2_scheme, oauth2_scheme_optional


def open_session():
    """
    Função para abrir uma sessão do banco de dados
    """
    try:
        Session = sessionmaker(bind=db)
        session = Session()
        yield session  # Retorna o resultado da funçao, sem encerrá-la.
    finally:
        session.close()  # Sempre encerra a sessão após o uso


def _load_user_from_token(token: str, session: Session, expected_type: str) -> Optional[User]:
    """
    Decodifica e valida um JWT, carregando o usuário correspondente.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

    # Access e refresh tokens são tipos distintos
    if payload.get("type") != expected_type:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    try:
        user_pk = int(user_id)
    except (TypeError, ValueError):
        return None

    user = session.query(User).filter(User.id == user_pk).first()
    if not user:
        return None

    # Tokens emitidos antes de uma troca de senha deixam de valer.
    if payload.get("ver", 0) != (user.token_version or 0):
        return None

    return user


def verify_access_token(token: str = Depends(oauth2_scheme), session: Session = Depends(open_session)) -> User:
    """
    Verifica se o access token JWT é válido.
    """
    user = _load_user_from_token(token, session, expected_type="access")
    if user is None:
        raise HTTPException(status_code=401, detail="Acesso negado: token inválido ou expirado.")
    return user


def verify_refresh_token(token: str = Depends(oauth2_scheme), session: Session = Depends(open_session)) -> User:
    """
    Verifica se o refresh token JWT é válido (usado apenas em /auth/refresh).
    """
    user = _load_user_from_token(token, session, expected_type="refresh")
    if user is None:
        raise HTTPException(
            status_code=401, detail="Acesso negado: refresh token inválido ou expirado."
        )
    return user


def get_optional_user(request: Request, session: Session = Depends(open_session)) -> Optional[User]:
    """
    Resolve o usuário quando um Bearer token válido é enviado, mas NUNCA bloqueia
    a requisição. Usado em rotas públicas.
    """
    authorization = request.headers.get("Authorization", "")
    if not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    return _load_user_from_token(token, session, expected_type="access")

# Autenticação opcional para a contagem de curtidas de momentos. Se o usuário estiver autenticado, podemos informar se ele curtiu ou não.
def get_optional_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    session: Session = Depends(open_session),
) -> Optional[User]:
    """
    Retorna o usuário autenticado se houver token válido; caso contrário, None.
    Não lança 401 — usado em rotas públicas que querem saber quem é o usuário.
    """
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            return None
        return session.query(User).filter(User.id == int(user_id)).first()
    except (JWTError, ValueError):
        return None
