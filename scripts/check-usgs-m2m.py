"""Testa a autenticação oficial M2M sem baixar dados nem imprimir credenciais."""

import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values

API = "https://m2m.cr.usgs.gov/api/api/json/stable/"


def main() -> int:
    credentials = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    username = credentials.get("USGS_USERNAME")
    token = credentials.get("USGS_TOKEN")
    if not username or not token:
        print("Preencha USGS_USERNAME e USGS_TOKEN no .env local.")
        return 2

    try:
        with httpx.Client(base_url=API, timeout=20, follow_redirects=False) as client:
            response = client.post("login-token", json={"username": username, "token": token})
            if not response.is_success:
                print(f"O USGS respondeu HTTP {response.status_code} no login-token.")
                return 1
            data = response.json()
            if (
                not isinstance(data, dict)
                or data.get("errorCode")
                or not isinstance(data.get("data"), str)
                or not data["data"]
            ):
                print("A API M2M não retornou uma chave de sessão. Confira o token e o acesso M2M.")
                return 1
            session_key = data["data"]
            try:
                response = client.post(
                    "permissions", headers={"X-Auth-Token": session_key}, json={}
                )
                body = response.json() if response.is_success else {}
                if (
                    not isinstance(body, dict)
                    or body.get("errorCode")
                    or not isinstance(body.get("data"), list)
                ):
                    print("Login M2M confirmado. A consulta de permissões não pôde ser confirmada.")
                    return 1
                allowed = "download" in body["data"]
                print(
                    f"Login M2M confirmado. Permissão de download: {'sim' if allowed else 'não'}."
                )
                return 0 if allowed else 1
            finally:
                try:
                    client.post("logout", headers={"X-Auth-Token": session_key}, json={})
                except httpx.HTTPError:
                    print("Não foi possível confirmar o encerramento da sessão M2M.")
    except (httpx.HTTPError, ValueError):
        print("Não foi possível obter uma resposta válida da API M2M.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
