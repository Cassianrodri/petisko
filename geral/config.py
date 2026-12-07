from datetime import timedelta
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

load_dotenv(Path(__file__).resolve().parent / ".env")


def get_secret_key(variable_name):
    secret = os.getenv(variable_name)
    if secret:
        return secret

    if os.getenv("APP_ENV", "development").lower() == "production":
        raise RuntimeError(
            f"Configure {variable_name} in the production environment."
        )

    return secrets.token_urlsafe(48)


def get_database_uri():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        url = make_url(database_url)
        driver_names = {
            "mysql": "mysql+mysqlconnector",
            "mysql+mysqldb": "mysql+mysqlconnector",
            "postgres": "postgresql+psycopg",
            "postgresql": "postgresql+psycopg",
            "postgresql+psycopg2": "postgresql+psycopg",
        }
        if url.drivername in driver_names:
            url = url.set(drivername=driver_names[url.drivername])
        return url.render_as_string(hide_password=False)

    required_variables = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    configured_variables = [
        name for name in required_variables if os.getenv(name)
    ]
    missing_variables = [
        name for name in required_variables if not os.getenv(name)
    ]

    if configured_variables and missing_variables:
        raise RuntimeError(
            "Configure DATABASE_URL or the following variables: "
            + ", ".join(missing_variables)
        )

    if not configured_variables or os.getenv("DB_HOST").lower() in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        database_path = (
            Path(__file__).resolve().parent
            / "app"
            / "instance"
            / "petisko.sqlite3"
        )
        database_path.parent.mkdir(parents=True, exist_ok=True)
        return URL.create(
            drivername="sqlite",
            database=str(database_path),
        ).render_as_string(hide_password=False)

    url = URL.create(
        drivername="mysql+mysqlconnector",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME"),
    )
    return url.render_as_string(hide_password=False)


def validate_production_config(config):
    app_env = config.get("APP_ENV", "development").lower()
    if app_env not in {"development", "production"}:
        raise RuntimeError("APP_ENV deve ser 'development' ou 'production'.")

    if app_env != "production":
        return

    required_secrets = {
        "SECRET_KEY": "chave-desenvolvimento-petisko",
        "JWT_SECRET_KEY": "chave-jwt-desenvolvimento-petisko",
    }
    for name, development_value in required_secrets.items():
        value = config.get(name)
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) < 32
            or value == development_value
        ):
            raise RuntimeError(
                f"{name} deve ser definido com um segredo de pelo menos "
                "32 caracteres em produção."
            )
    if config["SECRET_KEY"] == config["JWT_SECRET_KEY"]:
        raise RuntimeError(
            "Use segredos diferentes para SECRET_KEY e JWT_SECRET_KEY."
        )

    if not config.get("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL é obrigatório em produção.")
    if make_url(config["SQLALCHEMY_DATABASE_URI"]).get_backend_name() == "sqlite":
        raise RuntimeError("SQLite não pode ser usado em produção.")
    if not config.get("UPLOAD_FOLDER"):
        raise RuntimeError(
            "UPLOAD_FOLDER deve apontar para um volume persistente em produção."
        )
    if not config.get("PETISKO_ADMIN_PASSWORD"):
        raise RuntimeError(
            "PETISKO_ADMIN_PASSWORD deve ser configurada em produção."
        )

    origins = config.get("CORS_ORIGINS") or []
    if not origins or "*" in origins:
        raise RuntimeError(
            "Configure CORS_ORIGINS com as origens HTTPS do site em produção."
        )
    for origin in origins:
        parsed_origin = urlsplit(origin)
        if (
            parsed_origin.scheme != "https"
            or not parsed_origin.netloc
            or parsed_origin.path not in {"", "/"}
            or parsed_origin.query
            or parsed_origin.fragment
        ):
            raise RuntimeError(
                "Cada origem em CORS_ORIGINS deve ser uma origem HTTPS, "
                "sem caminho."
            )

    if config.get("LAYOUT_EDITOR_ENABLED"):
        raise RuntimeError(
            "LAYOUT_EDITOR_ENABLED não pode estar ativo em produção."
        )


class Config:
    APP_ENV = os.getenv("APP_ENV", "development").lower()
    DATABASE_URL = os.getenv("DATABASE_URL")
    SECRET_KEY = get_secret_key("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = get_database_uri()
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "*" if APP_ENV != "production" else "",
        ).split(",")
        if origin.strip()
    ]
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER")
    LAYOUT_EDITOR_ENABLED = os.getenv(
        "LAYOUT_EDITOR_ENABLED",
        "",
    ).lower() in {"1", "true", "yes"}

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    BREVO_API_KEY = os.getenv("BREVO_API_KEY")
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv(
        "SMTP_USERNAME",
        "helenajoliess@gmail.com",
    )
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL") or SMTP_USERNAME
    SUPPORT_EMAIL = os.getenv(
        "SUPPORT_EMAIL",
        "petiskosuporte@gmail.com",
    )
    PETISKO_ADMIN_EMAIL = os.getenv(
        "PETISKO_ADMIN_EMAIL",
        "petiskosuporte@gmail.com",
    ).strip().lower()
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY")
    VAPID_SUBJECT = os.getenv(
        "VAPID_SUBJECT",
        "mailto:petiskosuporte@gmail.com",
    )
    WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
    WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    WHATSAPP_TEMPLATE_NAME = os.getenv(
        "WHATSAPP_TEMPLATE_NAME",
        "petisko_notificacao",
    )
    WHATSAPP_TEMPLATE_LANGUAGE = os.getenv(
        "WHATSAPP_TEMPLATE_LANGUAGE",
        "pt_BR",
    )
    WHATSAPP_GRAPH_API_VERSION = os.getenv(
        "WHATSAPP_GRAPH_API_VERSION",
        "v22.0",
    )
    PETISKO_ADMIN_PASSWORD = os.getenv("PETISKO_ADMIN_PASSWORD")

    JWT_SECRET_KEY = get_secret_key("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
