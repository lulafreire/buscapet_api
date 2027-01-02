from datetime import datetime
from enum import Enum
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


# ---------- Utilidades ----------

PASSWORD_MIN_LENGTH = 8

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Envelope de paginação usado por todas as listagens."""

    items: List[T]
    page: int
    size: int
    total: int


# ---------- User ----------

class UserCreate(BaseModel):
    """Cadastro público. Sem campo `admin`: administrador só via create_admin.py."""

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)
    avatar_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if not any(char.isdigit() for char in value) or not any(char.isalpha() for char in value):
            raise ValueError("A senha deve conter letras e números.")
        return value


class UserRead(BaseModel):
    id: int
    name: str
    email: str
    admin: bool
    avatar_url: Optional[str] = None
    onboarding_completed: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    """
    Atualização da própria conta. Alterar `email` ou `password` exige
    `current_password` — protege a conta de sessões comprometidas.
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    password: Optional[str] = Field(default=None, min_length=PASSWORD_MIN_LENGTH, max_length=128)
    current_password: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        if not any(char.isdigit() for char in value) or not any(char.isalpha() for char in value):
            raise ValueError("A senha deve conter letras e números.")
        return value


class LoginSchema(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordSchema(BaseModel):

    email: EmailStr


# ---------- Enums de Pet ----------

class PetType(str, Enum):
    adoption = "adoption"
    lost = "lost"
    found = "found"


class PetSpecies(str, Enum):
    dog = "dog"
    cat = "cat"
    bird = "bird"
    other = "other"


class PetSize(str, Enum):
    small = "small"
    medium = "medium"
    large = "large"


class PetGender(str, Enum):
    male = "male"
    female = "female"


class PetStatus(str, Enum):
    available = "available"
    adopted = "adopted" # Quando o pet é adotado por um novo tutor
    lost = "lost" # Quando o pet está perdido e o dono está procurando
    found = "found" # Quando o pet foi encontrado e o usuário busca um possível tutor
    resolved = "resolved" # Quando o pet perdido foi encontrado e devolvido ao dono, ou quando o pet encontrado foi devolvido ao dono.


class PetStatusUpdate(str, Enum):
    available = "available"
    adopted = "adopted"
    resolved = "resolved"


class PetStatusUpdateBody(BaseModel):

    status: PetStatusUpdate


# ---------- Fotos ----------

class PhotoIn(BaseModel):
    url: str = Field(min_length=1, max_length=1000)
    # texto alternativo: base para interfaces acessíveis no front
    alt_text: Optional[str] = Field(default=None, max_length=300)


class PhotoOut(BaseModel):
    url: str
    alt_text: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def accept_plain_url(cls, value):
     
        if isinstance(value, str):
            return {"url": value}
        return value


# ---------- Schemas de Pet ----------

class PetCreate(BaseModel):
    """Schema para criação de anúncio."""

    type: PetType
    name: Optional[str] = Field(default=None, max_length=100)
    species: PetSpecies
    breed: Optional[str] = Field(default=None, max_length=120)
    age: Optional[int] = Field(default=None, ge=0, le=100)
    size: PetSize
    gender: PetGender
    city: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=4000)
    contact: Optional[str] = Field(default=None, max_length=300)
    photos: List[PhotoIn] = Field(default_factory=list, max_length=4)


class PetUpdate(BaseModel):
    """Schema para atualização parcial. Todos os campos são opcionais. Não permite trocar o autor."""

    type: Optional[PetType] = None
    name: Optional[str] = Field(default=None, max_length=100)
    species: Optional[PetSpecies] = None
    breed: Optional[str] = Field(default=None, max_length=120)
    age: Optional[int] = Field(default=None, ge=0, le=100)
    size: Optional[PetSize] = None
    gender: Optional[PetGender] = None
    city: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=4000)
    contact: Optional[str] = Field(default=None, max_length=300)
    photos: Optional[List[PhotoIn]] = Field(default=None, max_length=4)


class PetRead(BaseModel):
    """Schema de leitura PÚBLICO: sem o contato do anunciante."""

    id: int
    user_id: int
    type: PetType
    name: Optional[str] = None
    species: PetSpecies
    breed: Optional[str] = None
    age: Optional[int] = None
    size: PetSize
    gender: PetGender
    city: Optional[str] = None
    description: Optional[str] = None
    photos: List[PhotoOut] = Field(default_factory=list)
    status: PetStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PetOwnerRead(PetRead):
    """Para o dono do anúncio (GET /pets/me) e para exportação: inclui o próprio contato."""

    contact: Optional[str] = None


# ---------- Interações ----------

class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class CommentRead(BaseModel):
    id: int
    user_id: int
    pet_id: int
    content: str
    author_name: str
    created_at: datetime


class LikeStatus(BaseModel):
    liked: bool
    likes_count: int


# ---------- Categorias (carrossel de espécies) ----------

class CategoryRead(BaseModel):
    """
    Item do carrossel de espécies da tela inicial. Não há tabela de categorias:
    os itens derivam do enum `Pet.species`, garantindo que o carrossel e o
    filtro `GET /pets?species=` usem sempre o mesmo domínio.
    """

    key: PetSpecies  # valor a enviar em GET /pets?species={key}
    label: str  # rótulo em pt-BR (nome acessível do item do carrossel)
    icon: str  # emoji padrão; o app pode mapear `key` para o próprio asset de avatar
    available_count: int  # anúncios com status 'available' daquela espécie


# ---------- Notificações  ----------

class NotificationRead(BaseModel):
    id: int
    type: str
    reference_id: int
    message: str
    read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationPage(Page[NotificationRead]):
    unread_count: int = 0

# ---------- Artigos  ----------

class ArticleRead(BaseModel):
    id: int
    title: str
    content: str
    cover_url: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
class ArticleCreate(BaseModel):
    title: str
    content: str
    cover_url: Optional[str] = None


class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    cover_url: Optional[str] = None

# ---------- Moments ----------

class MomentCreate(BaseModel):
    """Schema para publicação de um momento. O autor vem do token."""
    photo_url: str
    alt_text: Optional[str] = None
    caption: Optional[str] = None


class MomentUpdate(BaseModel):
    """Schema para atualização parcial de um momento."""
    photo_url: Optional[str] = None
    alt_text: Optional[str] = None
    caption: Optional[str] = None


class MomentRead(BaseModel):
    """Schema de leitura de um momento."""
    id: int
    user_id: int
    author_name: Optional[str] = None
    photo_url: str
    alt_text: Optional[str] = None
    caption: Optional[str] = None
    created_at: datetime
    likes_count: int = 0          # contagem de curtidas
    liked_by_me: bool = False     # se o usuário autenticado curtiu

    model_config = ConfigDict(from_attributes=True)


class UploadRead(BaseModel):
    """Resposta do upload de imagem: URL pública para usar nos demais recursos."""
    id: int
    url: str
    content_type: str
    size: int