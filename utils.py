from sqlalchemy.orm import Query


def paginate(query: Query, page: int, size: int) -> dict:
    """
    Aplica paginação a uma query (já filtrada e ordenada pelo chamador) e monta
    os metadados usados no envelope `Page`.
    """
    total = query.count()
    items = query.offset((page - 1) * size).limit(size).all()
    return {"items": items, "page": page, "size": size, "total": total}
