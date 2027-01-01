from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    LargeBinary,
    Text,
    UniqueConstraint,
    create_engine,
    false,
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    Enum,
    event,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, relationship

from config import DATABASE_URL

# cria a conexão com o banco de dados — URL vem do config/.env,
# garantindo que aplicação, migrações e testes usem o mesmo banco.
if DATABASE_URL.startswith("sqlite"):
    db = create_engine(DATABASE_URL)
else:
    # PostgreSQL (Neon): valida conexões antes de reutilizá-las e recicla
    # conexões antigas — o compute do Neon suspende após inatividade e o
    # Render gratuito hiberna a instância.
    db = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)


# utiliza ON DELETE CASCADE na exclusão de contas.
@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def utc_now() -> datetime:
    """Timestamp padrão em UTC — registros ficam comparáveis entre fusos e ambientes."""
    return datetime.now(timezone.utc)


# cria a base do banco de dados
Base = declarative_base()

# cria as classes e tabelas no banco de dados

# User model
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    avatar_url = Column(String, nullable=True)
    admin = Column(Boolean, default=False)
    # True depois que o usuário salva o perfil pela primeira vez. Enquanto for
    # False, o app direciona o login para a tela de perfil.
    onboarding_completed = Column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    # incrementada a cada troca de senha: invalida todos os tokens emitidos antes
    token_version = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    # exclusão de conta em cascata — direito de eliminação (LGPD art. 18, VI)
    pets = relationship("Pet", cascade="all, delete-orphan", backref="user")
    interactions = relationship("Interaction", cascade="all, delete-orphan", backref="user")
    notifications = relationship("Notification", cascade="all, delete-orphan", backref="user")
    moments = relationship("Moment", cascade="all, delete-orphan", backref="user")
    images = relationship("UploadedImage", cascade="all, delete-orphan", backref="user")


# Pet Model
class Pet(Base):
    __tablename__ = "pets"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type = Column(Enum("adoption", "lost", "found", name="type"), nullable=False)
    name = Column(String, index=True)
    species = Column(Enum("dog", "cat", "bird", "other", name="species"), nullable=False)
    breed = Column(String)
    age = Column(Integer)
    size = Column(Enum("small", "medium", "large", name="size"), nullable=False)
    gender = Column(Enum("male", "female", name="gender"), nullable=False)
    city = Column(String, index=True)
    description = Column(Text)
    # contato do anunciante: NUNCA exposto em rotas públicas
    contact = Column(String)
    # lista de objetos {"url": ..., "alt_text": ...} — texto alternativo p/ leitores de tela
    photos = Column(JSON, nullable=True, default=list)
    status = Column(
        Enum("available", "adopted", "lost", "found", "resolved", name="status"),
        nullable=False,
        default="available",
    )
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)


# Interaction Model (comentários e curtidas — canal de contato in-app)
class Interaction(Base):
    __tablename__ = "interactions"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pet_id = Column(
        Integer, ForeignKey("pets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type = Column(Enum("like", "comment", name="interaction_type"), nullable=False)
    content = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)


# Notification Model (notificações in-app geradas por interações)
class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type = Column(Enum("like", "comment", name="notification_type"), nullable=False)
    reference_id = Column(Integer, nullable=False)  # id do anúncio referenciado
    message = Column(Text, nullable=False)
    read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)

# Article Model
class Article(Base):
    __tablename__ = "articles"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    cover_url = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


# Moment Model
class Moment(Base):
    __tablename__ = "moments"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    photo_url = Column(String, nullable=False)
    # descrição da foto para leitores de tela
    alt_text = Column(String, nullable=True)
    caption = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    @property
    def author_name(self) -> str | None:
        """Nome do autor, resolvido pela relação `user` (backref de User.moments)."""
        return self.user.name if self.user else None

# Moment Like Model
class MomentLike(Base):
    __tablename__ = "moment_likes"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    moment_id = Column(
        Integer, ForeignKey("moments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = Column(DateTime(timezone=True), default=utc_now)

    # Garante que um usuário só curta um momento uma vez
    __table_args__ = (
        UniqueConstraint("user_id", "moment_id", name="uq_moment_like_user_moment"),
    )


# Uploaded Image Model
class UploadedImage(Base):
    """Imagem enviada pela galeria e armazenada no banco (PostgreSQL/SQLite)."""

    __tablename__ = "images"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename = Column(String, nullable=True)
    content_type = Column(String, nullable=False)
    size = Column(Integer, nullable=False)
    data = Column(LargeBinary, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)

