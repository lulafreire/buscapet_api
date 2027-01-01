from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from dependencies import open_session, verify_access_token
from models import Interaction, Moment, Notification, Pet, User
from schemas import Page, UserRead, UserUpdate
from security import hash_password, verify_password
from utils import paginate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=Page[UserRead], summary="Lista usuários (admin)")
async def list_users(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    """
    Lista todos os usuários. Restrita a administradores — retorno contém
    e-mails, que são dados pessoais (LGPD art. 5º, II).
    """
    if not current_user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para acessar esta rota."
        )
    query = session.query(User).order_by(User.id)
    return paginate(query, page, size)


@router.get("/me", response_model=UserRead, summary="Meus dados")
async def get_current_user(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """Retorna os dados do próprio usuário logado (LGPD art. 18, II)."""
    return current_user


@router.get("/me/export", summary="Exporta todos os meus dados (LGPD)")
async def export_my_data(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """
    Direito de acesso e portabilidade (LGPD art. 18, II e III): devolve em JSON
    todos os dados pessoais vinculados à conta, incluindo o contato dos anúncios
    (que é visível apenas para o próprio dono e para admins).
    """
    pets = (
        session.query(Pet)
        .filter(Pet.user_id == current_user.id)
        .order_by(Pet.created_at.desc(), Pet.id.desc())
        .all()
    )
    interactions = (
        session.query(Interaction)
        .filter(Interaction.user_id == current_user.id)
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .all()
    )
    notifications = (
        session.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .all()
    )
    moments = (
        session.query(Moment)
        .filter(Moment.user_id == current_user.id)
        .order_by(Moment.created_at.desc(), Moment.id.desc())
        .all()
    )

    def iso(value):
        return value.isoformat() if value else None

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "profile": {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "admin": current_user.admin,
            "avatar_url": current_user.avatar_url,
            "created_at": iso(current_user.created_at),
        },
        "pets": [
            {
                "id": pet.id,
                "type": pet.type,
                "name": pet.name,
                "species": pet.species,
                "breed": pet.breed,
                "age": pet.age,
                "size": pet.size,
                "gender": pet.gender,
                "city": pet.city,
                "description": pet.description,
                "contact": pet.contact,  # dado do próprio titular
                "photos": pet.photos or [],
                "status": pet.status,
                "created_at": iso(pet.created_at),
            }
            for pet in pets
        ],
        "comments": [
            {
                "id": item.id,
                "pet_id": item.pet_id,
                "content": item.content,
                "created_at": iso(item.created_at),
            }
            for item in interactions
            if item.type == "comment"
        ],
        "likes": [
            {
                "id": item.id,
                "pet_id": item.pet_id,
                "created_at": iso(item.created_at),
            }
            for item in interactions
            if item.type == "like"
        ],
        "notifications": [
            {
                "id": item.id,
                "type": item.type,
                "reference_id": item.reference_id,
                "message": item.message,
                "read": item.read,
                "created_at": iso(item.created_at),
            }
            for item in notifications
        ],
        "moments": [
            {
                "id": item.id,
                "photo_url": item.photo_url,
                "alt_text": item.alt_text,
                "caption": item.caption,
                "created_at": iso(item.created_at),
            }
            for item in moments
        ],
    }


@router.put("/me", response_model=UserRead, summary="Atualiza meus dados")
async def update_current_user(
    update: UserUpdate,
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """
    Atualiza o próprio perfil. Alterar e-mail ou senha exige a senha atual:
    impede que uma sessão comprometida sequestre a identidade da conta.
    """
    data = update.model_dump(exclude_unset=True)

    touches_credentials = "email" in data or "password" in data
    if touches_credentials:
        current_password = data.get("current_password")
        if not current_password or not verify_password(current_password, current_user.password_hash):
            raise HTTPException(status_code=403, detail="Senha atual incorreta.")

    if "name" in data:
        current_user.name = data["name"]

    if "avatar_url" in data:
        current_user.avatar_url = data["avatar_url"]

    if "email" in data:
        new_email = data["email"].lower()
        if new_email != current_user.email:
            exists = session.query(User).filter(User.email == new_email).first()
            if exists:
                raise HTTPException(status_code=400, detail="Já existe um usuário com este email.")
            current_user.email = new_email

    if "password" in data:
        current_user.password_hash = hash_password(data["password"])
        # invalida todos os tokens emitidos antes da troca
        current_user.token_version = (current_user.token_version or 0) + 1

    # O primeiro "salvar alterações" conclui o onboarding do perfil, mesmo que
    # o usuário não tenha escolhido uma imagem de perfil.
    current_user.onboarding_completed = True

    session.commit()
    session.refresh(current_user)
    return current_user


@router.delete("/me", summary="Exclui minha conta")
async def delete_current_user(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """
    Exclui a conta e TODOS os dados vinculados (anúncios, comentários, curtidas,
    notificações, moments) — exclusão em cascata no ORM e no banco,
    garantindo o direito de eliminação da LGPD (art. 18, VI).
    """
    session.delete(current_user)
    session.commit()
    return {"message": "Conta e dados vinculados excluídos com sucesso."}


@router.get("/{user_id}", response_model=UserRead, summary="Detalha um usuário (admin)")
async def get_user(
    user_id: int,
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """Retorna um usuário específico. Restrita a administradores."""
    if not current_user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para acessar esta rota."
        )
    user = session.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return user
