from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from dependencies import get_optional_user, open_session, verify_access_token
from models import Pet, User
from schemas import (
    Page,
    PetCreate,
    PetOwnerRead,
    PetRead,
    PetSpecies,
    PetStatus,
    PetStatusUpdate,
    PetStatusUpdateBody,
    PetType,
    PetUpdate,
)
from utils import paginate

router = APIRouter(prefix="/pets", tags=["Pets"])


# Listagem pública
@router.get("", response_model=Page[PetRead], summary="Lista anúncios disponíveis")
async def get_pets(
    session: Session = Depends(open_session),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    type: Optional[PetType] = Query(default=None, description="Filtra por tipo de anúncio"),
    species: Optional[PetSpecies] = Query(default=None, description="Filtra por espécie"),
    city: Optional[str] = Query(default=None, max_length=120, description="Filtra por cidade (busca parcial)"),
):
    """
    Lista anúncios com status 'available' (rota pública).

    - Paginada e com ordenação estável (mais recentes primeiro).
    """
    query = session.query(Pet).filter(Pet.status == "available")
    if type is not None:
        query = query.filter(Pet.type == type.value)
    if species is not None:
        query = query.filter(Pet.species == species.value)
    if city:
        query = query.filter(Pet.city.ilike(f"%{city}%"))
    query = query.order_by(Pet.created_at.desc(), Pet.id.desc())
    return paginate(query, page, size)

@router.get("/closed", response_model=Page[PetRead], summary="Lista anúncios encerrados")
async def get_closed_pets(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    if not current_user.admin:
        raise HTTPException(status_code=403, detail="Você não tem permissão para acessar esta rota.")

    query = (
        session.query(Pet)
        .filter(or_(Pet.status == "adopted", Pet.status == "resolved"))
        .order_by(Pet.created_at.desc(), Pet.id.desc())
    )
    return paginate(query, page, size)


@router.get("/me", response_model=Page[PetOwnerRead], summary="Meus anúncios")
async def get_my_pets(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    """
    Lista os anúncios do usuário logado, em qualquer status, incluindo o
    contato que ele mesmo cadastrou (dado do próprio titular — LGPD art. 18, II).
    """
    query = (
        session.query(Pet)
        .filter(Pet.user_id == current_user.id)
        .order_by(Pet.created_at.desc(), Pet.id.desc())
    )
    return paginate(query, page, size)


# Detalhes públicos
@router.get("/{pet_id}", response_model=PetRead, summary="Detalha um anúncio")
async def get_pet(
    pet_id: int,
    session: Session = Depends(open_session),
):
    """
    Detalha um anúncio (rota pública). Sem o contato do anunciante (Fase 3.1).
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não disponível.")
    return pet


# Contato do anunciante — apenas ADMIN (Fase 3.1)
@router.get("/{pet_id}/contact", summary="Contato do anunciante (somente admin)")
async def get_pet_contact(
    pet_id: int,
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """
    Expõe o contato cadastrado no anúncio apenas a administradores.
    A comunicação entre usuários acontece pelos comentários.
    """
    if not current_user.admin:
        raise HTTPException(
            status_code=403, detail="Apenas administradores podem ver o contato do anunciante."
        )
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não disponível.")
    if not pet.contact:
        raise HTTPException(status_code=404, detail="Este anúncio não possui contato cadastrado.")
    return {"pet_id": pet.id, "contact": pet.contact}


# Criar anúncio (autenticado)
@router.post("", response_model=PetRead, status_code=201, summary="Cria um anúncio")
async def create_pet(
    pet_schema: PetCreate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Cria um novo anúncio de Pet. O autor é o usuário autenticado.
    """
    new_pet = Pet(
        user_id=user.id,
        type=pet_schema.type,
        name=pet_schema.name,
        species=pet_schema.species,
        breed=pet_schema.breed,
        age=pet_schema.age,
        size=pet_schema.size,
        gender=pet_schema.gender,
        city=pet_schema.city,
        description=pet_schema.description,
        contact=pet_schema.contact,
        photos=[photo.model_dump() for photo in pet_schema.photos],  # {url, alt_text}
    )
    session.add(new_pet)
    session.commit()
    session.refresh(new_pet)
    return new_pet


# Atualizar anúncio (autenticado, autor ou admin)
@router.put("/{pet_id}", response_model=PetRead, summary="Atualiza um anúncio")
async def update_pet(
    pet_id: int,
    pet_schema: PetUpdate,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Atualiza um anúncio parcialmente. Apenas o autor ou um admin.
    O autor do anúncio nunca muda: `PetUpdate` não possui campo de autor.
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    if pet.user_id != user.id and not user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para atualizar este anúncio."
        )

    data = pet_schema.model_dump(exclude_unset=True)
    if "photos" in data:
        data["photos"] = [photo.model_dump() for photo in pet_schema.photos]

    for field, value in data.items():
        setattr(pet, field, value)

    session.commit()
    session.refresh(pet)
    return pet


# Atualizar apenas o status (autenticado, autor ou admin)
@router.patch("/{pet_id}/status", response_model=PetRead, summary="Atualiza apenas o status")
async def update_pet_status(
    pet_id: int,
    body: PetStatusUpdateBody,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Atualiza apenas o status do anúncio:
    - `available`: volta o anúncio para disponível;
    - `adopted`: válido para anúncios de adoção;
    - `resolved`: válido para anúncios de perdido/achado
    """
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    if pet.user_id != user.id and not user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para atualizar este anúncio."
        )

    if body.status == PetStatusUpdate.available:
        pet.status = PetStatus.available.value
        session.commit()
        session.refresh(pet)
        return pet

    if body.status == PetStatusUpdate.adopted and pet.type != "adoption":
        raise HTTPException(
            status_code=400, detail="Status 'adopted' só é válido para anúncios de adoção."
        )
    if body.status == PetStatusUpdate.resolved and pet.type not in ("lost", "found"):
        raise HTTPException(
            status_code=400, detail="Status 'resolved' só é válido para anúncios de perdido/achado."
        )

    pet.status = body.status.value
    session.commit()
    session.refresh(pet)
    return pet


# Remover anúncio (autenticado, autor ou admin)
@router.delete("/{pet_id}", summary="Remove um anúncio")
async def delete_pet(
    pet_id: int,
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """Remove um anúncio. Apenas o autor ou um admin."""
    pet = session.query(Pet).filter(Pet.id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Anúncio não encontrado.")

    if pet.user_id != user.id and not user.admin:
        raise HTTPException(
            status_code=403, detail="Você não tem permissão para remover este anúncio."
        )

    session.delete(pet)
    session.commit()
    return {"message": "Anúncio Pet removido com sucesso!"}
