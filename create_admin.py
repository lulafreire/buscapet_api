"""
Cria um usuário administrador do BuscaPet.

Único caminho legítimo para criar administradores — o campo `admin` foi
removido do registro público.

Uso:
    python create_admin.py --name "Admin" --email admin@buscapet.com
A senha é solicitada de forma oculta.
"""

import argparse
import getpass

from sqlalchemy.orm import sessionmaker

from models import User, db
from security import hash_password


def main():
    parser = argparse.ArgumentParser(description="Cria um usuário administrador do BuscaPet.")
    parser.add_argument("--name", required=True, help="Nome do administrador")
    parser.add_argument("--email", required=True, help="E-mail (identificador único)")
    parser.add_argument("--password", help="Senha (se omitida, será solicitada de forma oculta)")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Senha do administrador: ")
    if len(password) < 8 or not any(c.isdigit() for c in password) or not any(c.isalpha() for c in password):
        raise SystemExit("A senha deve ter pelo menos 8 caracteres, com letras e números.")

    email = args.email.strip().lower()
    Session = sessionmaker(bind=db)
    session = Session()
    try:
        if session.query(User).filter(User.email == email).first():
            raise SystemExit("Já existe um usuário com este e-mail.")
        session.add(User(name=args.name, email=email, password_hash=hash_password(password), admin=True))
        session.commit()
        print(f"Administrador '{args.name}' criado com o e-mail {email}.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
