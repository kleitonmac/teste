import argparse
import os
from typing import Any, Dict, List
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def configure_ssl_trust_store() -> None:
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass


configure_ssl_trust_store()

import requests
from dotenv import load_dotenv
from supabase import Client, create_client


MAX_CONTACTS_TO_SEND = 3
MESSAGE_TEMPLATE = "Olá, {name} tudo bem com você?"
DATABASE_URL_PLACEHOLDERS = ("[YOUR-PASSWORD]", "YOUR-PASSWORD", "SUA_SENHA")


def load_environment() -> Dict[str, str]:
    """Load and validate required environment variables."""
    load_dotenv()

    variables = [
        "DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "ZAPI_INSTANCE_ID",
        "ZAPI_TOKEN",
        "ZAPI_CLIENT_TOKEN",
    ]

    env = {variable: os.getenv(variable, "").strip() for variable in variables}

    missing_zapi_variables = [
        variable
        for variable in ["ZAPI_INSTANCE_ID", "ZAPI_TOKEN", "ZAPI_CLIENT_TOKEN"]
        if not env[variable]
    ]
    if missing_zapi_variables:
        raise EnvironmentError(
            "Variaveis de ambiente ausentes: " + ", ".join(missing_zapi_variables)
        )

    database_url = env["DATABASE_URL"]
    if database_url:
        if any(placeholder in database_url for placeholder in DATABASE_URL_PLACEHOLDERS):
            raise EnvironmentError(
                "DATABASE_URL ainda contem um placeholder de senha. "
                "Substitua pela senha real do banco Supabase no arquivo .env."
            )
    else:
        missing_supabase_variables = [
            variable for variable in ["SUPABASE_URL", "SUPABASE_KEY"] if not env[variable]
        ]
        if missing_supabase_variables:
            raise EnvironmentError(
                "Informe DATABASE_URL ou configure as variaveis: "
                + ", ".join(missing_supabase_variables)
            )

    if env["ZAPI_CLIENT_TOKEN"].startswith(("http://", "https://")):
        raise EnvironmentError(
            "ZAPI_CLIENT_TOKEN deve conter somente o Client-Token da Z-API, "
            "nao a URL de envio."
        )

    return env


def normalize_database_url(database_url: str) -> str:
    """Supabase Postgres requires SSL; add sslmode=require when omitted."""
    parsed_url = urlsplit(database_url)
    query_params = parse_qsl(parsed_url.query, keep_blank_values=True)

    if any(key.lower() == "sslmode" for key, _ in query_params):
        return database_url

    query = urlencode([*query_params, ("sslmode", "require")])
    return urlunsplit(
        (
            parsed_url.scheme,
            parsed_url.netloc,
            parsed_url.path,
            query,
            parsed_url.fragment,
        )
    )


def get_supabase_client(env: Dict[str, str]) -> Client:
    return create_client(env["SUPABASE_URL"], env["SUPABASE_KEY"])


def fetch_contacts(supabase_client: Client) -> List[Dict[str, Any]]:
    return fetch_contacts_from_supabase(supabase_client)


def fetch_contacts_from_supabase(supabase_client: Client) -> List[Dict[str, Any]]:
    response = supabase_client.table("contacts").select("id,name,phone").execute()

    return response.data or []


def fetch_contacts_from_database(database_url: str) -> List[Dict[str, Any]]:
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as error:
        raise EnvironmentError(
            "Dependencia ausente para conexao direta com Postgres. "
            "Execute: pip install -r requirements.txt"
        ) from error

    query = "select id, name, phone from contacts order by id"

    with psycopg.connect(
        normalize_database_url(database_url),
        connect_timeout=30,
        row_factory=dict_row,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]


def fetch_contacts_from_env(env: Dict[str, str]) -> List[Dict[str, Any]]:
    if env["DATABASE_URL"]:
        print("Buscando contatos no Supabase via Postgres direto...")
        return fetch_contacts_from_database(env["DATABASE_URL"])

    print("Buscando contatos no Supabase via API...")
    supabase_client = get_supabase_client(env)
    return fetch_contacts_from_supabase(supabase_client)


def build_message(contact_name: str) -> str:
    return MESSAGE_TEMPLATE.format(name=contact_name.strip())


def send_message_zapi(env: Dict[str, str], phone: str, message: str) -> Dict[str, Any]:
    url = (
        "https://api.z-api.io/instances/"
        f"{env['ZAPI_INSTANCE_ID']}/token/{env['ZAPI_TOKEN']}/send-text"
    )
    headers = {
        "Client-Token": env["ZAPI_CLIENT_TOKEN"],
        "Content-Type": "application/json",
    }
    payload = {
        "phone": phone,
        "message": message,
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()

    try:
        return response.json() if response.content else {}
    except ValueError:
        return {}


def get_valid_unique_contacts(
    contacts: List[Dict[str, Any]], max_contacts: int = MAX_CONTACTS_TO_SEND
) -> List[Dict[str, str]]:
    valid_contacts = []
    used_phones = set()

    for contact in contacts:
        name = str(contact.get("name") or "").strip()
        phone = str(contact.get("phone") or "").strip()

        if not name or not phone:
            print(
                f"Contato ignorado por dados incompletos: id={contact.get('id')}, "
                f"name={name or 'vazio'}, phone={phone or 'vazio'}"
            )
            continue

        if phone in used_phones:
            print(f"Contato ignorado por telefone duplicado: {phone}")
            continue

        valid_contacts.append({"name": name, "phone": phone})
        used_phones.add(phone)

        if len(valid_contacts) == max_contacts:
            break

    return valid_contacts


def mask_phone(phone: str) -> str:
    clean_phone = str(phone or "").strip()
    if len(clean_phone) <= 4:
        return "****"

    return f"****{clean_phone[-4:]}"


def format_request_error(error: requests.RequestException) -> str:
    response = getattr(error, "response", None)
    if response is None:
        return error.__class__.__name__

    return f"{error.__class__.__name__} status={response.status_code}"


def print_contacts(contacts: List[Dict[str, Any]]) -> None:
    if not contacts:
        print("Nenhum contato encontrado.")
        return

    for contact in contacts:
        print(
            f"id={contact.get('id')} "
            f"name={contact.get('name')} "
            f"phone={mask_phone(str(contact.get('phone') or ''))}"
        )


def run(list_contacts: bool = False) -> None:
    try:
        env = load_environment()
        contacts = fetch_contacts_from_env(env)
        print(f"Contatos encontrados: {len(contacts)}")

        if list_contacts:
            print_contacts(contacts)
            print("Processo finalizado sem envio de mensagens.")
            return

        contacts_to_send = get_valid_unique_contacts(contacts)
        print(f"Contatos validos para envio: {len(contacts_to_send)}")

        if not contacts_to_send:
            print("Nenhum contato valido encontrado para envio.")
            print("Processo finalizado.")
            return

        sent_count = 0
        error_count = 0

        for contact in contacts_to_send:
            message = build_message(contact["name"])

            try:
                send_message_zapi(env, contact["phone"], message)
                sent_count += 1
                print(
                    f"Mensagem enviada para {contact['name']} "
                    f"({mask_phone(contact['phone'])})"
                )
            except requests.RequestException as error:
                error_count += 1
                print(
                    f"Erro ao enviar mensagem para {contact['name']} "
                    f"({mask_phone(contact['phone'])}): {format_request_error(error)}"
                )

        print(f"Mensagens enviadas: {sent_count}")
        print(f"Erros de envio: {error_count}")
        print("Processo finalizado.")
    except Exception as error:
        print(f"Erro no processo: {error}")
        print("Processo finalizado com erro.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Le contatos do Supabase e envia mensagens via Z-API."
    )
    parser.add_argument(
        "--list-contacts",
        action="store_true",
        help="Consulta a tabela contacts e lista os contatos sem enviar mensagens.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run(list_contacts=args.list_contacts)
