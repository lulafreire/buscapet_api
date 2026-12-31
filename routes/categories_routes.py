from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from dependencies import open_session
from models import Pet
from schemas import CategoryRead, PetSpecies

SPECIES_CATEGORIES = [
    {"key": PetSpecies.dog, "label": "Cães", "icon": "🐶"},
    {"key": PetSpecies.cat, "label": "Gatos", "icon": "🐱"},
    {"key": PetSpecies.bird, "label": "Pássaros", "icon": "🐦"},
    {"key": PetSpecies.other, "label": "Outros", "icon": "🐾"},
]

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Carrossel de espécies da tela inicial",
)
def list_categories(session: Session = Depends(open_session)):
    """
    Categorias para o carrossel da tela inicial (rota pública).

    Lista curta e fixa derivada do enum de espécies — sem paginação de propósito.
    Fluxo do app: ao tocar no avatar de uma espécie, chama `GET /pets?species={key}`
    para exibir apenas os anúncios daquela espécie.

    - `key`: valor a ser enviado no filtro `?species=`;
    - `label`: rótulo em pt-BR (use como nome acessível do item do carrossel);
    - `icon`: emoji padrão — o app pode substituir pelo próprio asset de avatar;
    - `available_count`: anúncios com status 'available' daquela espécie.
    """
    counts = dict(
        session.query(Pet.species, func.count(Pet.id))
        .filter(Pet.status == "available")
        .group_by(Pet.species)
        .all()
    )
    return [
        CategoryRead(
            key=item["key"],
            label=item["label"],
            icon=item["icon"],
            available_count=int(counts.get(item["key"].value, 0)),
        )
        for item in SPECIES_CATEGORIES
    ]
