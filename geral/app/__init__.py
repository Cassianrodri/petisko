from pathlib import Path
import sys

from flask import Flask, abort, jsonify, render_template, send_from_directory
from sqlalchemy import inspect
from config import Config, validate_production_config
from .extt import db, migrate, jwt, cors

from app.modelo.usuario import Usuario
from app.modelo.pet import Pet
from app.modelo.petshop import PetShop
from app.modelo.catalogo_estabelecimento_override import (
    CatalogoEstabelecimentoOverride,
)
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.denuncia_animal_perdido import DenunciaAnimalPerdido
from app.modelo.vacina import Vacina
from app.modelo.alergia import Alergia
from app.modelo.consulta_responsavel import ConsultaResponsavel
from app.modelo.notificacao import Notificacao
from app.modelo.notificacao_entrega import NotificacaoEntrega
from app.modelo.push_subscription import PushSubscription
from app.modelo.token_recuperacao_senha import TokenRecuperacaoSenha
from app.modelo.artigo import Artigo
from app.modelo.acesso_pet import AcessoPet

from app.rota.usuarios import usuario_bp
from app.rota.pets import pets_bp
from app.rota.auth import auth_bp
from app.rota.artigos import artigos_bp
from app.rota.petshops import petshops_bp
from app.rota.animais_perdidos import animais_perdidos_bp
from app.rota.acessos_pets import acessos_pets_bp
from app.rota.consultas import consultas_bp
from app.rota.vacinas import vacinas_bp
from app.rota.notificacoes import notificacoes_bp
from app.rota.alergias import alergias_bp
from app.rota.suporte import suporte_bp
from app.rota.admin import admin_bp
from app.servico.notificacoes_agendadas import processar_lembretes_agendados

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    validate_production_config(app.config)

    upload_folder = Path(
        app.config.get("UPLOAD_FOLDER") or Path(app.instance_path) / "uploads"
    )
    app.config["UPLOAD_FOLDER"] = str(upload_folder)
    app.config["PET_UPLOAD_FOLDER"] = app.config.get(
        "PET_UPLOAD_FOLDER"
    ) or str(upload_folder / "pets")
    app.config["PETSHOP_UPLOAD_FOLDER"] = app.config.get(
        "PETSHOP_UPLOAD_FOLDER"
    ) or str(upload_folder / "petshops")

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, origins=app.config["CORS_ORIGINS"])

    if (
        app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:")
        and "db" not in sys.argv[1:]
    ):
        with app.app_context():
            if not inspect(db.engine).get_table_names():
                db.create_all()

    app.register_blueprint(usuario_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(pets_bp)
    app.register_blueprint(artigos_bp)
    app.register_blueprint(petshops_bp)
    app.register_blueprint(animais_perdidos_bp)
    app.register_blueprint(acessos_pets_bp)
    app.register_blueprint(consultas_bp)
    app.register_blueprint(vacinas_bp)
    app.register_blueprint(notificacoes_bp)
    app.register_blueprint(alergias_bp)
    app.register_blueprint(suporte_bp)
    app.register_blueprint(admin_bp)
    if app.config["LAYOUT_EDITOR_ENABLED"]:
        from app.rota.dev_layout_editor import dev_layout_editor_bp

        app.register_blueprint(dev_layout_editor_bp)

    @app.cli.command("processar-notificacoes")
    def processar_notificacoes():
        """Envia confirmações pendentes e lembretes de agendamentos."""
        confirmacoes, lembretes = processar_lembretes_agendados()
        print(
            f"Confirmações verificadas: {confirmacoes}; "
            f"lembretes verificados: {lembretes}."
        )

    @app.errorhandler(413)
    def arquivo_muito_grande(_erro):
        return jsonify({"erro": "A foto deve ter no máximo 5 MB."}), 413


    @app.route("/")
    def inicio():
        return render_template("index.html")

    @app.route("/service-worker.js")
    def service_worker():
        response = send_from_directory(
            app.static_folder,
            "service-worker.js",
            mimetype="application/javascript",
        )
        response.headers["Service-Worker-Allowed"] = "/"
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.route("/<pagina>.html")
    def pagina(pagina):
        template = f"{pagina}.html"
        if template not in app.jinja_env.list_templates():
            abort(404)
        return render_template(template)

    return app