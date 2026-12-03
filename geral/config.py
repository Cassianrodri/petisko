from datetime import timedelta
import os
from pathlib import Path
import secrets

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


class Config:
    SECRET_KEY = get_secret_key("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = get_database_uri()
    LAYOUT_EDITOR_ENABLED = os.getenv(
        "LAYOUT_EDITOR_ENABLED",
        "",
    ).lower() in {"1", "true", "yes"}

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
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

    JWT_SECRET_KEY = get_secret_key("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)