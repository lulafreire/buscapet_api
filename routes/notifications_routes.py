from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from dependencies import open_session, verify_access_token
from models import Notification, User
from schemas import NotificationPage, NotificationRead
from utils import paginate

# Notificações in-app geradas por interações nos anúncios do usuário.
# As rotas ficam sob /users/me/notifications para deixarem claro o escopo "minha conta".
router = APIRouter(tags=["Notifications"])


@router.get(
    "/users/me/notifications",
    response_model=NotificationPage,
    summary="Minhas notificações",
)
async def list_my_notifications(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    """
    Lista as notificações do usuário logado (mais recentes primeiro),
    com metadados de paginação e o contador de não lidas.
    """
    query = (
        session.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    result = paginate(query, page, size)
    unread_count = (
        session.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.read.is_(False))
        .count()
    )
    return {**result, "unread_count": unread_count}


@router.patch(
    "/users/me/notifications/read-all",
    summary="Marca todas as notificações como lidas",
)
async def mark_all_notifications_read(
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """Marca todas as notificações do usuário como lidas."""
    updated = (
        session.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.read.is_(False))
        .update({"read": True}, synchronize_session=False)
    )
    session.commit()
    return {"message": f"{updated} notificação(ões) marcada(s) como lida(s)."}


@router.patch(
    "/users/me/notifications/{notification_id}/read",
    response_model=NotificationRead,
    summary="Marca uma notificação como lida",
)
async def mark_notification_read(
    notification_id: int,
    session: Session = Depends(open_session),
    current_user: User = Depends(verify_access_token),
):
    """Marca uma notificação específica do usuário como lida."""
    notification = (
        session.query(Notification)
        .filter(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,  # só as próprias notificações
        )
        .first()
    )
    if not notification:
        raise HTTPException(status_code=404, detail="Notificação não encontrada.")

    notification.read = True
    session.commit()
    session.refresh(notification)
    return notification
