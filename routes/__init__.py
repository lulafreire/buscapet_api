from .auth_routes import router as auth_router
from .users_routes import router as users_router
from .pets_routes import router as pets_router
from .interactions_routes import router as interactions_router
from .notifications_routes import router as notifications_router
from .articles_routes import router as articles_router
from .categories_routes import router as categories_router
from .moments_routes import router as moments_router
from .uploads_routes import router as uploads_router

all_routers = [
    auth_router,
    users_router,
    pets_router,
    interactions_router,
    notifications_router,
    articles_router,
    categories_router,
    moments_router,
    uploads_router
]