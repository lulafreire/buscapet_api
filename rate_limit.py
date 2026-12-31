import os

from slowapi import Limiter
from slowapi.util import get_remote_address

# Limita as tentativas nas rotas de autenticação por IP:
# protege contra "brute force" de senha e enumeração de cadastros.
limiter = Limiter(key_func=get_remote_address)

AUTH_RATE_LIMIT = os.getenv("AUTH_RATE_LIMIT", "10/minute")
