from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from sqlalchemy.orm import Session
from dependencies import open_session, verify_access_token, get_optional_user
from models import Moment, User, MomentLike
from schemas import MomentCreate, MomentRead, MomentUpdate

router = APIRouter(prefix="/moments", tags=["Moments"])


# Listagem pública (ou autenticada, conforme decisão do projeto)
@router.get("", response_model=list[MomentRead])
async def list_moments(
    session: Session = Depends(open_session),
    user: Optional[User] = Depends(get_optional_user),
):
    moments = session.query(Moment).order_by(Moment.created_at.desc()).all()
    result = []
    for m in moments:
        likes_count = session.query(MomentLike).filter(MomentLike.moment_id == m.id).count()
        liked = False
        if user is not None:
            liked = session.query(MomentLike).filter(
                MomentLike.moment_id == m.id,
                MomentLike.user_id == user.id,
            ).first() is not None
        result.append({
            "id": m.id,
            "user_id": m.user_id,
            "author_name": m.author_name,
            "photo_url": m.photo_url,
            "alt_text": m.alt_text,
            "caption": m.caption,
            "created_at": m.created_at,
            "likes_count": likes_count,
            "liked_by_me": liked,
        })
    return result


# Criar momento (autenticado)
@router.post("", response_model=MomentRead)
async def create_moment(
    moment_schema: MomentCreate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Publica um novo momento. O autor é o usuário autenticado.
    """
    new_moment = Moment(
        user_id=user.id,
        photo_url=moment_schema.photo_url,
        alt_text=moment_schema.alt_text,
        caption=moment_schema.caption,
    )
    session.add(new_moment)
    session.commit()
    session.refresh(new_moment)
    return new_moment


# Editar momento (autor ou admin)
@router.put("/{moment_id}", response_model=MomentRead)
async def update_moment(
    moment_id: int,
    moment_schema: MomentUpdate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Atualiza um momento. Apenas o autor ou um admin.
    """
    moment = session.query(Moment).filter(Moment.id == moment_id).first()
    if not moment:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")

    if moment.user_id != user.id and not user.admin:
        raise HTTPException(status_code=403, detail="Você não tem permissão para editar este registro.")

    for field, value in moment_schema.model_dump(exclude_unset=True).items():
        setattr(moment, field, value)

    session.commit()
    session.refresh(moment)
    return moment


# Deletar momento (autor ou admin)
@router.delete("/{moment_id}")
async def delete_moment(
    moment_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Remove um momento. Apenas o autor ou um admin.
    """
    moment = session.query(Moment).filter(Moment.id == moment_id).first()
    if not moment:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")

    if moment.user_id != user.id and not user.admin:
        raise HTTPException(status_code=403, detail="Você não tem permissão para remover este registro.")

    session.delete(moment)
    session.commit()
    return {"message": "Registro removido com sucesso."}

# Curtir ou descurtir momento (autenticado)
@router.post("/{moment_id}/like")
async def toggle_like(
    moment_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Curte ou descurte um momento. Se o usuário já curtiu, remove a curtida;
    caso contrário, adiciona.
    """
    moment = session.query(Moment).filter(Moment.id == moment_id).first()
    if not moment:
        raise HTTPException(status_code=404, detail="Momento não encontrado.")

    existing = session.query(MomentLike).filter(
        MomentLike.user_id == user.id,
        MomentLike.moment_id == moment_id,
    ).first()

    if existing:
        session.delete(existing)
        session.commit()
        liked = False
    else:
        session.add(MomentLike(user_id=user.id, moment_id=moment_id))
        session.commit()
        liked = True

    likes_count = session.query(MomentLike).filter(MomentLike.moment_id == moment_id).count()
    return {
        "message": "Curtida atualizada.",
        "liked": liked,
        "likes_count": likes_count,
    }