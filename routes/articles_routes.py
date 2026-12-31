from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from dependencies import open_session, verify_access_token
from models import Article, User
from schemas import ArticleRead, ArticleCreate, ArticleUpdate

router = APIRouter(prefix="/articles", tags=["Articles"])


# Listagem pública
@router.get("", response_model=list[ArticleRead])
async def list_articles(session: Session = Depends(open_session)):
    """
    Lista todos os artigos de cuidado animal (pública, sem autenticação).
    """
    articles = session.query(Article).order_by(Article.created_at.desc()).all()
    return articles


# Detalhes públicos
@router.get("/{article_id}", response_model=ArticleRead)
async def get_article(article_id: int, session: Session = Depends(open_session)):
    """
    Detalha um artigo específico (pública, sem autenticação).
    """
    article = session.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Artigo não encontrado.")
    return article


# Criar artigo (somente admin)
@router.post("", response_model=ArticleRead)
async def create_article(
    article_schema: ArticleCreate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Cria um novo artigo. Apenas administradores.
    """
    if not user.admin:
        raise HTTPException(status_code=403, detail="Apenas administradores podem criar artigos.")

    new_article = Article(
        title=article_schema.title,
        content=article_schema.content,
        cover_url=article_schema.cover_url,
    )
    session.add(new_article)
    session.commit()
    session.refresh(new_article)
    return new_article


# Editar artigo (somente admin)
@router.put("/{article_id}", response_model=ArticleRead)
async def update_article(
    article_id: int,
    article_schema: ArticleUpdate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Atualiza um artigo existente. Apenas administradores.
    """
    if not user.admin:
        raise HTTPException(status_code=403, detail="Apenas administradores podem editar artigos.")

    existing = session.query(Article).filter(Article.id == article_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Artigo não encontrado.")

    for field, value in article_schema.model_dump(exclude_unset=True).items():
        setattr(existing, field, value)

    session.commit()
    session.refresh(existing)
    return existing


# Deletar artigo (somente admin)
@router.delete("/{article_id}")
async def delete_article(
    article_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Deleta um artigo existente. Apenas administradores.
    """
    if not user.admin:
        raise HTTPException(status_code=403, detail="Apenas administradores podem deletar artigos.")

    existing = session.query(Article).filter(Article.id == article_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Artigo não encontrado.")

    session.delete(existing)
    session.commit()
    return {"message": "Artigo deletado com sucesso."}