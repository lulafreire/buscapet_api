"""
Suíte de testes da BuscaPet API — cobre as correções das Fases 1 a 5 do plano.
Substitui o antigo script tests.py (que continha um JWT fixo no código).
"""

from tests.conftest import register_and_login


# ---------- Fase 1: autenticação ----------

def test_register_and_login(client):
    auth = register_and_login(client)
    response = client.get("/users/me", headers=auth["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == auth["email"]
    assert body["admin"] is False


def test_register_ignores_admin_field(client):
    """Fase 1.4: o registro público não pode criar administradores."""
    import uuid

    email = f"{uuid.uuid4().hex[:12]}@buscapetest.com"
    response = client.post(
        "/auth/register",
        json={
            "name": "Tentativa Admin",
            "email": email,
            "password": "senha1234",
            "admin": True,  # campo ignorado pelo schema
        },
    )
    assert response.status_code == 200
    login = client.post("/auth/login", json={"email": email, "password": "senha1234"})
    me = client.get(
        "/users/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["admin"] is False


def test_login_wrong_password_returns_401(client):
    """Fase 1.5: credencial inválida é 401, não 400."""
    register_and_login(client, name="Outra Usuária")
    response = client.post(
        "/auth/login", json={"email": "inexistente@buscapetest.com", "password": "errada123"}
    )
    assert response.status_code == 401


def test_refresh_flow_and_token_types(client):
    """
    Fases 1.1 e 1.2: o refresh devolve um access token utilizável, e o
    refresh token NÃO pode ser usado como access token nas demais rotas.
    """
    auth = register_and_login(client)

    refreshed = client.get(
        "/auth/refresh", headers={"Authorization": f"Bearer {auth['refresh_token']}"}
    )
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    assert client.get("/users/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 200

    # refresh token usado como access token deve ser rejeitado
    misuse = client.get("/users/me", headers={"Authorization": f"Bearer {auth['refresh_token']}"})
    assert misuse.status_code == 401


def test_refresh_token_version_invalidated_after_password_change(client):
    """Fase 3.5: trocar a senha invalida os tokens antigos."""
    auth = register_and_login(client)

    updated = client.put(
        "/users/me",
        json={"password": "novasenha99", "current_password": "senha1234"},
        headers=auth["headers"],
    )
    assert updated.status_code == 200

    old_token = client.get("/users/me", headers=auth["headers"])
    assert old_token.status_code == 401

    relogin = client.post(
        "/auth/login", json={"email": auth["email"], "password": "novasenha99"}
    )
    assert relogin.status_code == 200


def test_update_me_requires_current_password(client):
    """Fase 1.7: trocar e-mail exige a senha atual."""
    auth = register_and_login(client)
    denied = client.put(
        "/users/me",
        json={"email": "novoteste@buscapetest.com", "current_password": "errada123"},
        headers=auth["headers"],
    )
    assert denied.status_code == 403

    allowed = client.put(
        "/users/me",
        json={"email": "novoteste@buscapetest.com", "current_password": "senha1234"},
        headers=auth["headers"],
    )
    assert allowed.status_code == 200
    assert allowed.json()["email"] == "novoteste@buscapetest.com"


# ---------- Fase 1/2: pets ----------

PET_PAYLOAD = {
    "type": "adoption",
    "name": "Rex",
    "species": "dog",
    "breed": "Vira-lata",
    "age": 2,
    "size": "medium",
    "gender": "male",
    "city": "São Paulo",
    "description": "Carinhoso e brincalhão.",
    "contact": "(11) 90000-0000",
    "photos": [
        {"url": "https://exemplo.com/rex.jpg", "alt_text": "Cachorro caramelo deitado no tapete"}
    ],
}


def test_create_pet_returns_201_with_object(client):
    """Fase 1.3: POST /pets retorna 201 com o anúncio criado (sem 500 pós-commit)."""
    auth = register_and_login(client)
    response = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    assert response.status_code == 201, response.text
    pet = response.json()
    assert pet["name"] == "Rex"
    assert pet["status"] == "available"


def test_public_pet_response_has_no_contact(client):
    """Fase 3.1: contato do anunciante não aparece nas rotas públicas."""
    auth = register_and_login(client)
    created = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    pet_id = created.json()["id"]

    detail = client.get(f"/pets/{pet_id}").json()
    assert "contact" not in detail

    listing = client.get("/pets").json()
    assert all("contact" not in pet for pet in listing["items"])


def test_admin_can_read_pet_contact(client, admin_auth):
    """Fase 3.1: apenas ADMIN acessa o contato; usuário comum recebe 403."""
    auth = register_and_login(client)
    created = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    pet_id = created.json()["id"]

    forbidden = client.get(f"/pets/{pet_id}/contact", headers=auth["headers"])
    assert forbidden.status_code == 403

    allowed = client.get(f"/pets/{pet_id}/contact", headers=admin_auth)
    assert allowed.status_code == 200
    assert allowed.json()["contact"] == PET_PAYLOAD["contact"]


def test_owner_sees_own_contact_in_my_pets(client):
    """Fase 3.1: o dono vê o próprio contato em GET /pets/me."""
    auth = register_and_login(client)
    client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    mine = client.get("/pets/me", headers=auth["headers"]).json()
    assert mine["total"] == 1
    assert mine["items"][0]["contact"] == PET_PAYLOAD["contact"]


def test_duplicate_pet_names_allowed(client):
    """Fase 2.1: dois pets podem ter o mesmo nome."""
    auth = register_and_login(client)
    first = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    second = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


def test_duplicate_user_names_allowed(client):
    """Fase 2.1: dois usuários podem ter o mesmo nome."""
    import uuid

    suffix = uuid.uuid4().hex[:8]
    first = client.post(
        "/auth/register",
        json={"name": "Maria", "email": f"maria1.{suffix}@buscapetest.com", "password": "senha1234"},
    )
    second = client.post(
        "/auth/register",
        json={"name": "Maria", "email": f"maria2.{suffix}@buscapetest.com", "password": "senha1234"},
    )
    assert first.status_code == 200
    assert second.status_code == 200


def test_status_resolved_for_lost_pet(client):
    """Fase 2.2: status 'resolved' agora é aceito pelo banco (antes: IntegrityError)."""
    auth = register_and_login(client)
    payload = {**PET_PAYLOAD, "type": "lost", "name": "Bidu"}
    created = client.post("/pets", json=payload, headers=auth["headers"])
    pet_id = created.json()["id"]

    resolved = client.patch(
        f"/pets/{pet_id}/status", json={"status": "resolved"}, headers=auth["headers"]
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"

    # 'adopted' não é válido para perdido/achado
    invalid = client.patch(
        f"/pets/{pet_id}/status", json={"status": "adopted"}, headers=auth["headers"]
    )
    assert invalid.status_code == 400


def test_update_pet_forbidden_for_other_user(client):
    auth = register_and_login(client, name="Autora")
    created = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    pet_id = created.json()["id"]

    other = register_and_login(client, name="Intrusa")
    response = client.put(
        f"/pets/{pet_id}", json={"description": "hackeado"}, headers=other["headers"]
    )
    assert response.status_code == 403


def test_pets_pagination(client):
    """Fase 5.5: listagem paginada com metadados (isolada por cidade única)."""
    import uuid

    auth = register_and_login(client)
    unique_city = f"Cidade {uuid.uuid4().hex[:8]}"
    for index in range(3):
        client.post(
            "/pets",
            json={**PET_PAYLOAD, "name": f"Pet {index}", "city": unique_city},
            headers=auth["headers"],
        )
    page_one = client.get("/pets", params={"city": unique_city, "page": 1, "size": 2}).json()
    assert page_one["total"] == 3
    assert len(page_one["items"]) == 2
    page_two = client.get("/pets", params={"city": unique_city, "page": 2, "size": 2}).json()
    assert len(page_two["items"]) == 1


# ---------- Fase 4: interações e notificações ----------

def test_comment_creates_notification_for_pet_owner(client):
    """Fase 4: comentar no anúncio notifica o autor; auto-comentário não notifica."""
    owner = register_and_login(client, name="Dono do Rex")
    created = client.post("/pets", json=PET_PAYLOAD, headers=owner["headers"])
    pet_id = created.json()["id"]

    # auto-comentário não notifica
    self_comment = client.post(
        f"/pets/{pet_id}/comments",
        json={"content": "Primeiro comentário!"},
        headers=owner["headers"],
    )
    assert self_comment.status_code == 201, self_comment.text
    self_notifications = client.get(
        "/users/me/notifications", headers=owner["headers"]
    ).json()
    assert self_notifications["total"] == 0

    # comentário de outro usuário notifica
    commenter = register_and_login(client, name="Interessada")
    comment = client.post(
        f"/pets/{pet_id}/comments",
        json={"content": "Olá! Ainda está disponível?"},
        headers=commenter["headers"],
    )
    assert comment.status_code == 201, comment.text
    assert comment.json()["author_name"] == "Interessada"

    notifications = client.get(
        "/users/me/notifications", headers=owner["headers"]
    ).json()
    assert notifications["total"] == 1
    assert notifications["unread_count"] == 1
    assert "Interessada" in notifications["items"][0]["message"]

    # comentário público lista sem dado sensível
    public = client.get(f"/pets/{pet_id}/comments").json()
    assert public["total"] == 2
    assert all("email" not in item for item in public["items"])


def test_like_toggle_and_notification(client):
    """Fase 4: curtir é toggle; curtida gera notificação; descurtir não."""
    owner = register_and_login(client, name="Dono")
    created = client.post("/pets", json=PET_PAYLOAD, headers=owner["headers"])
    pet_id = created.json()["id"]

    fan = register_and_login(client, name="Fã")
    first = client.post(f"/pets/{pet_id}/like", headers=fan["headers"])
    assert first.status_code == 200
    assert first.json() == {"liked": True, "likes_count": 1}

    second = client.post(f"/pets/{pet_id}/like", headers=fan["headers"])
    assert second.json() == {"liked": False, "likes_count": 0}

    notifications = client.get("/users/me/notifications", headers=owner["headers"]).json()
    assert notifications["total"] == 1  # só a curtida inicial notificou


def test_notifications_mark_read(client):
    owner = register_and_login(client, name="Dono2")
    created = client.post("/pets", json=PET_PAYLOAD, headers=owner["headers"])
    pet_id = created.json()["id"]
    fan = register_and_login(client, name="Fã2")
    client.post(f"/pets/{pet_id}/comments", json={"content": "oi!"}, headers=fan["headers"])

    read_all = client.patch("/users/me/notifications/read-all", headers=owner["headers"])
    assert read_all.status_code == 200

    notifications = client.get("/users/me/notifications", headers=owner["headers"]).json()
    assert notifications["unread_count"] == 0
    assert all(item["read"] for item in notifications["items"])


# ---------- Fase 2.3/3: LGPD ----------

def test_delete_account_cascades(client):
    """Fase 2.3: excluir a conta remove anúncios, comentários e notificações."""
    from sqlalchemy.orm import sessionmaker

    from models import Interaction, Notification, Pet, db

    owner = register_and_login(client, name="Conta a excluir")
    created = client.post("/pets", json=PET_PAYLOAD, headers=owner["headers"])
    pet_id = created.json()["id"]

    fan = register_and_login(client, name="Comentadora")
    client.post(f"/pets/{pet_id}/comments", json={"content": "oi"}, headers=fan["headers"])

    deleted = client.delete("/users/me", headers=owner["headers"])
    assert deleted.status_code == 200

    # anúncio sumiu com a conta
    assert client.get(f"/pets/{pet_id}").status_code == 404

    # comentários e notificações foram removidos em cascata no banco
    session = sessionmaker(bind=db)()
    try:
        assert session.query(Interaction).filter(Interaction.pet_id == pet_id).count() == 0
        assert session.query(Notification).filter(Notification.reference_id == pet_id).count() == 0
        assert session.query(Pet).filter(Pet.id == pet_id).count() == 0
    finally:
        session.close()

    # token antigo não serve mais
    assert client.get("/users/me", headers=owner["headers"]).status_code == 401


def test_export_my_data(client):
    """Fase 3.6: exportação completa dos dados do titular."""
    auth = register_and_login(client)
    client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])

    export = client.get("/users/me/export", headers=auth["headers"])
    assert export.status_code == 200
    data = export.json()
    assert data["profile"]["email"] == auth["email"]
    assert len(data["pets"]) == 1
    assert data["pets"][0]["contact"] == PET_PAYLOAD["contact"]
    assert "comments" in data and "notifications" in data and "moments" in data


def test_forgot_password_always_generic(client):
    """Fase 3.2: resposta idêntica para e-mail existente ou inexistente."""
    register_and_login(client)
    existing = client.post("/auth/forgot-password", json={"email": "maria1@buscapetest.com"})
    unknown = client.post("/auth/forgot-password", json={"email": "fantasma@buscapetest.com"})
    assert existing.status_code == 200
    assert unknown.status_code == 200
    assert existing.json() == unknown.json()


# ---------- Fase 5: acessibilidade ----------

def test_photos_keep_alt_text(client):
    """Fase 5.2: fotos persistem url + alt_text (texto para leitores de tela)."""
    auth = register_and_login(client)
    created = client.post("/pets", json=PET_PAYLOAD, headers=auth["headers"])
    photos = created.json()["photos"]
    assert photos[0]["url"] == PET_PAYLOAD["photos"][0]["url"]
    assert photos[0]["alt_text"] == "Cachorro caramelo deitado no tapete"


def test_errors_follow_rfc7807(client):
    """Fase 5.3: erros no formato problem+json, com title/status/detail/instance."""
    response = client.get("/pets/99999")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    for key in ("type", "title", "status", "detail", "instance"):
        assert key in body
    assert body["status"] == 404


def test_validation_error_problem_json(client):
    """Fase 5.3: erros de validação listam os campos inválidos."""
    auth = register_and_login(client)
    response = client.post("/pets", json={"type": "adoption"}, headers=auth["headers"])
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["title"] == "Requisição inválida"
    assert any(error["field"] == "species" for error in body["errors"])


def test_password_validation(client):
    """Fase 3.4: senha fraca (sem número) é rejeitada."""
    response = client.post(
        "/auth/register",
        json={"name": "Fraca", "email": "fraca@buscapetest.com", "password": "somenteletras"},
    )
    assert response.status_code == 422


# ---------- Categorias: carrossel de espécies (Opção B) ----------

def test_categories_carousel_lists_species_in_order(client):
    """Carrossel derivado do enum de espécies, na ordem das mais comuns."""
    response = client.get("/categories")
    assert response.status_code == 200
    categories = response.json()
    assert [category["key"] for category in categories] == ["dog", "cat", "bird", "other"]
    labels = {category["key"]: category["label"] for category in categories}
    assert labels == {"dog": "Cães", "cat": "Gatos", "bird": "Pássaros", "other": "Outros"}
    assert all("icon" in category and "available_count" in category for category in categories)


def test_categories_counts_match_available_ads(client):
    """O contador reflete os anúncios com status 'available' de cada espécie."""
    from sqlalchemy.orm import sessionmaker

    from models import Pet, db

    auth = register_and_login(client)
    client.post(
        "/pets", json={**PET_PAYLOAD, "species": "bird", "name": "Piu"}, headers=auth["headers"]
    )

    session = sessionmaker(bind=db)()
    try:
        expected_birds = (
            session.query(Pet)
            .filter(Pet.species == "bird", Pet.status == "available")
            .count()
        )
    finally:
        session.close()

    categories = client.get("/categories").json()
    bird = next(category for category in categories if category["key"] == "bird")
    assert bird["available_count"] == expected_birds
    assert bird["available_count"] >= 1


def test_species_filter_returns_only_chosen_species(client):
    """Fluxo do carrossel: tocar no avatar exibe apenas os anúncios da espécie."""
    auth = register_and_login(client)
    client.post(
        "/pets", json={**PET_PAYLOAD, "species": "cat", "name": "Mimi"}, headers=auth["headers"]
    )
    client.post(
        "/pets", json={**PET_PAYLOAD, "species": "bird", "name": "Loro"}, headers=auth["headers"]
    )

    cats = client.get("/pets", params={"species": "cat"}).json()
    assert cats["total"] >= 1
    assert all(pet["species"] == "cat" for pet in cats["items"])
    assert any(pet["name"] == "Mimi" for pet in cats["items"])


def test_species_filter_rejects_unknown_value(client):
    """Espécie fora do enum é rejeitada na validação (422), não retorna lista vazia."""
    response = client.get("/pets", params={"species": "lizard"})
    assert response.status_code == 422


# ---------- Artigos e Momentos ----------

def test_articles_admin_only_writing(client, admin_auth):
    """Artigos: leitura pública, mas criação/edição restritas a administradores."""
    forbidden = client.post(
        "/articles",
        json={"title": "Teste", "content": "Conteúdo"},
        headers=register_and_login(client)["headers"],
    )
    assert forbidden.status_code == 403

    created = client.post(
        "/articles",
        json={
            "title": "Guarda responsável",
            "content": "Antes de adotar, considere tempo, espaço e custo.",
            "cover_url": "https://exemplo.com/capa.jpg",
        },
        headers=admin_auth,
    )
    assert created.status_code == 200, created.text

    public_list = client.get("/articles").json()
    assert any(article["title"] == "Guarda responsável" for article in public_list)

    article_id = created.json()["id"]
    detail = client.get(f"/articles/{article_id}")
    assert detail.status_code == 200
    assert detail.json()["content"].startswith("Antes de adotar")

    updated = client.put(
        f"/articles/{article_id}",
        json={"content": "Texto atualizado."},
        headers=admin_auth,
    )
    assert updated.status_code == 200
    assert updated.json()["content"] == "Texto atualizado."

    deleted = client.delete(f"/articles/{article_id}", headers=admin_auth)
    assert deleted.status_code == 200
    assert client.get(f"/articles/{article_id}").status_code == 404


def test_moments_create_list_and_like_toggle(client):
    """Momentos: publicação autenticada, listagem pública com curtidas e toggle."""
    auth = register_and_login(client, name="Publicadora")
    created = client.post(
        "/moments",
        json={
            "photo_url": "https://exemplo.com/foto.jpg",
            "alt_text": "Cachorro brincando no parque",
            "caption": "Primeiro dia em casa!",
        },
        headers=auth["headers"],
    )
    assert created.status_code == 200, created.text
    assert created.json()["author_name"] == "Publicadora"
    moment_id = created.json()["id"]

    # listagem pública mostra o momento, com contagem zerada
    listing = client.get("/moments").json()
    mine = next(m for m in listing if m["id"] == moment_id)
    assert mine["likes_count"] == 0
    assert mine["liked_by_me"] is False
    assert mine["alt_text"] == "Cachorro brincando no parque"
    assert mine["author_name"] == "Publicadora"

    # curtir e descurtir (toggle)
    first = client.post(f"/moments/{moment_id}/like", headers=auth["headers"])
    assert first.json() == {"message": "Curtida atualizada.", "liked": True, "likes_count": 1}

    second = client.post(f"/moments/{moment_id}/like", headers=auth["headers"])
    assert second.json()["liked"] is False
    assert second.json()["likes_count"] == 0


def test_moments_update_delete_restricted_to_author(client):
    """Momentos: apenas o autor (ou admin) edita/remove a própria publicação."""
    author = register_and_login(client, name="Autora do momento")
    created = client.post(
        "/moments",
        json={"photo_url": "https://exemplo.com/foto2.jpg", "caption": "Passeio"},
        headers=author["headers"],
    )
    moment_id = created.json()["id"]

    intruder = register_and_login(client, name=" Intrusa")
    forbidden = client.put(
        f"/moments/{moment_id}",
        json={"caption": "hackeado"},
        headers=intruder["headers"],
    )
    assert forbidden.status_code == 403

    allowed = client.put(
        f"/moments/{moment_id}",
        json={"caption": "Passeio no parque"},
        headers=author["headers"],
    )
    assert allowed.status_code == 200
    assert allowed.json()["caption"] == "Passeio no parque"

    deleted = client.delete(f"/moments/{moment_id}", headers=author["headers"])
    assert deleted.status_code == 200
    listing = client.get("/moments").json()
    assert all(m["id"] != moment_id for m in listing)


# ---------- Uploads e onboarding ----------

def test_upload_image_requires_auth_and_returns_public_url(client):
    """Upload: autenticado, valida imagem e entrega URL pública acessível."""
    from urllib.parse import urlparse

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

    anonymous = client.post(
        "/uploads/image",
        files={"file": ("foto.png", png_bytes, "image/png")},
    )
    assert anonymous.status_code == 401

    auth = register_and_login(client, name="Fotógrafa")
    uploaded = client.post(
        "/uploads/image",
        files={"file": ("foto.png", png_bytes, "image/png")},
        headers=auth["headers"],
    )
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    assert body["content_type"] == "image/png"
    assert body["size"] == len(png_bytes)
    assert body["url"].endswith(f"/uploads/{body['id']}")

    path = urlparse(body["url"]).path
    served = client.get(path)
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"
    assert served.content == png_bytes

    invalid = client.post(
        "/uploads/image",
        files={"file": ("arquivo.txt", b"nao e imagem", "text/plain")},
        headers=auth["headers"],
    )
    assert invalid.status_code == 415


def test_onboarding_completed_after_profile_save(client):
    """Usuário novo fica pendente de onboarding até salvar o perfil."""
    auth = register_and_login(client, name="Novato")

    me = client.get("/users/me", headers=auth["headers"])
    assert me.status_code == 200
    assert me.json()["onboarding_completed"] is False

    updated = client.put(
        "/users/me",
        json={"name": "Novato Completo", "avatar_url": None},
        headers=auth["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["onboarding_completed"] is True
    assert updated.json()["avatar_url"] is None

    me_again = client.get("/users/me", headers=auth["headers"]).json()
    assert me_again["onboarding_completed"] is True
