from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy.orm import Session

from config import PUBLIC_BASE_URL, UPLOAD_MAX_BYTES
from dependencies import open_session, verify_access_token
from models import UploadedImage, User
from schemas import UploadRead

router = APIRouter(prefix="/uploads", tags=["Uploads"])


def _detect_image_type(data: bytes) -> str | None:
    """Identifica o formato real pelos magic bytes, sem confiar só no header."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (
            b"heic",
            b"heix",
            b"hevc",
            b"hevx",
            b"mif1",
            b"msf1",
            b"heif",
        ):
            return "image/heic"
    return None


def _public_base_url(request: Request) -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL

    base = str(request.base_url).rstrip("/")
    forwarded_proto = (
        request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    )
    if forwarded_proto in {"http", "https"}:
        base = f"{forwarded_proto}://{base.split('://', 1)[-1]}"

    hostname = request.url.hostname or ""
    if base.startswith("http://") and (
        hostname.endswith("onrender.com") or forwarded_proto == "https"
    ):
        base = "https://" + base[len("http://") :]

    return base


@router.post(
    "/image",
    response_model=UploadRead,
    status_code=status.HTTP_201_CREATED,
    summary="Envia uma imagem da galeria",
)
async def upload_image(
    request: Request,
    file: UploadFile = File(..., description="Arquivo de imagem (JPG, PNG, GIF, WebP ou HEIC)"),
    session: Session = Depends(open_session),
    user: User = Depends(verify_access_token),
):
    """
    Recebe uma imagem via multipart/form-data (campo `file`), valida formato e
    tamanho e armazena no banco de dados. Devolve a URL pública para ser usada em
    `photos[].url`, `photo_url` ou `avatar_url`.
    """
    data = await file.read(UPLOAD_MAX_BYTES + 1)

    if not data:
        raise HTTPException(status_code=400, detail="Arquivo de imagem vazio.")

    if len(data) > UPLOAD_MAX_BYTES:
        max_mb = UPLOAD_MAX_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"A imagem deve ter no máximo {max_mb:g} MB.",
        )

    content_type = _detect_image_type(data)
    if not content_type:
        raise HTTPException(
            status_code=415,
            detail="Formato de imagem não suportado. Envie JPG, PNG, GIF, WebP ou HEIC.",
        )

    image = UploadedImage(
        user_id=user.id,
        filename=(file.filename or "imagem")[:255],
        content_type=content_type,
        size=len(data),
        data=data,
    )
    session.add(image)
    session.commit()
    session.refresh(image)

    base = _public_base_url(request)
    return UploadRead(
        id=image.id,
        url=f"{base}/uploads/{image.id}",
        content_type=image.content_type,
        size=image.size,
    )


@router.get(
    "/{image_id}",
    summary="Retorna a imagem armazenada",
)
def get_image(
    image_id: int,
    session: Session = Depends(open_session),
):
    """Entrega pública da imagem enviada, com cache longo por ser imutável."""
    image = session.query(UploadedImage).filter(UploadedImage.id == image_id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")

    return Response(
        content=image.data,
        media_type=image.content_type,
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "Content-Disposition": f'inline; filename="imagem-{image.id}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
