from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from dependencies import open_session, verify_access_token
from models import Interaction, Notification, Pet, User
from schemas import CommentCreate, CommentRead, LikeStatus, Page
from utils import paginate

# Comentários e curtidas são o canal de contato entre usuários.
# As rotas ficam aninhadas em /pets/... por isso o router não tem prefixo.
router = APIRouter(tags=["Interactions"])


def _comment_read(comment: Interaction) -> dict:
    return {
        "id": comment.id,
        "user_id": comment.user_id,
        "pet_id": comment.pet_id,
        "content": comment.content,
        "author_name": comment.user.name if comment.user else "Usuário",
        "created_at": comment.created_at,
    }


def _notify_pet_author(session: Session, pet: Pet, actor: User, notification_type: str, message: str) -> None:
    """Notifica o autor do anúncio, exceto quando ele mesmo é o autor da interação."""
    if pet.user_id and pet.user_id != actor.id:
        session.add(
            Notification(
                user_id=pet.user_id,
                type=notification_type,
                reference_id=pet.id,
                message=message,
            )
        )


@router.post(
    "/pets/{pet_id}/comments",
    response_model=CommentRead,
    status_code=201,
    summary="Comenta em um anúncio",
)
async def create_comment(
    pet_id: int,
    payload: CommentCreate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Cria um comentário no anúncio (autenticado) e gera uma notificação in-app
    para o autor do anúncio. É o canal de contato que substitui a exposição
    pública de telefone/e-mail.
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    comment = Interaction(
        user_id=user.id,
        pet_id=pet.id,
        type="comment",
        content=payload.content,
    )
    session.add(comment)
    _notify_pet_author(
        session,
        pet,
        user,
        "comment",
        f"{user.name} comentou no anúncio de {pet.name or 'um pet'}.",
    )
    session.commit()
    session.refresh(comment)
    return _comment_read(comment)


@router.get(
    "/pets/{pet_id}/comments",
    response_model=Page[CommentRead],
    summary="Lista os comentários de um anúncio",
)
async def list_comments(
    pet_id: int,
    session: Session = Depends(open_session),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    """
    Lista os comentários de um anúncio (rota pública, paginada, mais recentes
    primeiro). Retorna o nome do autor — sem e-mails ou telefones.
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    query = (
        session.query(Interaction)
        .filter(Interaction.pet_id == pet_id, Interaction.type == "comment")
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
    )
    result = paginate(query, page, size)
    result["items"] = [_comment_read(comment) for comment in result["items"]]
    return result


@router.delete(
    "/pets/{pet_id}/comments/{comment_id}",
    summary="Remove um comentário",
)
async def delete_comment(
    pet_id: int,
    comment_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """Remove um comentário. Apenas o autor do comentário ou um admin."""
    comment = (
        session.query(Interaction)
        .filter(
            Interaction.id == comment_id,
            Interaction.pet_id == pet_id,
            Interaction.type == "comment",
        )
        .first()
    )
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    if comment.user_id != user.id and not user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para remover este comentário."
        )

    session.delete(comment)
    session.commit()
    return {"message": "Comentário removido com sucesso."}


@router.post(
    "/pets/{pet_id}/like",
    response_model=LikeStatus,
    summary="Curtir/descurtir um anúncio",
)
async def toggle_like(
    pet_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Curtir ou descurtir um anúncio (toggle: chamar de novo descurte).
    A primeira curtida gera notificação para o autor do anúncio.
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    existing_like = (
        session.query(Interaction)
        .filter(
            Interaction.pet_id == pet.id,
            Interaction.user_id == user.id,
            Interaction.type == "like",
        )
        .first()
    )

    if existing_like:
        session.delete(existing_like)
        liked = False
    else:
        session.add(Interaction(user_id=user.id, pet_id=pet.id, type="like"))
        liked = True
        _notify_pet_author(
            session,
            pet,
            user,
            "like",
            f"{user.name} curtiu o anúncio de {pet.name or 'um pet'}.",
        )

    session.commit()

    likes_count = (
        session.query(Interaction)
        .filter(Interaction.pet_id == pet.id, Interaction.type == "like")
        .count()
    )
    return {"liked": liked, "likes_count": likes_count}
