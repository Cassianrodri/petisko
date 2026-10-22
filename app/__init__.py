from flask import Flask, abort, render_template
from config import Config
from .extt import db, migrate, jwt, cors

from app.modelo.usuario import Usuario
from app.modelo.pet import Pet
from app.modelo.veterinario import Veterinario
from app.modelo.petshop import PetShop
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.vacina import Vacina
from app.modelo.consulta import Consulta
from app.modelo.notificacao import Notificacao
from app.modelo.artigo import Artigo
from app.modelo.acesso_pet import AcessoPet

from app.rota.usuarios import usuario_bp
from app.rota.pets import pets_bp
from app.rota.auth import auth_bp
from app.rota.artigos import artigos_bp
from app.rota.veterinarios import veterinarios_bp
from app.rota.petshops import petshops_bp
from app.rota.animais_perdidos import animais_perdidos_bp
from app.rota.acessos_pets import acessos_pets_bp
from app.rota.consultas import consultas_bp
from app.rota.vacinas import vacinas_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app)

    app.register_blueprint(usuario_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(pets_bp)
    app.register_blueprint(artigos_bp)
    app.register_blueprint(veterinarios_bp)
    app.register_blueprint(petshops_bp)
    app.register_blueprint(animais_perdidos_bp)
    app.register_blueprint(acessos_pets_bp)
    app.register_blueprint(consultas_bp)
    app.register_blueprint(vacinas_bp)


    @app.route("/")
    def inicio():
        return render_template("index.html")

    @app.route("/<pagina>.html")
    def pagina(pagina):
        template = f"{pagina}.html"
        if template not in app.jinja_env.list_templates():
            abort(404)
        return render_template(template)

    return app