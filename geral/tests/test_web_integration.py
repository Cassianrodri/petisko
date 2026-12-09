import json
import os
import re
import runpy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from io import BytesIO
from unittest.mock import patch

from sqlalchemy import inspect
from sqlalchemy.engine import make_url
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import create_app
from app.catalogo_estabelecimentos import CATALOGO_ESTABELECIMENTOS
from app.extt import db
from app.modelo.catalogo_estabelecimento_override import (
    CatalogoEstabelecimentoOverride,
)
from app.modelo.pet import Pet
from app.modelo.petshop import PetShop
from app.modelo.notificacao import Notificacao
from app.modelo.notificacao_entrega import NotificacaoEntrega
from app.modelo.push_subscription import PushSubscription
from app.modelo.token_recuperacao_senha import TokenRecuperacaoSenha
from app.modelo.usuario import Usuario
from app.modelo.vacina import Vacina
from config import (
    Config,
    get_database_uri,
    get_secret_key,
    validate_production_config,
)


class PinterestColumnCounter(HTMLParser):
    def __init__(self):
        super().__init__()
        self.card_counts = []
        self.active_column = None
        self.column_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag != "div":
            return
        classes = dict(attrs).get("class", "").split()
        if "pinterest-column" in classes:
            self.card_counts.append(0)
            self.active_column = len(self.card_counts) - 1
            self.column_depth = 1
        elif self.active_column is not None:
            self.column_depth += 1
            if "pinterest-card" in classes:
                self.card_counts[self.active_column] += 1

    def handle_endtag(self, tag):
        if tag == "div" and self.active_column is not None:
            self.column_depth -= 1
            if self.column_depth == 0:
                self.active_column = None


class WebIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (
            patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite://"),
            patch.object(Config, "LAYOUT_EDITOR_ENABLED", False),
        ):
            cls.app = create_app()

        cls.app.config.update(
            TESTING=True,
            PETISKO_ADMIN_PASSWORD="senha-admin-teste",
        )
        cls.client = cls.app.test_client()
        with cls.app.app_context():
            db.create_all()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.drop_all()
            db.engine.dispose()

    def setUp(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()

    def criar_conta(self, email):
        cadastro = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": email.split("@", maxsplit=1)[0],
                "email": email,
                "senha": "senha-segura",
            },
        )
        self.assertEqual(cadastro.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            json={"email": email, "senha": "senha-segura"},
        )
        self.assertEqual(login.status_code, 200)
        return {
            "Authorization": f"Bearer {login.get_json()['access_token']}"
        }

    def criar_admin(self):
        login = self.client.post(
            "/api/auth/login",
            json={
                "email": "petiskosuporte@gmail.com",
                "senha": "senha-admin-teste",
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.get_json()["usuario"]["tipo"], "admin")
        return {
            "Authorization": f"Bearer {login.get_json()['access_token']}"
        }

    def petshops_persistidos_no_mapa(self):
        response = self.client.get("/api/petshops/mapa")
        self.assertEqual(response.status_code, 200)
        return [
            petshop
            for petshop in response.get_json()
            if isinstance(petshop["id"], int)
        ]

    def test_run_script_listens_on_network_interface_and_configured_port(self):
        with (
            patch.dict(os.environ, {"PORT": "8080", "FLASK_DEBUG": "0"}),
            patch("threading.Thread.start"),
            patch("flask.app.Flask.run") as flask_run,
        ):
            runpy.run_path("run.py", run_name="__main__")

        flask_run.assert_called_once_with(
            host="0.0.0.0",
            port=8080,
            debug=False,
            use_reloader=False,
        )

    def test_developer_visual_editor_is_disabled_by_default(self):
        response = self.client.get("/__dev/layout-editor")
        self.assertEqual(response.status_code, 404)

    def test_tips_search_data_and_deep_link_are_served(self):
        with self.client.get("/static/data/dicas.json") as response:
            self.assertEqual(response.status_code, 200)
            dicas = response.get_json()
        self.assertEqual(len(dicas), 80)
        self.assertIn("Nutrição", dicas[0]["titulo"])
        self.assertIn("Chocolate", dicas[0]["conteudo"])

        home_page = self.client.get("/")
        self.assertEqual(home_page.status_code, 200)
        dica_ids = {dica["id"] for dica in dicas}
        homepage_dica_ids = (1, 21, 41, 61, 3, 22, 43, 62)
        for dica_id in homepage_dica_ids:
            self.assertIn(dica_id, dica_ids)
            self.assertIn(
                f'href="dicas.html?dica={dica_id}"'.encode(),
                home_page.data,
            )

        tips_page = self.client.get("/dicas.html")
        self.assertEqual(tips_page.status_code, 200)
        self.assertIn(b"/static/data/dicas.json", tips_page.data)
        self.assertIn(
            b"URLSearchParams(window.location.search).get('dica')",
            tips_page.data,
        )

    def test_all_html_templates_are_served(self):
        home_page = self.client.get("/")
        self.assertEqual(home_page.status_code, 200)
        self.assertIn(b"30000", home_page.data)
        self.assertIn(b"mapaPetshopsHome", home_page.data)
        self.assertIn(b"home-site-header", home_page.data)
        self.assertIn(b"z-index: 1031", home_page.data)
        self.assertIn(b"/api/petshops/mapa", home_page.data)
        self.assertIn(b"buscarCepPetshopsHome", home_page.data)
        self.assertIn(b"PETiskoLocation.buscarPorCep", home_page.data)
        self.assertNotIn(b"navigator.geolocation", home_page.data)
        self.assertIn(b'id="animaisPerdidosHome"', home_page.data)
        self.assertIn(b'PETiskoAPI.request("/api/animais-perdidos")', home_page.data)
        self.assertIn(b"animal.pode_excluir", home_page.data)
        self.assertIn(b"PETiskoAPI.share", home_page.data)
        self.assertIn(b"Compartilhar", home_page.data)
        self.assertIn(b"EXEMPLO", home_page.data)
        self.assertNotIn(b"chat.html", home_page.data)
        self.assertEqual(self.client.get("/chat.html").status_code, 404)
        pinterest_columns = PinterestColumnCounter()
        pinterest_columns.feed(home_page.get_data(as_text=True))
        self.assertEqual(pinterest_columns.card_counts, [4, 4])

        self.assertIn(b"tiles.openfreemap.org/styles/liberty", home_page.data)
        with self.client.get("/static/js/api.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"PETiskoAPI", response.data)
            self.assertIn(b"/api/auth/refresh", response.data)
            self.assertIn(b"Token has expired", response.data)
            self.assertNotIn(
                b'localStorage.setItem("access_token", token)',
                response.data,
            )
        with self.client.get("/static/js/location.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"PETiskoLocation", response.data)
            self.assertIn(b"viacep.com.br", response.data)
            self.assertIn(b"buscarPorEndereco", response.data)
        with self.client.get("/static/js/hours-editor.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'type = "time"', response.data)
            self.assertIn(b"abertura", response.data)
        with self.client.get("/static/css/theme.css") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'data-bs-theme="dark"', response.data)
            self.assertIn(b".instagram-nav", response.data)
        with self.client.get("/static/js/theme.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"petisko_theme", response.data)

        with self.client.get("/cadastropetshop.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"buscarCep", response.data)
            self.assertIn(b"PETiskoAPI.hasAccessToken", response.data)
            self.assertIn(
                "Somente a administração do PETisko".encode(),
                response.data,
            )
            self.assertIn(b'id="cadastroPetshopForm" hidden', response.data)
            self.assertNotIn(b"razaoSocial", response.data)
            self.assertNotIn(b"razao_social", response.data)
            self.assertIn(b"horariosPetshopEditor", response.data)
            self.assertIn(b"hours-editor.js", response.data)
            self.assertNotIn(b"obterLocalizacaoPetshop", response.data)
            self.assertNotIn(b"navigator.geolocation", response.data)
            self.assertIn(b'/api/auth/perfil', response.data)

        with self.client.get("/mapa.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"30000", response.data)
            self.assertIn(b"buscarCepPetshops", response.data)
            self.assertIn(b"PETiskoLocation.buscarPorCep", response.data)
            self.assertIn(b'id="linkCadastrarPetshopMapa"', response.data)
            self.assertIn(b'id="filtroPetshops"', response.data)
            self.assertIn(b'id="filtroVeterinarios"', response.data)
            self.assertIn(b'usuario.tipo !== "admin"', response.data)
            self.assertNotIn(b"navigator.geolocation", response.data)

        with self.client.get("/cadastropetshop.html") as response:
            self.assertIn(b'id="tipoEstabelecimento"', response.data)
            self.assertIn(b'value="veterinario"', response.data)

        with self.client.get("/consultas.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'id="consultaForm"', response.data)
            self.assertIn(b"/api/consultas/cadastrar", response.data)
            self.assertNotIn(b"veterinario", response.data.lower())

        with self.client.get("/vacinas.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'id="vacinaForm"', response.data)
            self.assertIn(b"/api/vacinas/cadastrar", response.data)
            self.assertNotIn(b"veterinario", response.data.lower())

        reminders_page = self.client.get("/lembretes.html")
        self.assertEqual(reminders_page.status_code, 200)
        self.assertIn(b'id="lembreteForm"', reminders_page.data)
        self.assertIn(b"/static/js/lembretes.js", reminders_page.data)
        self.assertIn(b"Gerenciar lembretes", home_page.data)
        self.assertIn(b"lembretes.html", reminders_page.data)
        self.assertIn(
            b"bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
            reminders_page.data,
        )

        registration_page = self.client.get("/cadastro.html")
        self.assertNotIn(b"veterinario", registration_page.data.lower())
        self.assertNotIn(b"tipoCadastro", registration_page.data)
        self.assertNotIn(b"Pet shop</option>", registration_page.data)
        pet_registration_page = self.client.get("/cadastropet.html")
        self.assertIn(b'id="fotoPetArquivo"', pet_registration_page.data)
        self.assertIn(
            b"api/pets/${encodeURIComponent(petId)}/foto",
            pet_registration_page.data,
        )
        self.assertIn(b"Microchip (opcional)", pet_registration_page.data)
        self.assertIn(
            b"Se o pet n\xc3\xa3o tiver microchip, deixe este campo em branco.",
            pet_registration_page.data,
        )
        self.assertIn(b'id="animalSemMicrochip"', pet_registration_page.data)
        self.assertIn(
            b"O animal n\xc3\xa3o tem microchip",
            pet_registration_page.data,
        )
        self.assertIn(
            b"microchipPet.disabled = event.currentTarget.checked",
            pet_registration_page.data,
        )
        my_pets_page = self.client.get("/meuspets.html")
        self.assertIn(b"api/pets/", my_pets_page.data)
        self.assertIn(b"requestBlob", my_pets_page.data)
        self.assertIn(b"api/petshops/meus", my_pets_page.data)
        self.assertIn(b"Cadastrar outro pet shop", my_pets_page.data)
        self.assertIn(b"Ajustar ", my_pets_page.data)
        self.assertIn(b"horario_funcionamento: horario", my_pets_page.data)
        self.assertIn(b"Excluir pet", my_pets_page.data)
        profile_page = self.client.get("/perfil.html")
        self.assertNotIn(b"veterinario", profile_page.data.lower())
        self.assertIn(b'placeholder="000.000.000-00"', profile_page.data)
        self.assertIn(b"formatarCpf", profile_page.data)
        lost_animals_page = self.client.get("/animaisperdidos.html")
        self.assertIn(b'PETiskoAPI.request("/api/animais-perdidos")', lost_animals_page.data)
        self.assertIn(b"alerta.pode_excluir", lost_animals_page.data)
        self.assertIn(b"alerta.pode_resolver", lost_animals_page.data)
        self.assertIn(b"PETiskoAPI.share", lost_animals_page.data)
        self.assertIn(b"anuncio-${alerta.id}", lost_animals_page.data)
        self.assertIn(b"Marcar como resolvido", lost_animals_page.data)
        self.assertIn("Remover anúncio".encode(), lost_animals_page.data)
        self.assertIn(b"animal.pode_resolver", home_page.data)
        self.assertNotIn(b"chat.html", lost_animals_page.data)
        self.assertIn(b'id="alertaForm" hidden', lost_animals_page.data)
        self.assertIn(b'id="cadastroAlerta" class="pet-feed-card p-3 p-md-4" hidden', lost_animals_page.data)
        self.assertIn(b"EXEMPLO", lost_animals_page.data)
        self.assertLess(
            lost_animals_page.data.index(b'id="feedAnimais"'),
            lost_animals_page.data.index(b'id="cadastroAlerta"'),
        )
        settings_page = self.client.get("/configuracoes.html")
        self.assertIn(b'id="modoTelaEscura"', settings_page.data)
        tips_page = self.client.get("/dicas.html")
        self.assertNotIn(b"chat.html", tips_page.data)
        support_page = self.client.get("/suporte.html")
        self.assertIn(b'fetch(\'/api/suporte\'', support_page.data)
        self.assertNotIn(b"formsubmit.co", support_page.data)
        self.assertIn(
            "Não foi possível enviar sua mensagem pelo formulário.".encode(),
            support_page.data,
        )
        self.assertIn(b'avisoErro.className = \'visually-hidden\'', support_page.data)
        with patch.dict(
            self.app.config,
            {"SUPPORT_EMAIL": "support@example.test"},
        ):
            support_page = self.client.get("/suporte.html")
        self.assertIn(b'mailto:support@example.test', support_page.data)
        self.assertIn(b'"support@example.test"', support_page.data)
        self.assertNotIn(b"mailto:petiskosuporte@gmail.com", support_page.data)

        for template in self.app.jinja_env.list_templates():
            if template.endswith(".html") and "/" not in template:
                with self.subTest(template=template):
                    response = self.client.get(f"/{template}")
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("text/html", response.content_type)
                    self.assertIn(b"/static/css/theme.css", response.data)
                    self.assertIn(b"/static/js/theme.js", response.data)

        self.assertEqual(self.client.get("/pagina-inexistente.html").status_code, 404)

    def test_navigation_menu_links_to_pages_instead_of_login(self):
        pages = {
            "/": (
                b'href="perfil.html"',
                b'href="vacinas.html"',
                b'href="consultas.html"',
                b'href="meuspets.html"',
                b'href="configuracoes.html"',
                b'id="linkLoginHome"',
                b'Minha conta',
                b'data-logout',
            ),
            "/meuspets.html": (
                b'href="perfil.html"',
                b'href="vacinas.html"',
                b'href="consultas.html"',
                b'data-logout',
            ),
            "/configuracoes.html": (
                b'href="perfil.html"',
                b'href="vacinas.html"',
                b'href="consultas.html"',
            ),
            "/suporte.html": (
                b'href="perfil.html"',
                b'href="vacinas.html"',
                b'href="consultas.html"',
                b'href="meuspets.html"',
            ),
            "/vacinas.html": (b'href="perfil.html"',),
            "/consultas.html": (b'href="perfil.html"',),
        }

        for path, expected_links in pages.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                for link in expected_links:
                    self.assertIn(link, response.data)

    def test_sidebar_menus_link_to_home_and_do_not_show_more(self):
        pages = (
            "animaisperdidos.html",
            "configuracoes.html",
            "consultas.html",
            "dicas.html",
            "index.html",
            "mapa.html",
            "meuspets.html",
            "perfil.html",
            "prontuario.html",
            "suporte.html",
            "vacinas.html",
        )
        required_links = (
            (b'href="index.html"', b">p\xc3\xa1gina inicial</a>"),
            (b'href="perfil.html"', b">perfil</a>"),
            (b'href="meuspets.html"', b">meus pets</a>"),
            (b'href="vacinas.html"', b">vacinas</a>"),
            (b'href="consultas.html"', b">consultas &amp; exames</a>"),
            (b'href="dicas.html"', b">dicas para tutores</a>"),
            (b'href="animaisperdidos.html"', b">animais perdidos</a>"),
            (b'href="mapa.html"', b">pet shops perto de mim</a>"),
            (b'href="suporte.html"', b">suporte</a>"),
            (b'href="configuracoes.html"', b">configura\xc3\xa7\xc3\xb5es</a>"),
        )
        for page in pages:
            with self.subTest(page=page):
                response = self.client.get(f"/{page}")
                self.assertEqual(response.status_code, 200)
                for href, label in required_links:
                    self.assertIn(href, response.data)
                    self.assertIn(label, response.data)
                self.assertIn(b'data-bs-toggle="offcanvas"', response.data)
                self.assertIn(b'data-bs-target="#menuLateral"', response.data)
                self.assertIn(b'data-bs-dismiss="offcanvas"', response.data)
                self.assertIn(b"bootstrap.bundle.min.js", response.data)
                self.assertNotIn(b">mais</a>", response.data.lower())

        menu_order = (
            b'href="index.html"',
            b'href="vacinas.html"',
            b'href="consultas.html"',
            b'href="meuspets.html"',
            b'href="mapa.html"',
            b'href="animaisperdidos.html"',
            b'href="dicas.html"',
            b'href="perfil.html"',
            b'href="configuracoes.html"',
            b'href="suporte.html"',
        )
        for page in pages:
            with self.subTest(page=page, menu_order=True):
                response = self.client.get(f"/{page}")
                menu_start = response.data.find(b'id="menuLateral"')
                self.assertGreaterEqual(menu_start, 0)
                menu_data = response.data[menu_start:]
                last_position = -1
                for link in menu_order:
                    position = menu_data.find(link)
                    self.assertGreater(position, last_position)
                    last_position = position

    def test_header_shortcuts_are_consistent_with_page_exceptions(self):
        pages = (
            ("/", "index"),
            ("/index.html", "index"),
            ("/vacinas.html", "both"),
            ("/consultas.html", "both"),
            ("/meuspets.html", "both"),
            ("/mapa.html", "both"),
            ("/animaisperdidos.html", "both"),
            ("/dicas.html", "both"),
            ("/perfil.html", "perfil"),
            ("/configuracoes.html", "both"),
            ("/suporte.html", "both"),
            ("/prontuario.html?pet_id=1", "both"),
            ("/login.html", "both"),
            ("/cadastro.html", "both"),
            ("/cadastropet.html", "both"),
            ("/cadastropetshop.html", "both"),
        )
        for path, expected_shortcuts in pages:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                self.assertIn("data-site-logo", html)
                self.assertIn("data-page-shortcuts", html)
                shortcuts = html.split("data-page-shortcuts", 1)[1].split(
                    "</nav>",
                    1,
                )[0]
                has_profile = 'aria-label="Meu perfil"' in shortcuts
                has_home = 'aria-label="Página inicial"' in shortcuts

                if expected_shortcuts == "index":
                    self.assertTrue(has_profile)
                    self.assertFalse(has_home)
                elif expected_shortcuts == "perfil":
                    self.assertFalse(has_profile)
                    self.assertTrue(has_home)
                else:
                    self.assertTrue(has_profile)
                    self.assertTrue(has_home)

        with self.client.get("/static/images/logo-petisko.png") as logo:
            self.assertEqual(logo.status_code, 200)
            self.assertEqual(logo.mimetype, "image/png")

    def test_support_message_requires_smtp_configuration(self):
        smtp_config = {
            "SMTP_HOST": None,
            "SMTP_USERNAME": None,
            "SMTP_PASSWORD": None,
            "SMTP_FROM_EMAIL": None,
            "SUPPORT_EMAIL": "petiskosuporte@gmail.com",
        }
        with patch.dict(self.app.config, smtp_config):
            response = self.client.post(
                "/api/suporte",
                json={
                    "name": "Pessoa Teste",
                    "email": "pessoa@example.com",
                    "_subject": "Dúvida",
                    "message": "Preciso de ajuda.",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("não está configurado", response.get_json()["erro"])

    def test_support_message_is_sent_through_configured_smtp(self):
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "SUPPORT_EMAIL": "petiskosuporte@gmail.com",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp = smtp_factory.return_value.__enter__.return_value
            smtp.send_message.return_value = {}
            response = self.client.post(
                "/api/suporte",
                json={
                    "name": "Pessoa Teste",
                    "email": "pessoa@example.com",
                    "_subject": "Dúvida",
                    "message": "Preciso de ajuda.",
                },
            )

        self.assertEqual(response.status_code, 200)
        smtp_factory.assert_called_once_with(
            "smtp.example.com",
            587,
            timeout=10,
        )
        email_enviado = smtp.send_message.call_args.args[0]
        self.assertEqual(email_enviado["To"], "petiskosuporte@gmail.com")
        self.assertEqual(email_enviado["Reply-To"], "pessoa@example.com")
        self.assertIn("Preciso de ajuda.", email_enviado.get_content())

    def test_support_message_reports_smtp_failure_without_claiming_success(self):
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "SUPPORT_EMAIL": "petiskosuporte@gmail.com",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp = smtp_factory.return_value.__enter__.return_value
            smtp.send_message.side_effect = OSError("SMTP offline")
            response = self.client.post(
                "/api/suporte",
                json={
                    "name": "Pessoa Teste",
                    "email": "pessoa@example.com",
                    "_subject": "Dúvida",
                    "message": "Preciso de ajuda.",
                },
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("Não foi possível enviar", response.get_json()["erro"])


    def test_registration_login_and_pet_api_flow(self):
        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Pessoa Teste",
                "email": "pessoa@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(registration.status_code, 201)

        login = self.client.post(
            "/api/auth/login",
            json={"email": "pessoa@example.com", "senha": "senha-segura"},
        )
        self.assertEqual(login.status_code, 200)
        token = login.get_json()["access_token"]
        refresh_token = login.get_json()["refresh_token"]
        headers = {"Authorization": f"Bearer {token}"}
        self.assertTrue(refresh_token)

        invalid_date = self.client.post(
            "/api/pets",
            headers=headers,
            json={
                "nome": "Luna",
                "especie": "Gato",
                "data_nascimento": "10/05/2022",
            },
        )
        self.assertEqual(invalid_date.status_code, 400)

        create_pet = self.client.post(
            "/api/pets",
            headers=headers,
            json={
                "nome": "Luna",
                "especie": "Gato",
                "raca": "SRD",
                "sexo": "Fêmea",
                "data_nascimento": "2022-05-10",
                "peso": 4.2,
                "cor": "Rajada",
                "microchip": "BR123456",
            },
        )
        self.assertEqual(create_pet.status_code, 201)
        self.assertEqual(create_pet.get_json()["pet"]["cor"], "Rajada")
        self.assertEqual(create_pet.get_json()["pet"]["microchip"], "BR123456")

        create_pet_without_microchip = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Bidu", "especie": "Cachorro"},
        )
        self.assertEqual(create_pet_without_microchip.status_code, 201)
        self.assertIsNone(
            create_pet_without_microchip.get_json()["pet"]["microchip"]
        )

        pets = self.client.get("/api/pets", headers=headers)
        self.assertEqual(pets.status_code, 200)
        self.assertEqual(
            [pet["nome"] for pet in pets.get_json()],
            ["Luna", "Bidu"],
        )

    def test_admin_login_uses_config_and_never_creates_a_database_user(self):
        wrong_password = self.client.post(
            "/api/auth/login",
            json={
                "email": "petiskosuporte@gmail.com",
                "senha": "senha-incorreta",
            },
        )
        self.assertEqual(wrong_password.status_code, 401)

        headers = self.criar_admin()
        profile = self.client.get("/api/auth/perfil", headers=headers)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.get_json()["tipo"], "admin")
        self.assertEqual(profile.get_json()["id"], "petisko-admin")

        with self.app.app_context():
            self.assertIsNone(
                Usuario.query.filter_by(
                    email="petiskosuporte@gmail.com"
                ).first()
            )

        login = self.client.post(
            "/api/auth/login",
            json={
                "email": "petiskosuporte@gmail.com",
                "senha": "senha-admin-teste",
            },
        )
        refreshed = self.client.post(
            "/api/auth/refresh",
            headers={
                "Authorization": f"Bearer {login.get_json()['refresh_token']}"
            },
        )
        self.assertEqual(refreshed.status_code, 200)
        refreshed_profile = self.client.get(
            "/api/auth/perfil",
            headers={
                "Authorization": (
                    f"Bearer {refreshed.get_json()['access_token']}"
                )
            },
        )
        self.assertEqual(refreshed_profile.get_json()["tipo"], "admin")
        self.assertEqual(
            self.client.put(
                "/api/auth/perfil",
                headers=headers,
                json={"nome": "Alteração"},
            ).status_code,
            403,
        )

        registration = {
            "nome": "Conta administrativa",
            "email": "petiskosuporte@gmail.com",
            "senha": "senha-admin-teste",
        }
        self.assertEqual(
            self.client.post("/api/auth/cadastro", json=registration).status_code,
            409,
        )
        self.assertEqual(
            self.client.post("/api/usuarios", json=registration).status_code,
            409,
        )

    def test_account_settings_save_profile_preferences_and_change_password(self):
        headers = self.criar_conta("configuracoes@example.com")
        response = self.client.put(
            "/api/auth/configuracoes",
            headers=headers,
            json={
                "nome": "Conta Atualizada",
                "email": "configuracoes-atualizadas@example.com",
                "telefone": "(42) 99999-1234",
                "cidade": "Ponta Grossa - PR",
                "pref_email": False,
                "pref_push": False,
                "pref_whatsapp": False,
                "senha_atual": "senha-segura",
                "nova_senha": "nova-senha-segura",
            },
        )
        self.assertEqual(response.status_code, 200)
        usuario = response.get_json()["usuario"]
        self.assertEqual(usuario["nome"], "Conta Atualizada")
        self.assertEqual(usuario["cidade"], "Ponta Grossa - PR")
        self.assertEqual(
            usuario["preferencias"],
            {"email": False, "push": False, "whatsapp": False},
        )

        perfil = self.client.get("/api/auth/perfil", headers=headers)
        self.assertEqual(perfil.get_json()["cidade"], "Ponta Grossa - PR")
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={
                    "email": "configuracoes-atualizadas@example.com",
                    "senha": "senha-segura",
                },
            ).status_code,
            401,
        )
        novo_login = self.client.post(
            "/api/auth/login",
            json={
                "email": "configuracoes-atualizadas@example.com",
                "senha": "nova-senha-segura",
            },
        )
        self.assertEqual(novo_login.status_code, 200)

    def test_password_recovery_sends_hashed_expiring_one_time_token(self):
        self.criar_conta("recuperar@example.com")
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "https://petisko.example",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp = smtp_factory.return_value.__enter__.return_value
            smtp.send_message.return_value = {}
            solicitado = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "recuperar@example.com"},
            )

        self.assertEqual(solicitado.status_code, 202)
        mensagem = smtp.send_message.call_args.args[0]
        self.assertEqual(mensagem["To"], "recuperar@example.com")
        self.assertEqual(
            mensagem["Subject"],
            "Redefinição da senha do PETisko",
        )
        texto_email = mensagem.get_body(
            preferencelist=("plain",)
        ).get_content()
        token = re.search(
            r"#token=([A-Za-z0-9_-]+)",
            texto_email,
        ).group(1)
        self.assertIn(
            "https://petisko.example/recuperar_senha.html#token=",
            texto_email,
        )

        with self.app.app_context():
            token_salvo = TokenRecuperacaoSenha.query.one()
            self.assertNotEqual(token_salvo.token_hash, token)
            self.assertEqual(len(token_salvo.token_hash), 64)
            self.assertGreater(
                token_salvo.expira_em,
                datetime.now(timezone.utc).replace(tzinfo=None),
            )

        redefinido = self.client.post(
            "/api/auth/redefinir-senha",
            json={"token": token, "nova_senha": "senha-recuperada"},
        )
        self.assertEqual(redefinido.status_code, 200)
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={
                    "email": "recuperar@example.com",
                    "senha": "senha-recuperada",
                },
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/redefinir-senha",
                json={"token": token, "nova_senha": "outra-senha"},
            ).status_code,
            400,
        )

    def test_password_recovery_response_does_not_disclose_account_existence(self):
        self.criar_conta("existe@example.com")
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "https://petisko.example",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp_factory.return_value.__enter__.return_value.send_message.return_value = {}
            existente = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "existe@example.com"},
            )
            reenvio = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "existe@example.com"},
            )
            inexistente = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "nao-existe@example.com"},
            )

        self.assertEqual(existente.status_code, 202)
        self.assertEqual(reenvio.status_code, 202)
        self.assertEqual(inexistente.status_code, 202)
        self.assertEqual(existente.get_json(), inexistente.get_json())
        smtp_factory.return_value.__enter__.return_value.send_message.assert_called_once()

    def test_password_recovery_requires_valid_email_and_configured_smtp(self):
        invalido = self.client.post(
            "/api/auth/recuperar-senha",
            json={"email": "endereco-invalido"},
        )
        self.assertEqual(invalido.status_code, 400)

        smtp_sem_configuracao = {
            "SMTP_HOST": None,
            "SMTP_USERNAME": None,
            "SMTP_PASSWORD": None,
            "SMTP_FROM_EMAIL": None,
        }
        with patch.dict(self.app.config, smtp_sem_configuracao):
            indisponivel = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "pessoa@example.com"},
            )
        self.assertEqual(indisponivel.status_code, 503)

    def test_password_recovery_requires_public_https_url_in_production(self):
        smtp_config = {
            "APP_ENV": "production",
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            indisponivel = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "pessoa@example.com"},
            )

        self.assertEqual(indisponivel.status_code, 503)
        smtp_factory.assert_not_called()

    def test_password_recovery_rejects_expired_token(self):
        self.criar_conta("token-expirado@example.com")
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "https://petisko.example",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp_factory.return_value.__enter__.return_value.send_message.return_value = {}
            self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "token-expirado@example.com"},
            )
            texto_email = smtp_factory.return_value.__enter__.return_value.send_message.call_args.args[0].get_body(
                preferencelist=("plain",)
            ).get_content()

        token = re.search(r"#token=([A-Za-z0-9_-]+)", texto_email).group(1)
        with self.app.app_context():
            token_salvo = TokenRecuperacaoSenha.query.one()
            token_salvo.expira_em = (
                datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(seconds=1)
            )
            db.session.commit()

        expirado = self.client.post(
            "/api/auth/redefinir-senha",
            json={"token": token, "nova_senha": "senha-recuperada"},
        )
        self.assertEqual(expirado.status_code, 400)

    def test_password_recovery_marks_token_invalid_when_smtp_fails(self):
        self.criar_conta("smtp-falhou@example.com")
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "https://petisko.example",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp_factory.return_value.__enter__.return_value.send_message.side_effect = OSError(
                "SMTP offline"
            )
            falha = self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "smtp-falhou@example.com"},
            )

        self.assertEqual(falha.status_code, 502)
        with self.app.app_context():
            token_salvo = TokenRecuperacaoSenha.query.one()
            self.assertIsNotNone(token_salvo.utilizado_em)

    def test_password_recovery_token_is_invalidated_by_account_password_change(self):
        headers = self.criar_conta("alteracao-senha@example.com")
        smtp_config = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "support@example.com",
            "SMTP_PASSWORD": "test-app-password",
            "SMTP_FROM_EMAIL": "support@example.com",
            "PUBLIC_BASE_URL": "https://petisko.example",
        }
        with (
            patch.dict(self.app.config, smtp_config),
            patch("app.servico.email.smtplib.SMTP") as smtp_factory,
        ):
            smtp_factory.return_value.__enter__.return_value.send_message.return_value = {}
            self.client.post(
                "/api/auth/recuperar-senha",
                json={"email": "alteracao-senha@example.com"},
            )

        texto_email = smtp_factory.return_value.__enter__.return_value.send_message.call_args.args[0].get_body(
            preferencelist=("plain",)
        ).get_content()
        token = re.search(r"#token=([A-Za-z0-9_-]+)", texto_email).group(1)
        alteracao = self.client.put(
            "/api/auth/configuracoes",
            headers=headers,
            json={
                "pref_email": False,
                "pref_push": False,
                "pref_whatsapp": False,
                "senha_atual": "senha-segura",
                "nova_senha": "senha-atualizada",
            },
        )
        self.assertEqual(alteracao.status_code, 200)
        reutilizado = self.client.post(
            "/api/auth/redefinir-senha",
            json={"token": token, "nova_senha": "senha-nao-autorizada"},
        )
        self.assertEqual(reutilizado.status_code, 400)

    def test_login_and_recovery_page_expose_recovery_forms(self):
        login = self.client.get("/login.html")
        self.assertIn(b'href="recuperar_senha.html"', login.data)

        recovery_page = self.client.get("/recuperar_senha.html")
        self.assertEqual(recovery_page.status_code, 200)
        self.assertIn(b"/static/js/recuperar_senha.js", recovery_page.data)
        self.assertIn(b'id="solicitarRecuperacaoForm"', recovery_page.data)
        self.assertIn(b'id="redefinirSenhaForm"', recovery_page.data)

    def test_settings_page_loads_account_handlers_and_root_push_worker(self):
        with self.client.get("/configuracoes.html") as page:
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"/static/js/api.js", page.data)
            self.assertIn(b"/static/js/configuracoes.js", page.data)
            self.assertNotIn("Esta tela é demonstrativa".encode(), page.data)

        with self.client.get("/service-worker.js") as worker:
            self.assertEqual(worker.status_code, 200)
            self.assertEqual(worker.headers["Service-Worker-Allowed"], "/")
            self.assertIn(b"addEventListener(\"push\"", worker.data)

    def test_push_subscription_is_owned_by_one_account_and_required_for_opt_in(self):
        headers = self.criar_conta("push-owner@example.com")
        other_headers = self.criar_conta("push-other@example.com")
        inscricao = {
            "endpoint": "https://push.example.test/device/123",
            "keys": {"p256dh": "public-key", "auth": "auth-key"},
        }
        config_push = {
            "VAPID_PUBLIC_KEY": "public-vapid-key",
            "VAPID_PRIVATE_KEY": "private-vapid-key",
            "VAPID_SUBJECT": "mailto:push@example.com",
        }
        with patch.dict(self.app.config, config_push):
            registrado = self.client.post(
                "/api/notificacoes/push/inscricoes",
                headers=headers,
                json=inscricao,
            )
            self.assertEqual(registrado.status_code, 201)
            self.assertEqual(
                self.client.post(
                    "/api/notificacoes/push/inscricoes",
                    headers=other_headers,
                    json=inscricao,
                ).status_code,
                409,
            )
            preferencias = self.client.put(
                "/api/auth/configuracoes",
                headers=headers,
                json={
                    "pref_email": False,
                    "pref_push": True,
                    "pref_whatsapp": False,
                },
            )
            self.assertEqual(preferencias.status_code, 200)
            removido = self.client.delete(
                "/api/notificacoes/push/inscricoes",
                headers=headers,
                json={"endpoint": inscricao["endpoint"]},
            )
            self.assertEqual(removido.status_code, 200)
            sem_dispositivo = self.client.put(
                "/api/auth/configuracoes",
                headers=headers,
                json={
                    "pref_email": False,
                    "pref_push": True,
                    "pref_whatsapp": False,
                },
            )
            self.assertEqual(sem_dispositivo.status_code, 400)

    def test_meta_whatsapp_uses_configured_cloud_template(self):
        from app.servico.notificacoes_canais import enviar_whatsapp

        config_whatsapp = {
            "WHATSAPP_ACCESS_TOKEN": "test-token",
            "WHATSAPP_PHONE_NUMBER_ID": "123456",
            "WHATSAPP_TEMPLATE_NAME": "petisko_notificacao",
            "WHATSAPP_TEMPLATE_LANGUAGE": "pt_BR",
            "WHATSAPP_GRAPH_API_VERSION": "v22.0",
        }
        with (
            self.app.app_context(),
            patch.dict(self.app.config, config_whatsapp),
            patch(
                "app.servico.notificacoes_canais.urlopen"
            ) as urlopen_mock,
        ):
            urlopen_mock.return_value.__enter__.return_value.read.return_value = b"{}"
            enviar_whatsapp(
                "(42) 99999-1234",
                "Consulta agendada",
                "Amanhã: consulta para Luna.",
            )

        request = urlopen_mock.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(
            request.full_url,
            "https://graph.facebook.com/v22.0/123456/messages",
        )
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(payload["to"], "5542999991234")
        self.assertEqual(payload["template"]["name"], "petisko_notificacao")
        self.assertEqual(
            [
                item["text"]
                for item in payload["template"]["components"][0]["parameters"]
            ],
            ["Consulta agendada", "Amanhã: consulta para Luna."],
        )

    def test_scheduled_notification_delivers_push_and_whatsapp_once(self):
        headers = self.criar_conta("canais@example.com")
        from app.servico.notificacoes_canais import (
            enviar_canais_notificacao,
            hash_endpoint,
        )

        config_canais = {
            "VAPID_PUBLIC_KEY": "public-vapid-key",
            "VAPID_PRIVATE_KEY": "private-vapid-key",
            "VAPID_SUBJECT": "mailto:push@example.com",
            "WHATSAPP_ACCESS_TOKEN": "test-token",
            "WHATSAPP_PHONE_NUMBER_ID": "123456",
            "WHATSAPP_TEMPLATE_NAME": "petisko_notificacao",
            "WHATSAPP_TEMPLATE_LANGUAGE": "pt_BR",
            "WHATSAPP_GRAPH_API_VERSION": "v22.0",
        }
        with self.app.app_context():
            usuario = Usuario.query.filter_by(email="canais@example.com").first()
            usuario.pref_push = True
            usuario.pref_whatsapp = True
            usuario.telefone = "(42) 99999-1234"
            notificacao = Notificacao(
                usuario_id=usuario.id,
                titulo="Consulta agendada",
                mensagem="Agendamento: consulta para Luna.",
                tipo="consulta",
                origem="consulta:canais:agendamento",
                evento_em=datetime.utcnow() + timedelta(days=2),
            )
            endpoint = "https://push.example.test/device/456"
            db.session.add_all([
                notificacao,
                PushSubscription(
                    usuario_id=usuario.id,
                    endpoint=endpoint,
                    endpoint_hash=hash_endpoint(endpoint),
                    p256dh="public-key",
                    auth="auth-key",
                ),
            ])
            db.session.commit()

            with (
                patch.dict(self.app.config, config_canais),
                patch("app.servico.notificacoes_canais.webpush") as webpush_mock,
                patch(
                    "app.servico.notificacoes_canais.urlopen"
                ) as urlopen_mock,
            ):
                urlopen_mock.return_value.__enter__.return_value.read.return_value = b"{}"
                enviar_canais_notificacao(notificacao)
                enviar_canais_notificacao(notificacao)

            webpush_mock.assert_called_once()
            urlopen_mock.assert_called_once()
            entregas = NotificacaoEntrega.query.filter_by(
                notificacao_id=notificacao.id
            ).all()
            self.assertEqual(len(entregas), 2)
            self.assertTrue(all(entrega.enviado_em for entrega in entregas))

    def test_disabled_email_preference_skips_scheduled_confirmation(self):
        self.criar_conta("sem-email@example.com")
        with self.app.app_context():
            usuario = Usuario.query.filter_by(email="sem-email@example.com").first()
            usuario.pref_email = False
            notificacao = Notificacao(
                usuario_id=usuario.id,
                titulo="Vacina agendada",
                mensagem="Agendamento: vacina para Nino.",
                tipo="vacina",
                origem="vacina:sem-email:agendamento",
                evento_em=datetime.utcnow() + timedelta(days=2),
            )
            db.session.add(notificacao)
            db.session.commit()

            with patch(
                "app.servico.notificacoes_agendadas.enviar_email_notificacao"
            ) as enviar_email:
                from app.servico.notificacoes_agendadas import enviar_confirmacao

                enviar_confirmacao(notificacao)

            enviar_email.assert_not_called()
            self.assertIsNotNone(notificacao.email_confirmacao_tentado_em)
            self.assertIsNone(notificacao.email_confirmacao_enviado_em)

    def test_admin_profile_is_the_only_article_writer(self):
        admin_headers = self.criar_admin()
        article = self.client.post(
            "/api/artigos",
            headers=admin_headers,
            json={"titulo": "Dica PETisko", "conteudo": "Conteúdo de teste"},
        )
        self.assertEqual(article.status_code, 201)

        tutor_headers = self.criar_conta("tutor-artigo@example.com")
        denied = self.client.post(
            "/api/artigos",
            headers=tutor_headers,
            json={"titulo": "Dica não autorizada", "conteudo": "Conteúdo"},
        )
        self.assertEqual(denied.status_code, 403)

    def test_petshop_registration_and_legacy_login_are_rejected(self):
        for endpoint in ("/api/auth/cadastro", "/api/usuarios"):
            response = self.client.post(
                endpoint,
                json={
                    "nome": "Loja Legada",
                    "email": f"loja-{endpoint.rsplit('/', 1)[-1]}@example.com",
                    "senha": "senha-segura",
                    "tipo": "petshop",
                },
            )
            self.assertEqual(response.status_code, 400)

        with self.app.app_context():
            legado = Usuario(
                nome="Loja Legada",
                email="loja-legada@example.com",
                senha=generate_password_hash("senha-segura"),
                tipo="petshop",
            )
            db.session.add(legado)
            db.session.commit()
            legacy_id = legado.id

        login = self.client.post(
            "/api/auth/login",
            json={
                "email": "loja-legada@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(login.status_code, 401)

        with self.app.app_context():
            legacy_token = create_access_token(identity=str(legacy_id))
        legacy_headers = {"Authorization": f"Bearer {legacy_token}"}
        self.assertEqual(
            self.client.get("/api/pets", headers=legacy_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/petshops",
                headers=legacy_headers,
                json={},
            ).status_code,
            403,
        )

    def test_only_tutors_register_pets_and_only_admin_manages_stores(self):
        tutor_headers = self.criar_conta("tutor@example.com")
        pet = self.client.post(
            "/api/pets",
            headers=tutor_headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        self.assertEqual(pet.status_code, 201)

        forbidden_store = self.client.post(
            "/api/petshops",
            headers=tutor_headers,
            json={
                "nome_fantasia": "Loja do Tutor",
                "endereco": "Rua Um, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "latitude": -25.095,
                "longitude": -50.161,
            },
        )
        self.assertEqual(forbidden_store.status_code, 403)
        self.assertEqual(
            self.client.get("/api/petshops/meus", headers=tutor_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/pets", headers=tutor_headers).get_json()[0]["nome"],
            "Luna",
        )

        admin_headers = self.criar_admin()
        names = ("Loja Administrada", "Filial Administrada")
        for index, name in enumerate(names):
            response = self.client.post(
                "/api/petshops",
                headers=admin_headers,
                json={
                    "nome_fantasia": name,
                    "endereco": f"Rua {index + 1}, 10",
                    "cidade": "Ponta Grossa",
                    "estado": "PR",
                    "latitude": -25.095 - index / 1000,
                    "longitude": -50.161 - index / 1000,
                },
            )
            self.assertEqual(response.status_code, 201)
            self.assertIsNone(response.get_json()["petshop"]["usuario_id"])

        meus_petshops = self.client.get(
            "/api/petshops/meus",
            headers=admin_headers,
        )
        self.assertEqual(meus_petshops.status_code, 200)
        self.assertEqual(
            [item["nome_fantasia"] for item in meus_petshops.get_json()],
            list(names),
        )
        self.assertEqual(
            self.client.get("/api/petshops/me", headers=admin_headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/api/pets", headers=admin_headers).status_code,
            403,
        )

    def test_code_establishment_catalog_is_available_without_database_rows(self):
        with self.app.app_context():
            self.assertEqual(PetShop.query.count(), 0)

        catalogo = self.client.get("/api/petshops/mapa").get_json()
        self.assertEqual(len(catalogo), 40)
        self.assertEqual(
            {item["nome_fantasia"] for item in catalogo},
            {
                "Focinho & Companhia",
                "Patinhas de Ouro Pet Shop",
                "Mundo dos Bigodes",
                "Cantinho do AuAu",
                "Bichinho Chic",
                "Planeta das Patas",
                "Recanto Canino",
                "Doce Pelagem",
                "Amigo Fiel Pet Center",
                "Toca do Rabicho",
                "Clínica Veterinária Vida Animal",
                "Hospital Vet São Francisco",
                "VetCare Diagnósticos & Clínica",
                "Consultório Vet Felis & Canis",
                "Clínica Veterinária Saúde & Patas",
                "Centro Veterinário Harmonia",
                "VetPrime Medicina Animal",
                "Clínica Vet Bem-Estar",
                "VetEquilíbrio Clínica Veterinária",
                "Clínica Veterinária Amparo Pet",
                "Reino das Patas",
                "Vila dos Bichos Pet Store",
                "Estação Pet & Jardim",
                "Pelos & Plumas",
                "Clubinho do Pet",
                "Império Canino & Felino",
                "Laço de Fita Pet Boutique",
                "Ponto do Focinho",
                "Casa do Mascote",
                "Ninho & Patinha",
                "Clínica Veterinária Santa Clara",
                "VetSul Clínica & Cirurgia",
                "Consultório Veterinário Gato & Cão",
                "Instituto Veterinário Araucária",
                "Clínica Vet Nova Rússia",
                "VetNorte Saúde Animal",
                "Clínica Veterinária Integrar",
                "ProntoVet Atendimento Animal",
                "Clínica Vet Pata Amiga",
                "VetEssence Clínica & Oftalmologia",
            },
        )
        self.assertEqual(
            sum(item["tipo_estabelecimento"] == "petshop" for item in catalogo),
            20,
        )
        self.assertEqual(
            sum(
                item["tipo_estabelecimento"] == "veterinario"
                for item in catalogo
            ),
            20,
        )
        self.assertTrue(all(item["ativo"] for item in catalogo))
        self.assertTrue(
            all(
                isinstance(item["horario_funcionamento"], str)
                and item["horario_funcionamento"].strip()
                for item in catalogo
            )
        )
        self.assertTrue(
            all(
                item["latitude"] is not None and item["longitude"] is not None
                for item in catalogo
            )
        )
        self.assertTrue(
            all("cnpj" not in item and "email" not in item for item in catalogo)
        )

    def test_only_admin_can_read_or_edit_code_catalog(self):
        catalogo_id = "catalogo-focinho-companhia"
        pagina_gerenciamento = self.client.get("/meuspets.html")
        self.assertIn(
            b'href="/catalogoestabelecimentos.html"',
            pagina_gerenciamento.data,
        )
        self.assertEqual(
            self.client.get("/catalogoestabelecimentos.html").status_code,
            200,
        )
        self.assertIn(
            b"Excluir definitivamente",
            self.client.get("/catalogoestabelecimentos.html").data,
        )
        self.assertEqual(
            self.client.get("/api/petshops/catalogo").status_code,
            401,
        )
        self.assertEqual(
            self.client.put(
                f"/api/petshops/catalogo/{catalogo_id}",
                json={"nome_fantasia": "Nome alterado"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/petshops/catalogo/{catalogo_id}",
            ).status_code,
            401,
        )

        tutor_headers = self.criar_conta("tutor-catalogo@example.com")
        self.assertEqual(
            self.client.get(
                "/api/petshops/catalogo",
                headers=tutor_headers,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                f"/api/petshops/catalogo/{catalogo_id}",
                headers=tutor_headers,
                json={"nome_fantasia": "Nome alterado"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/petshops/catalogo/{catalogo_id}",
                headers=tutor_headers,
            ).status_code,
            403,
        )

    def test_admin_edits_code_catalog_through_database_override(self):
        admin_headers = self.criar_admin()
        original = next(
            item
            for item in CATALOGO_ESTABELECIMENTOS
            if item["id"] == "catalogo-focinho-companhia"
        )
        editar_url = f"/api/petshops/catalogo/{original['id']}"
        catalogo_admin = self.client.get(
            "/api/petshops/catalogo",
            headers=admin_headers,
        )
        self.assertEqual(catalogo_admin.status_code, 200)
        self.assertEqual(len(catalogo_admin.get_json()), 40)
        fotos_petshops = [
            estabelecimento["foto"]
            for estabelecimento in catalogo_admin.get_json()
            if estabelecimento["tipo_estabelecimento"] == "petshop"
        ]
        self.assertEqual(len(fotos_petshops), 20)
        self.assertTrue(all(
            foto and foto.startswith("https://upload.wikimedia.org/")
            for foto in fotos_petshops
        ))
        fotos_veterinarios = [
            estabelecimento["foto"]
            for estabelecimento in catalogo_admin.get_json()
            if estabelecimento["tipo_estabelecimento"] == "veterinario"
        ]
        self.assertEqual(len(fotos_veterinarios), 20)
        self.assertTrue(all(
            foto and foto.startswith("https://upload.wikimedia.org/")
            for foto in fotos_veterinarios
        ))

        foto_invalida = self.client.put(
            editar_url,
            headers=admin_headers,
            json={"foto": "javascript:alert(1)"},
        )
        self.assertEqual(foto_invalida.status_code, 400)

        editado = self.client.put(
            editar_url,
            headers=admin_headers,
            json={"nome_fantasia": "Focinho Editado"},
        )
        self.assertEqual(editado.status_code, 200)
        self.assertTrue(editado.get_json()["estabelecimento"]["tem_sobrescrita"])

        mapa = self.client.get("/api/petshops/mapa").get_json()
        estabelecimento_mapa = next(
            item for item in mapa if item["id"] == original["id"]
        )
        self.assertEqual(estabelecimento_mapa["nome_fantasia"], "Focinho Editado")
        self.assertNotIn("cnpj", estabelecimento_mapa)
        self.assertNotIn("email", estabelecimento_mapa)

        with self.app.app_context():
            self.assertEqual(PetShop.query.count(), 0)
            self.assertEqual(
                CatalogoEstabelecimentoOverride.query.count(),
                1,
            )
        self.assertEqual(original["nome_fantasia"], "Focinho & Companhia")

        restaurado = self.client.put(
            editar_url,
            headers=admin_headers,
            json={"nome_fantasia": original["nome_fantasia"]},
        )
        self.assertEqual(restaurado.status_code, 200)
        self.assertFalse(restaurado.get_json()["estabelecimento"]["tem_sobrescrita"])
        with self.app.app_context():
            self.assertEqual(CatalogoEstabelecimentoOverride.query.count(), 0)

        excluido = self.client.delete(editar_url, headers=admin_headers)
        self.assertEqual(excluido.status_code, 200)
        self.assertEqual(
            self.client.get("/api/petshops/catalogo", headers=admin_headers).status_code,
            200,
        )
        self.assertNotIn(
            original["id"],
            {
                item["id"]
                for item in self.client.get(
                    "/api/petshops/catalogo",
                    headers=admin_headers,
                ).get_json()
            },
        )
        self.assertEqual(
            self.client.get(editar_url, headers=admin_headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.put(
                editar_url,
                headers=admin_headers,
                json={"nome_fantasia": "Não deve reaparecer"},
            ).status_code,
            404,
        )
        self.assertNotIn(
            original["id"],
            {item["id"] for item in self.client.get("/api/petshops/mapa").get_json()},
        )
        with self.app.app_context():
            override_exclusao = db.session.get(
                CatalogoEstabelecimentoOverride,
                original["id"],
            )
            self.assertEqual(override_exclusao.dados, {"_excluido": True})

        veterinario_id = "catalogo-vida-animal"
        exclusao_veterinario = self.client.delete(
            f"/api/petshops/catalogo/{veterinario_id}",
            headers=admin_headers,
        )
        self.assertEqual(exclusao_veterinario.status_code, 200)
        self.assertNotIn(
            veterinario_id,
            {
                item["id"]
                for item in self.client.get("/api/petshops/mapa").get_json()
            },
        )

    def test_admin_can_delete_database_veterinarian(self):
        headers = self.criar_admin()
        cadastro = self.client.post(
            "/api/petshops",
            headers=headers,
            json={
                "nome_fantasia": "Clínica para exclusão",
                "tipo_estabelecimento": "veterinario",
                "endereco": "Rua Um, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "latitude": -25.095,
                "longitude": -50.161,
            },
        )
        self.assertEqual(cadastro.status_code, 201)
        petshop_id = cadastro.get_json()["petshop"]["id"]

        excluido = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=headers,
        )
        self.assertEqual(excluido.status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/petshops/meus",
                headers=headers,
            ).get_json(),
            [],
        )
        self.assertEqual(
            self.client.get(
                f"/api/petshops/{petshop_id}",
                headers=headers,
            ).status_code,
            404,
        )
        self.assertNotIn(
            petshop_id,
            {
                item["id"]
                for item in self.client.get("/api/petshops/mapa").get_json()
            },
        )
    def test_petshop_registration_requires_map_location(self):
        headers = self.criar_admin()
        response = self.client.post(
            "/api/petshops",
            headers=headers,
            json={
                "nome_fantasia": "Pet Shop sem localização",
                "endereco": "Rua Um, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("localização", response.get_json()["erro"])
        self.assertEqual(self.petshops_persistidos_no_mapa(), [])

    def test_petshop_registration_and_updates_validate_phone_numbers(self):
        headers = self.criar_admin()
        dados_petshop = {
            "nome_fantasia": "Pet Shop com telefone",
            "endereco": "Rua Um, 10",
            "cidade": "Ponta Grossa",
            "estado": "PR",
            "latitude": -25.095,
            "longitude": -50.161,
        }
        telefone_invalido = self.client.post(
            "/api/petshops",
            headers=headers,
            json={**dados_petshop, "telefone": "123"},
        )
        self.assertEqual(telefone_invalido.status_code, 400)

        petshop = self.client.post(
            "/api/petshops",
            headers=headers,
            json={**dados_petshop, "telefone": "(42) 99999-0000"},
        )
        self.assertEqual(petshop.status_code, 201)
        self.assertEqual(
            petshop.get_json()["petshop"]["tipo_estabelecimento"],
            "petshop",
        )
        petshop_id = petshop.get_json()["petshop"]["id"]
        telefone_invalido_update = self.client.put(
            f"/api/petshops/{petshop_id}",
            headers=headers,
            json={"telefone": "11111111111"},
        )
        self.assertEqual(telefone_invalido_update.status_code, 400)

    def test_petshop_registration_uploads_and_serves_photo(self):
        headers = self.criar_admin()
        dados_petshop = {
            "nome_fantasia": "Pet Shop com Foto",
            "endereco": "Rua Um, 10",
            "cidade": "Ponta Grossa",
            "estado": "PR",
            "latitude": "-25.095",
            "longitude": "-50.161",
        }
        with tempfile.TemporaryDirectory() as upload_folder, patch.dict(
            self.app.config,
            {"PETSHOP_UPLOAD_FOLDER": upload_folder},
        ):
            imagem = b"\x89PNG\r\n\x1a\nimage data"
            response = self.client.post(
                "/api/petshops",
                headers=headers,
                data={
                    **dados_petshop,
                    "foto": (BytesIO(imagem), "fachada.png"),
                },
                content_type="multipart/form-data",
            )

            self.assertEqual(response.status_code, 201)
            petshop_id = response.get_json()["petshop"]["id"]
            foto_url = response.get_json()["petshop"]["foto"]
            self.assertEqual(foto_url, f"/api/petshops/{petshop_id}/foto")

            with self.client.get(foto_url) as foto:
                self.assertEqual(foto.status_code, 200)
                self.assertEqual(foto.mimetype, "image/png")
                self.assertEqual(foto.data, imagem)

            petshop_mapa = next(
                petshop
                for petshop in self.client.get(
                    "/api/petshops/mapa"
                ).get_json()
                if petshop["id"] == petshop_id
            )
            self.assertEqual(petshop_mapa["foto"], foto_url)

            imagem_invalida = self.client.post(
                "/api/petshops",
                headers=headers,
                data={
                    **dados_petshop,
                    "nome_fantasia": "Pet Shop com Imagem Inválida",
                    "latitude": "-25.096",
                    "foto": (BytesIO(b"not an image"), "fachada.png"),
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(imagem_invalida.status_code, 400)
            self.assertIn(
                "imagem válida",
                imagem_invalida.get_json()["erro"],
            )

    def test_petshop_registration_automatically_locates_completed_cep(self):
        response = self.client.get("/cadastropetshop.html")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="fotoPetshopArquivo"', response.data)
        self.assertIn(b"cepInput.addEventListener", response.data)
        self.assertIn(b"window.setTimeout(buscarEnderecoPorCep, 500)", response.data)
        self.assertIn(b"latitudePetshop", response.data)
        self.assertIn(b"longitudePetshop", response.data)
        self.assertIn(
            b"PETiskoLocation.buscarPorEndereco",
            response.data,
        )
        self.assertIn(b'id="petshopLocationMap"', response.data)
        self.assertIn(b"new maplibregl.Marker({ draggable: true })", response.data)
        self.assertIn(
            b'id="horariosPetshopEditor"',
            response.data,
        )
        self.assertIn(b"hours-editor.js", response.data)

    def test_existing_petshop_can_add_location_and_appear_on_map(self):
        headers = self.criar_admin()
        with self.app.app_context():
            petshop = PetShop(
                usuario_id=None,
                nome_fantasia="Pet Shop antigo",
                endereco="Rua Um, 10",
                cidade="Ponta Grossa",
                estado="PR",
            )
            db.session.add(petshop)
            db.session.commit()
            petshop_id = petshop.id

        unlocated = self.petshops_persistidos_no_mapa()
        self.assertEqual(len(unlocated), 1)
        self.assertIsNone(unlocated[0]["latitude"])
        self.assertIsNone(unlocated[0]["longitude"])

        response = self.client.put(
            f"/api/petshops/{petshop_id}",
            headers=headers,
            json={"latitude": -25.095, "longitude": -50.161},
        )

        self.assertEqual(response.status_code, 200)
        map_petshops = self.petshops_persistidos_no_mapa()
        self.assertEqual([shop["id"] for shop in map_petshops], [petshop_id])

    def test_public_registrations_are_shared_with_other_clients(self):
        public_client = self.app.test_client()
        petshop_headers = self.criar_admin()
        petshop_response = self.client.post(
            "/api/petshops",
            headers=petshop_headers,
            json={
                "nome_fantasia": "Pet Shop Compartilhado",
                "endereco": "Rua Um, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "latitude": -25.095,
                "longitude": -50.161,
            },
        )
        self.assertEqual(petshop_response.status_code, 201)
        petshops = [
            petshop
            for petshop in public_client.get(
                "/api/petshops/mapa"
            ).get_json()
            if petshop["id"] == petshop_response.get_json()["petshop"]["id"]
        ]
        self.assertEqual(
            [petshop["nome_fantasia"] for petshop in petshops],
            ["Pet Shop Compartilhado"],
        )

        owner_headers = self.criar_conta("animal-compartilhado@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Bidu", "especie": "Cachorro"},
        )
        self.assertEqual(pet_response.status_code, 201)
        alert_response = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "pet_id": pet_response.get_json()["pet"]["id"],
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        self.assertEqual(alert_response.status_code, 201)
        alerts = public_client.get("/api/animais-perdidos").get_json()
        self.assertEqual([alert["pet_nome"] for alert in alerts], ["Bidu"])

    def test_expired_access_token_is_renewed_with_refresh_token(self):
        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Renovacao",
                "email": "renovacao@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(registration.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            json={
                "email": "renovacao@example.com",
                "senha": "senha-segura",
            },
        )
        refresh_token = login.get_json()["refresh_token"]
        with self.app.app_context():
            expired_token = create_access_token(
                identity=str(login.get_json()["usuario"]["id"]),
                expires_delta=timedelta(seconds=-1),
            )

        expired_profile = self.client.get(
            "/api/auth/perfil",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(expired_profile.status_code, 401)

        renewed = self.client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        self.assertEqual(renewed.status_code, 200)
        profile = self.client.get(
            "/api/auth/perfil",
            headers={
                "Authorization": f"Bearer {renewed.get_json()['access_token']}"
            },
        )
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.get_json()["email"], "renovacao@example.com")

    def test_pet_details_are_isolated_between_accounts(self):
        first_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Tutor Um",
                "email": "tutor1@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(first_registration.status_code, 201)
        first_login = self.client.post(
            "/api/auth/login",
            json={"email": "tutor1@example.com", "senha": "senha-segura"},
        )
        first_headers = {
            "Authorization": f"Bearer {first_login.get_json()['access_token']}"
        }
        created_pet = self.client.post(
            "/api/pets",
            headers=first_headers,
            json={"nome": "Pet Privado", "especie": "Gato"},
        )
        self.assertEqual(created_pet.status_code, 201)
        pet_id = created_pet.get_json()["pet"]["id"]

        second_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Tutor Dois",
                "email": "tutor2@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(second_registration.status_code, 201)
        second_login = self.client.post(
            "/api/auth/login",
            json={"email": "tutor2@example.com", "senha": "senha-segura"},
        )
        second_headers = {
            "Authorization": f"Bearer {second_login.get_json()['access_token']}"
        }

        owner_response = self.client.get(
            f"/api/pets/{pet_id}",
            headers=first_headers,
        )
        other_account_response = self.client.get(
            f"/api/pets/{pet_id}",
            headers=second_headers,
        )

        self.assertEqual(owner_response.status_code, 200)
        self.assertEqual(owner_response.get_json()["nome"], "Pet Privado")
        self.assertEqual(other_account_response.status_code, 404)

    def test_prontuario_loads_pet_records_instead_of_sample_data(self):
        response = self.client.get("/prontuario.html")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/api/pets/", response.data)
        self.assertIn(b"fotoPetArquivo", response.data)
        self.assertIn(b"listaVacinas", response.data)
        self.assertIn(b"/api/alergias/pet/", response.data)
        self.assertIn(b'id="formConsultaProntuario"', response.data)
        self.assertIn(b'id="formVacinaProntuario"', response.data)
        self.assertIn(b'id="formAlergiaProntuario"', response.data)
        self.assertNotIn(b"VET789", response.data)
        self.assertNotIn(b"Ana Paula Silva", response.data)

    def test_profile_can_be_viewed_and_updated_and_lost_pet_can_be_registered(self):
        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Tutor PETisko",
                "email": "perfil@example.com",
                "senha": "senha-segura",
                "telefone": "(42) 99999-0000",
            },
        )
        self.assertEqual(registration.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            json={"email": "perfil@example.com", "senha": "senha-segura"},
        )
        headers = {
            "Authorization": f"Bearer {login.get_json()['access_token']}"
        }

        profile = self.client.get("/api/auth/perfil", headers=headers)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.get_json()["nome"], "Tutor PETisko")

        update = self.client.put(
            "/api/auth/perfil",
            headers=headers,
            json={
                "nome": "Tutor Atualizado",
                "email": "perfil@example.com",
                "telefone": "(42) 98888-1111",
                "cpf": "529.982.247-25",
            },
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.get_json()["usuario"]["telefone"], "(42) 98888-1111")
        self.assertEqual(update.get_json()["usuario"]["cpf"], "52998224725")

        created_pet = self.client.post(
            "/api/pets",
            headers=headers,
            json={
                "nome": "Luna",
                "especie": "Gato",
                "raca": "SRD",
                "sexo": "Fêmea",
                "cor": "Rajada",
                "microchip": "BR998877",
            },
        )
        self.assertEqual(created_pet.status_code, 201)
        pet_id = created_pet.get_json()["pet"]["id"]
        invalid_lost_pet = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "pet_id": pet_id,
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "contato": "123",
            },
        )
        self.assertEqual(invalid_lost_pet.status_code, 400)

        lost_pet = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "pet_id": pet_id,
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "descricao": "Gato rajado",
                "contato": "(42) 98888-1111",
                "latitude": -25.095,
                "longitude": -50.161,
            },
        )
        self.assertEqual(lost_pet.status_code, 201)
        animal = lost_pet.get_json()["animal_perdido"]
        self.assertEqual(animal["pet_nome"], "Luna")
        self.assertEqual(animal["pet_raca"], "SRD")
        self.assertEqual(animal["pet_sexo"], "Fêmea")
        self.assertEqual(animal["pet_cor"], "Rajada")
        self.assertNotIn("pet_microchip", animal)
        invalid_contact_update = self.client.put(
            f"/api/animais-perdidos/{animal['id']}",
            headers=headers,
            json={"contato": "123"},
        )
        self.assertEqual(invalid_contact_update.status_code, 400)

        page = self.client.get("/mapa.html")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"petshopsMap", page.data)
        self.assertIn(b"buscarCepPetshops", page.data)
        self.assertNotIn(b"localizarUsuario", page.data)

    def test_pet_owner_can_save_consultations_vaccines_and_allergies(self):
        headers = self.criar_conta("prontuario@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        self.assertEqual(pet_response.status_code, 201)
        pet_id = pet_response.get_json()["pet"]["id"]

        consultation = self.client.post(
            "/api/consultas/cadastrar",
            headers=headers,
            json={
                "pet_id": pet_id,
                "data_consulta": "2026-12-01T10:30",
                "motivo": "Consulta de rotina",
                "diagnostico": "Sem alterações",
            },
        )
        self.assertEqual(consultation.status_code, 201)
        self.assertEqual(
            consultation.get_json()["consulta"]["diagnostico"],
            "Sem alterações",
        )
        self.assertNotIn("veterinario", consultation.get_json()["consulta"])

        vaccine = self.client.post(
            "/api/vacinas/cadastrar",
            headers=headers,
            json={
                "pet_id": pet_id,
                "nome": "Antirrábica",
                "data_aplicacao": "2026-12-01",
                "proxima_dose": "2027-12-01",
            },
        )
        self.assertEqual(vaccine.status_code, 201)
        self.assertNotIn("veterinario", vaccine.get_json()["vacina"])

        allergy = self.client.post(
            "/api/alergias",
            headers=headers,
            json={
                "pet_id": pet_id,
                "nome": "Dipirona",
                "observacoes": "Reação cutânea",
            },
        )
        self.assertEqual(allergy.status_code, 201)

        self.assertEqual(
            len(self.client.get(
                f"/api/consultas/pet/{pet_id}",
                headers=headers,
            ).get_json()),
            1,
        )
        self.assertEqual(
            len(self.client.get(
                f"/api/vacinas/pet/{pet_id}",
                headers=headers,
            ).get_json()),
            1,
        )
        self.assertEqual(
            self.client.get(
                f"/api/alergias/pet/{pet_id}",
                headers=headers,
            ).get_json()[0]["nome"],
            "Dipirona",
        )
        self.assertEqual(
            self.client.delete(
                f"/api/pets/{pet_id}",
                headers=headers,
            ).status_code,
            409,
        )

        other_headers = self.criar_conta("outra-conta-prontuario@example.com")
        self.assertEqual(
            self.client.post(
                "/api/consultas/cadastrar",
                headers=other_headers,
                json={
                    "pet_id": pet_id,
                    "data_consulta": "2026-12-01T10:30",
                },
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/vacinas/cadastrar",
                headers=other_headers,
                json={
                    "pet_id": pet_id,
                    "nome": "Antirrábica",
                    "data_aplicacao": "2026-12-01",
                },
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/alergias/pet/{pet_id}",
                headers=other_headers,
            ).status_code,
            403,
        )

    def test_future_schedules_send_email_and_create_private_notifications(self):
        headers = self.criar_conta("agenda@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]
        appointment_at = datetime.utcnow() + timedelta(days=4)

        with patch(
            "app.servico.notificacoes_agendadas.enviar_email_notificacao"
        ) as send_email:
            response = self.client.post(
                "/api/consultas/cadastrar",
                headers=headers,
                json={
                    "pet_id": pet_id,
                    "data_consulta": appointment_at.isoformat(timespec="minutes"),
                    "motivo": "Exame de sangue",
                },
            )
            vaccine_response = self.client.post(
                "/api/vacinas/cadastrar",
                headers=headers,
                json={
                    "pet_id": pet_id,
                    "nome": "Antirrábica",
                    "data_aplicacao": date.today().isoformat(),
                    "proxima_dose": (date.today() + timedelta(days=8)).isoformat(),
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(vaccine_response.status_code, 201)
        self.assertNotIn("aviso_email", response.get_json())
        self.assertNotIn("aviso_email", vaccine_response.get_json())
        self.assertEqual(send_email.call_count, 2)
        self.assertEqual(send_email.call_args.args[0], "agenda@example.com")

        notifications = self.client.get(
            "/api/notificacoes",
            headers=headers,
        )
        self.assertEqual(notifications.status_code, 200)
        result = notifications.get_json()
        self.assertEqual(result["nao_lidas"], 2)
        self.assertEqual(len(result["notificacoes"]), 2)
        self.assertTrue(any(
            "Exame de sangue" in item["mensagem"]
            for item in result["notificacoes"]
        ))
        other_headers = self.criar_conta("agenda-outro@example.com")
        self.assertEqual(
            self.client.get(
                "/api/notificacoes",
                headers=other_headers,
            ).get_json()["nao_lidas"],
            0,
        )

        marked = self.client.post(
            "/api/notificacoes/lidas",
            headers=headers,
        )
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/notificacoes",
                headers=headers,
            ).get_json()["nao_lidas"],
            0,
        )

    def test_vaccine_schedule_persists_times_and_uses_them_for_notifications(self):
        headers = self.criar_conta("horarios-vacina@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]
        application_at = datetime.utcnow() + timedelta(days=3)
        next_dose_at = datetime.utcnow() + timedelta(days=10)

        with patch(
            "app.servico.notificacoes_agendadas.enviar_email_notificacao"
        ):
            response = self.client.post(
                "/api/vacinas/cadastrar",
                headers=headers,
                json={
                    "pet_id": pet_id,
                    "nome": "Antirrábica",
                    "data_aplicacao": application_at.date().isoformat(),
                    "hora_aplicacao": "14:30",
                    "proxima_dose": next_dose_at.date().isoformat(),
                    "hora_proxima_dose": "09:45",
                },
            )

        self.assertEqual(response.status_code, 201)
        vacina = response.get_json()["vacina"]
        self.assertEqual(vacina["hora_aplicacao"], "14:30")
        self.assertEqual(vacina["hora_proxima_dose"], "09:45")

        with self.app.app_context():
            saved_vaccine = Vacina.query.filter_by(pet_id=pet_id).one()
            self.assertEqual(
                saved_vaccine.hora_aplicacao.strftime("%H:%M"),
                "14:30",
            )
            self.assertEqual(
                saved_vaccine.hora_proxima_dose.strftime("%H:%M"),
                "09:45",
            )
            application_notification = Notificacao.query.filter_by(
                origem=f"vacina:{saved_vaccine.id}:aplicacao"
            ).one()
            next_dose_notification = Notificacao.query.filter_by(
                origem=f"vacina:{saved_vaccine.id}:proxima-dose"
            ).one()
            self.assertEqual(
                application_notification.evento_em,
                datetime.combine(application_at.date(), datetime.strptime(
                    "14:30",
                    "%H:%M",
                ).time()),
            )
            self.assertEqual(
                next_dose_notification.evento_em,
                datetime.combine(next_dose_at.date(), datetime.strptime(
                    "09:45",
                    "%H:%M",
                ).time()),
            )

        invalid_time = self.client.post(
            "/api/vacinas/cadastrar",
            headers=headers,
            json={
                "pet_id": pet_id,
                "nome": "V8",
                "data_aplicacao": application_at.date().isoformat(),
                "hora_aplicacao": "25:61",
            },
        )
        self.assertEqual(invalid_time.status_code, 400)

    def test_personalized_reminder_crud_is_private_and_cleans_deliveries(self):
        headers = self.criar_conta("lembrete-personalizado@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Nino", "especie": "Cachorro"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]
        event_at = datetime.utcnow() + timedelta(days=2)
        payload = {
            "titulo": "Dar medicamento",
            "mensagem": "Seguir a orientação da veterinária.",
            "pet_id": pet_id,
            "evento_em": event_at.isoformat(timespec="minutes"),
        }

        with patch(
            "app.servico.notificacoes_agendadas.enviar_email_notificacao"
        ) as send_email:
            created = self.client.post(
                "/api/notificacoes/lembretes",
                headers=headers,
                json=payload,
            )
        self.assertEqual(created.status_code, 201)
        send_email.assert_called_once()
        self.assertIn(
            "na data e horário escolhidos",
            send_email.call_args.args[2],
        )
        self.assertNotIn("um dia antes", send_email.call_args.args[2])
        reminder = created.get_json()["lembrete"]
        self.assertEqual(reminder["titulo"], "Dar medicamento")
        self.assertEqual(reminder["pet_id"], pet_id)
        self.assertEqual(reminder["pet_nome"], "Nino")
        self.assertFalse(reminder["lembrete_enviado"])

        unauthorized = self.client.get("/api/notificacoes/lembretes")
        self.assertEqual(unauthorized.status_code, 401)
        other_headers = self.criar_conta("outro-lembrete-personalizado@example.com")
        self.assertEqual(
            self.client.get(
                "/api/notificacoes/lembretes",
                headers=other_headers,
            ).get_json(),
            [],
        )
        forbidden_edit = self.client.put(
            f"/api/notificacoes/lembretes/{reminder['id']}",
            headers=other_headers,
            json=payload,
        )
        self.assertEqual(forbidden_edit.status_code, 404)
        forbidden_delete = self.client.delete(
            f"/api/notificacoes/lembretes/{reminder['id']}",
            headers=other_headers,
        )
        self.assertEqual(forbidden_delete.status_code, 404)

        invalid = self.client.post(
            "/api/notificacoes/lembretes",
            headers=headers,
            json={**payload, "titulo": " ", "evento_em": "ontem"},
        )
        self.assertEqual(invalid.status_code, 400)
        past_date = self.client.post(
            "/api/notificacoes/lembretes",
            headers=headers,
            json={
                **payload,
                "evento_em": (
                    datetime.utcnow() - timedelta(minutes=1)
                ).isoformat(timespec="minutes"),
            },
        )
        self.assertEqual(past_date.status_code, 400)
        invalid_pet = self.client.post(
            "/api/notificacoes/lembretes",
            headers=headers,
            json={**payload, "pet_id": 9999},
        )
        self.assertEqual(invalid_pet.status_code, 404)

        with self.app.app_context():
            saved_reminder = db.session.get(Notificacao, reminder["id"])
            db.session.add(NotificacaoEntrega(
                notificacao_id=saved_reminder.id,
                canal="push",
                evento="confirmacao",
            ))
            db.session.commit()

        updated_payload = {
            **payload,
            "titulo": "Dar medicamento à noite",
            "pet_id": None,
            "evento_em": (
                datetime.utcnow() + timedelta(days=3)
            ).isoformat(timespec="minutes"),
        }
        with patch(
            "app.servico.notificacoes_agendadas.enviar_email_notificacao"
        ):
            updated = self.client.put(
                f"/api/notificacoes/lembretes/{reminder['id']}",
                headers=headers,
                json=updated_payload,
            )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(
            updated.get_json()["lembrete"]["titulo"],
            "Dar medicamento à noite",
        )
        self.assertIsNone(updated.get_json()["lembrete"]["pet_id"])
        with self.app.app_context():
            saved_reminder = db.session.get(Notificacao, reminder["id"])
            self.assertIsNotNone(saved_reminder.email_confirmacao_enviado_em)
            self.assertIsNone(saved_reminder.email_lembrete_enviado_em)
            self.assertEqual(
                NotificacaoEntrega.query.filter_by(
                    notificacao_id=reminder["id"],
                ).count(),
                0,
            )

        deleted = self.client.delete(
            f"/api/notificacoes/lembretes/{reminder['id']}",
            headers=headers,
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/notificacoes/lembretes",
                headers=headers,
            ).get_json(),
            [],
        )

    def test_personalized_reminder_is_delivered_at_selected_time(self):
        headers = self.criar_conta("entrega-lembrete-personalizado@example.com")
        event_at = datetime.utcnow() + timedelta(days=1)
        with patch(
            "app.rota.notificacoes.enviar_confirmacao",
            return_value=True,
        ):
            created = self.client.post(
                "/api/notificacoes/lembretes",
                headers=headers,
                json={
                    "titulo": "Administrar remédio",
                    "mensagem": "Dar uma dose ao Nino.",
                    "evento_em": event_at.isoformat(timespec="minutes"),
                },
            )
        self.assertEqual(created.status_code, 201)
        reminder_id = created.get_json()["lembrete"]["id"]
        now = datetime.utcnow()
        with self.app.app_context():
            notification = db.session.get(Notificacao, reminder_id)
            notification.evento_em = now - timedelta(minutes=1)
            notification.data_lembrete = notification.evento_em
            notification.email_confirmacao_enviado_em = now
            db.session.commit()

            with patch(
                "app.servico.notificacoes_agendadas.enviar_email_notificacao"
            ) as send_email:
                from app.servico.notificacoes_agendadas import (
                    processar_lembretes_agendados,
                )

                processar_lembretes_agendados(now)
                processar_lembretes_agendados(now + timedelta(minutes=1))

            send_email.assert_called_once_with(
                "entrega-lembrete-personalizado@example.com",
                "Lembrete: Administrar remédio",
                "Dar uma dose ao Nino.",
            )
            notification = db.session.get(Notificacao, reminder_id)
            self.assertIsNotNone(notification.email_lembrete_enviado_em)
            self.assertIsNone(notification.data_lembrete)
            self.assertFalse(notification.lida)

    def test_due_schedule_reminder_sends_email_and_reopens_notification(self):
        headers = self.criar_conta("lembrete@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Nino", "especie": "Cachorro"},
        )
        now = datetime.utcnow()
        with self.app.app_context():
            pet_id = pet_response.get_json()["pet"]["id"]
            user = Usuario.query.filter_by(email="lembrete@example.com").first()
            notification = Notificacao(
                usuario_id=user.id,
                pet_id=pet_id,
                titulo="Consulta agendada",
                mensagem="Agendamento: consulta para Nino.",
                tipo="consulta",
                origem="consulta:reminder-test:agendamento",
                evento_em=now + timedelta(hours=12),
                data_lembrete=now - timedelta(minutes=1),
                email_confirmacao_enviado_em=now - timedelta(days=1),
            )
            db.session.add(notification)
            db.session.commit()
            notification_id = notification.id

            with patch(
                "app.servico.notificacoes_agendadas.enviar_email_notificacao"
            ) as send_email:
                from app.servico.notificacoes_agendadas import (
                    processar_lembretes_agendados,
                )

                processar_lembretes_agendados(now)

            send_email.assert_called_once()
            saved_notification = db.session.get(Notificacao, notification_id)
            self.assertIsNotNone(saved_notification.email_lembrete_enviado_em)
            self.assertFalse(saved_notification.lida)

        reminder_list = self.client.get(
            "/api/notificacoes",
            headers=headers,
        ).get_json()
        self.assertTrue(reminder_list["notificacoes"][0]["titulo"].startswith("Lembrete:"))

    def test_lost_animals_are_publicly_visible_without_pet_registration(self):
        public_page = self.client.get("/animaisperdidos.html")
        self.assertEqual(public_page.status_code, 200)
        self.assertIn(b"30000", public_page.data)
        self.assertIn(b'Consulte os an', public_page.data)
        self.assertIn(b'id="alertaTipoAnuncio"', public_page.data)
        self.assertIn(b'id="alertaPetModo"', public_page.data)
        self.assertIn(b'id="alertaNovoPetNome"', public_page.data)
        self.assertIn(b'data-filtro-alerta="perdido"', public_page.data)
        self.assertIn(b'data-filtro-alerta="encontrado"', public_page.data)
        empty_public_feed = self.client.get("/api/animais-perdidos")
        self.assertEqual(empty_public_feed.status_code, 200)
        self.assertEqual(empty_public_feed.get_json(), [])

        owner_headers = self.criar_conta("tutor-animal-publico@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Bidu", "especie": "Cachorro"},
        )
        self.assertEqual(pet_response.status_code, 201)
        pet_id = pet_response.get_json()["pet"]["id"]
        alert_response = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "pet_id": pet_id,
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "contato": "(42) 99999-0000",
            },
        )
        self.assertEqual(alert_response.status_code, 201)

        public_alerts = self.client.get("/api/animais-perdidos")
        self.assertEqual(public_alerts.status_code, 200)
        self.assertEqual(len(public_alerts.get_json()), 1)
        public_alert = public_alerts.get_json()[0]
        self.assertEqual(public_alert["pet_nome"], "Bidu")
        self.assertEqual(public_alert["cidade"], "Ponta Grossa")
        self.assertNotIn("usuario_id", public_alert)
        self.assertNotIn("usuario_nome", public_alert)
        self.assertFalse(public_alert["pode_excluir"])
        owner_feed = self.client.get(
            "/api/animais-perdidos",
            headers=owner_headers,
        )
        self.assertTrue(owner_feed.get_json()[0]["pode_excluir"])
        anonymous_post = self.client.post("/api/animais-perdidos", json={})
        self.assertEqual(anonymous_post.status_code, 401)

        unauthorized_owner_alerts = self.client.get(
            "/api/animais-perdidos/meus"
        )
        self.assertEqual(unauthorized_owner_alerts.status_code, 401)
        owner_alerts = self.client.get(
            "/api/animais-perdidos/meus",
            headers=owner_headers,
        )
        self.assertEqual(owner_alerts.status_code, 200)
        self.assertEqual(len(owner_alerts.get_json()), 1)
        self.assertEqual(
            owner_alerts.get_json()[0]["usuario_id"],
            int(self.client.get(
                "/api/auth/perfil",
                headers=owner_headers,
            ).get_json()["id"]),
        )

    def test_found_animal_alert_does_not_create_a_pet(self):
        headers = self.criar_conta("animal-encontrado@example.com")
        self.assertEqual(
            self.client.get("/api/pets", headers=headers).get_json(),
            [],
        )

        response = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "status": "encontrado",
                "animal": {
                    "nome": "Sem identificação",
                    "especie": "Cachorro",
                    "raca": None,
                    "sexo": "Macho",
                    "cor": "Caramelo",
                },
                "data_desaparecimento": "2026-12-06 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )

        self.assertEqual(response.status_code, 201)
        alert = response.get_json()["animal_perdido"]
        self.assertEqual(alert["status"], "encontrado")
        self.assertIsNone(alert["pet_id"])
        self.assertEqual(alert["pet_nome"], "Sem identificação")
        self.assertEqual(alert["pet_especie"], "Cachorro")
        self.assertEqual(alert["pet_cor"], "Caramelo")
        self.assertEqual(
            self.client.get("/api/pets", headers=headers).get_json(),
            [],
        )

        public_alerts = self.client.get("/api/animais-perdidos").get_json()
        self.assertEqual(len(public_alerts), 1)
        self.assertEqual(public_alerts[0]["status"], "encontrado")
        my_alerts = self.client.get(
            "/api/animais-perdidos/meus",
            headers=headers,
        ).get_json()
        self.assertEqual(len(my_alerts), 1)
        self.assertEqual(my_alerts[0]["pet_id"], None)

        rejected = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "status": "encontrado",
                "pet": {"nome": "Não deve ser cadastrado", "especie": "Gato"},
                "data_desaparecimento": "2026-12-06 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(
            self.client.get("/api/pets", headers=headers).get_json(),
            [],
        )

    def test_only_owner_can_resolve_lost_and_found_animal_alerts(self):
        owner_headers = self.criar_conta("dono-resolve-alerta@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Bidu", "especie": "Cachorro"},
        )
        lost_response = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "pet_id": pet_response.get_json()["pet"]["id"],
                "data_desaparecimento": "2026-12-06 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        found_response = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "status": "encontrado",
                "animal": {"nome": "Luna", "especie": "Gato"},
                "data_desaparecimento": "2026-12-06 16:00:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        self.assertEqual(lost_response.status_code, 201)
        self.assertEqual(found_response.status_code, 201)
        lost_id = lost_response.get_json()["animal_perdido"]["id"]
        found_id = found_response.get_json()["animal_perdido"]["id"]
        other_headers = self.criar_conta("outro-resolve-alerta@example.com")

        anonymous = self.client.post(
            f"/api/animais-perdidos/{lost_id}/resolver",
        )
        self.assertEqual(anonymous.status_code, 401)
        forbidden = self.client.post(
            f"/api/animais-perdidos/{lost_id}/resolver",
            headers=other_headers,
        )
        self.assertEqual(forbidden.status_code, 403)

        resolved_lost = self.client.post(
            f"/api/animais-perdidos/{lost_id}/resolver",
            headers=owner_headers,
        )
        self.assertEqual(resolved_lost.status_code, 200)
        self.assertTrue(
            resolved_lost.get_json()["animal_perdido"]["resolvido"]
        )
        resolved_again = self.client.post(
            f"/api/animais-perdidos/{lost_id}/resolver",
            headers=owner_headers,
        )
        self.assertEqual(resolved_again.status_code, 200)
        resolved_found = self.client.post(
            f"/api/animais-perdidos/{found_id}/resolver",
            headers=owner_headers,
        )
        self.assertEqual(resolved_found.status_code, 200)
        self.assertTrue(
            resolved_found.get_json()["animal_perdido"]["resolvido"]
        )

        owner_feed = self.client.get(
            "/api/animais-perdidos",
            headers=owner_headers,
        ).get_json()
        self.assertTrue(all(animal["resolvido"] for animal in owner_feed))
        self.assertTrue(all(not animal["pode_resolver"] for animal in owner_feed))
        self.assertEqual(
            {animal["status"] for animal in owner_feed},
            {"perdido", "encontrado"},
        )
        public_feed = self.client.get(
            "/api/animais-perdidos",
        ).get_json()
        self.assertTrue(all(animal["resolvido"] for animal in public_feed))
        self.assertTrue(all(not animal["pode_resolver"] for animal in public_feed))

    def test_tutors_can_report_other_users_lost_animal_alerts_once(self):
        owner_headers = self.criar_conta("dono-denuncia@example.com")
        pet = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Bidu", "especie": "Cachorro"},
        )
        alert = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "pet_id": pet.get_json()["pet"]["id"],
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        alert_id = alert.get_json()["animal_perdido"]["id"]
        reporter_headers = self.criar_conta("denunciante@example.com")

        anonymous_report = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            json={"motivo": "Anúncio suspeito"},
        )
        self.assertEqual(anonymous_report.status_code, 401)

        own_report = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            headers=owner_headers,
            json={"motivo": "Anúncio suspeito"},
        )
        self.assertEqual(own_report.status_code, 403)

        empty_reason = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            headers=reporter_headers,
            json={"motivo": "  "},
        )
        self.assertEqual(empty_reason.status_code, 400)

        submitted = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            headers=reporter_headers,
            json={"motivo": "Informação falsa no anúncio"},
        )
        self.assertEqual(submitted.status_code, 201)
        duplicate = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            headers=reporter_headers,
            json={"motivo": "Denúncia repetida"},
        )
        self.assertEqual(duplicate.status_code, 409)

        own_feed = self.client.get(
            "/api/animais-perdidos",
            headers=reporter_headers,
        ).get_json()
        self.assertTrue(own_feed[0]["pode_denunciar"])
        self.assertTrue(own_feed[0]["ja_denunciado"])
        self.assertEqual(
            self.client.get("/api/animais-perdidos").get_json()[0][
                "ja_denunciado"
            ],
            False,
        )

    def test_only_admin_can_list_and_dismiss_lost_animal_reports(self):
        owner_headers = self.criar_conta("dono-denunciado@example.com")
        pet = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        alert = self.client.post(
            "/api/animais-perdidos",
            headers=owner_headers,
            json={
                "pet_id": pet.get_json()["pet"]["id"],
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Praça Central",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        alert_id = alert.get_json()["animal_perdido"]["id"]
        reporter_headers = self.criar_conta("denunciante-admin@example.com")
        report = self.client.post(
            f"/api/animais-perdidos/{alert_id}/denuncias",
            headers=reporter_headers,
            json={"motivo": "As informações do anúncio não conferem"},
        )
        self.assertEqual(report.status_code, 201)

        endpoint = "/api/admin/denuncias"
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.assertEqual(
            self.client.get(endpoint, headers=reporter_headers).status_code,
            403,
        )

        page = self.client.get("/admin/denuncias")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Denúncias de anúncios".encode(), page.data)

        admin_headers = self.criar_admin()
        listed = self.client.get(endpoint, headers=admin_headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()), 1)
        self.assertEqual(
            listed.get_json()[0]["motivo"],
            "As informações do anúncio não conferem",
        )
        self.assertEqual(
            listed.get_json()[0]["animal"]["id"],
            alert_id,
        )
        self.assertEqual(listed.get_json()[0]["animal"]["nome"], "Luna")
        self.assertEqual(listed.get_json()[0]["animal"]["especie"], "Gato")

        report_id = listed.get_json()[0]["id"]
        self.assertEqual(
            self.client.delete(
                f"{endpoint}/{report_id}",
                headers=reporter_headers,
            ).status_code,
            403,
        )
        dismissed = self.client.delete(
            f"{endpoint}/{report_id}",
            headers=admin_headers,
        )
        self.assertEqual(dismissed.status_code, 200)
        self.assertEqual(self.client.get(endpoint, headers=admin_headers).get_json(), [])

    def test_admin_report_link_is_available_in_shared_navigation(self):
        pages = (
            "/",
            "/animaisperdidos.html",
            "/mapa.html",
            "/meuspets.html",
            "/dicas.html",
            "/suporte.html",
            "/catalogoestabelecimentos.html",
            "/admin/denuncias",
        )
        for path in pages:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.data.count(b"data-admin-denuncias"),
                    1,
                )

        report_page = self.client.get("/admin/denuncias")
        self.assertIn(b"data-bs-target=\"#menuLateral\"", report_page.data)

    def test_only_owner_or_admin_can_delete_lost_animal_alerts(self):
        def publicar_alerta(email, nome_pet):
            headers = self.criar_conta(email)
            pet = self.client.post(
                "/api/pets",
                headers=headers,
                json={"nome": nome_pet, "especie": "Cachorro"},
            )
            response = self.client.post(
                "/api/animais-perdidos",
                headers=headers,
                json={
                    "pet_id": pet.get_json()["pet"]["id"],
                    "data_desaparecimento": "2026-10-28 15:30:00",
                    "local_desaparecimento": "Praça Central",
                    "cidade": "Ponta Grossa",
                    "estado": "PR",
                },
            )
            self.assertEqual(response.status_code, 201)
            return headers, response.get_json()["animal_perdido"]["id"]

        owner_headers, owner_alert_id = publicar_alerta(
            "dono-alerta@example.com",
            "Bidu",
        )
        other_headers, other_alert_id = publicar_alerta(
            "outro-dono-alerta@example.com",
            "Luna",
        )

        public_feed = self.client.get("/api/animais-perdidos").get_json()
        self.assertEqual(
            [alerta["pode_excluir"] for alerta in public_feed],
            [False, False],
        )
        owner_feed = self.client.get(
            "/api/animais-perdidos",
            headers=owner_headers,
        ).get_json()
        permissions = {
            alerta["id"]: alerta["pode_excluir"]
            for alerta in owner_feed
        }
        self.assertTrue(permissions[owner_alert_id])
        self.assertFalse(permissions[other_alert_id])

        forbidden = self.client.delete(
            f"/api/animais-perdidos/{other_alert_id}",
            headers=owner_headers,
        )
        self.assertEqual(forbidden.status_code, 403)

        admin_headers = self.criar_admin()
        admin_feed = self.client.get(
            "/api/animais-perdidos",
            headers=admin_headers,
        ).get_json()
        self.assertTrue(all(alerta["pode_excluir"] for alerta in admin_feed))
        removed = self.client.delete(
            f"/api/animais-perdidos/{other_alert_id}",
            headers=admin_headers,
        )
        self.assertEqual(removed.status_code, 200)

        owner_removed = self.client.delete(
            f"/api/animais-perdidos/{owner_alert_id}",
            headers=owner_headers,
        )
        self.assertEqual(owner_removed.status_code, 200)

    def test_lost_animal_alert_can_create_pet_and_alert_together(self):
        headers = self.criar_conta("cadastro-direto-animal@example.com")

        response = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "pet": {
                    "nome": "Pipoca",
                    "especie": "Gato",
                    "raca": "SRD",
                    "sexo": "Fêmea",
                    "cor": "Branca",
                },
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "contato": "4290000000",
            },
        )

        self.assertEqual(response.status_code, 201)
        animal = response.get_json()["animal_perdido"]
        self.assertEqual(animal["pet_nome"], "Pipoca")
        self.assertEqual(animal["pet_especie"], "Gato")
        self.assertEqual(animal["pet_cor"], "Branca")
        self.assertEqual(animal["contato"], "4290000000")
        with self.app.app_context():
            self.assertEqual(Pet.query.count(), 1)

        formatted_response = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "pet": {
                    "nome": "Frajola",
                    "especie": "Gato",
                },
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "contato": "(42)90000-0000",
            },
        )
        self.assertEqual(formatted_response.status_code, 201)
        self.assertEqual(
            formatted_response.get_json()["animal_perdido"]["contato"],
            "(42)90000-0000",
        )

        invalid_response = self.client.post(
            "/api/animais-perdidos",
            headers=headers,
            json={
                "pet": {"nome": "Frajola", "especie": "Gato"},
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "estado": "PR",
            },
        )
        self.assertEqual(invalid_response.status_code, 400)
        with self.app.app_context():
            self.assertEqual(Pet.query.count(), 2)

        forbidden_response = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Conta desativada",
                "email": "tipo-desativado@example.com",
                "senha": "senha-segura",
                "tipo": "veterinario",
            },
        )
        self.assertEqual(forbidden_response.status_code, 400)
        with self.app.app_context():
            self.assertEqual(Pet.query.count(), 2)

    def test_veterinarian_account_pages_and_routes_are_removed(self):
        registration = {
            "nome": "Conta desativada",
            "email": "tipo-desativado@example.com",
            "senha": "senha-segura",
            "tipo": "veterinario",
        }
        self.assertEqual(
            self.client.post("/api/auth/cadastro", json=registration).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/usuarios", json=registration).status_code,
            400,
        )
        self.assertEqual(
            self.client.get("/cadastroveterinario.html").status_code,
            404,
        )
        self.assertEqual(self.client.get("/api/veterinarios").status_code, 404)

    def test_registration_and_profile_reject_invalid_cpf_and_phone_numbers(self):
        invalid_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Cadastro inválido",
                "email": "dados-invalidos@example.com",
                "senha": "senha-segura",
                "telefone": "+42 (42) 99999-0000",
            },
        )
        self.assertEqual(invalid_registration.status_code, 400)

        invalid_cpf_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "CPF inválido",
                "email": "cpf-invalido@example.com",
                "senha": "senha-segura",
                "cpf": "111.111.111-11",
            },
        )
        self.assertEqual(invalid_cpf_registration.status_code, 400)

        invalid_legacy_registration = self.client.post(
            "/api/usuarios",
            json={
                "nome": "Cadastro inválido",
                "email": "dados-invalidos-legado@example.com",
                "senha": "senha-segura",
                "telefone": "(00) 1234-5678",
            },
        )
        self.assertEqual(invalid_legacy_registration.status_code, 400)

        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Cadastro válido",
                "email": "dados-validos@example.com",
                "senha": "senha-segura",
                "telefone": "(42) 99999-0000",
                "cpf": "529.982.247-25",
            },
        )
        self.assertEqual(registration.status_code, 201)
        self.assertEqual(registration.get_json()["usuario"]["cpf"], "52998224725")

        duplicate_cpf = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "CPF repetido",
                "email": "cpf-repetido@example.com",
                "senha": "senha-segura",
                "cpf": "52998224725",
            },
        )
        self.assertEqual(duplicate_cpf.status_code, 409)

        login = self.client.post(
            "/api/auth/login",
            json={"email": "dados-validos@example.com", "senha": "senha-segura"},
        )
        headers = {
            "Authorization": f"Bearer {login.get_json()['access_token']}"
        }
        invalid_phone_update = self.client.put(
            "/api/auth/perfil",
            headers=headers,
            json={
                "nome": "Cadastro válido",
                "email": "dados-validos@example.com",
                "telefone": "123",
                "cpf": "529.982.247-25",
            },
        )
        self.assertEqual(invalid_phone_update.status_code, 400)

        invalid_cpf_update = self.client.put(
            "/api/auth/perfil",
            headers=headers,
            json={
                "nome": "Cadastro válido",
                "email": "dados-validos@example.com",
                "telefone": "(42) 99999-0000",
                "cpf": "529.982.247-24",
            },
        )
        self.assertEqual(invalid_cpf_update.status_code, 400)

    def test_pet_photo_upload_and_retrieval_are_limited_to_owner(self):
        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Tutor da Luna",
                "email": "tutor-foto@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(registration.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            json={"email": "tutor-foto@example.com", "senha": "senha-segura"},
        )
        owner_headers = {
            "Authorization": f"Bearer {login.get_json()['access_token']}"
        }
        pet_response = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]

        other_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Outro tutor",
                "email": "outro-tutor-foto@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(other_registration.status_code, 201)
        other_login = self.client.post(
            "/api/auth/login",
            json={"email": "outro-tutor-foto@example.com", "senha": "senha-segura"},
        )
        other_headers = {
            "Authorization": f"Bearer {other_login.get_json()['access_token']}"
        }

        with tempfile.TemporaryDirectory() as upload_folder:
            self.app.config["PET_UPLOAD_FOLDER"] = upload_folder
            upload = self.client.post(
                f"/api/pets/{pet_id}/foto",
                headers=owner_headers,
                data={"foto": (BytesIO(b"\x89PNG\r\n\x1a\nimage data"), "luna.png")},
                content_type="multipart/form-data",
            )
            self.assertEqual(upload.status_code, 200)
            self.assertTrue(upload.get_json()["foto"].endswith(".png"))

            with self.client.get(
                f"/api/pets/{pet_id}/foto",
                headers=owner_headers,
            ) as photo:
                self.assertEqual(photo.status_code, 200)
                self.assertEqual(photo.mimetype, "image/png")
                self.assertEqual(photo.data, b"\x89PNG\r\n\x1a\nimage data")

            unauthorized_photo = self.client.get(
                f"/api/pets/{pet_id}/foto",
                headers=other_headers,
            )
            self.assertEqual(unauthorized_photo.status_code, 404)

            hidden_photo = self.client.get("/api/animais-perdidos/999/foto")
            self.assertEqual(hidden_photo.status_code, 404)

            lost_pet = self.client.post(
                "/api/animais-perdidos",
                headers=owner_headers,
                json={
                    "pet_id": pet_id,
                    "data_desaparecimento": "2026-10-28 15:30:00",
                    "local_desaparecimento": "Rua das Flores",
                    "cidade": "Ponta Grossa",
                    "estado": "PR",
                },
            )
            self.assertEqual(lost_pet.status_code, 201)
            animal = lost_pet.get_json()["animal_perdido"]
            self.assertEqual(animal["pet_nome"], "Luna")
            self.assertEqual(animal["foto_url"], f"/api/animais-perdidos/{animal['id']}/foto")
            with self.client.get(animal["foto_url"]) as public_photo:
                self.assertEqual(public_photo.status_code, 200)
                self.assertEqual(public_photo.mimetype, "image/png")
                self.assertEqual(public_photo.data, b"\x89PNG\r\n\x1a\nimage data")

            marked_found = self.client.put(
                f"/api/animais-perdidos/{animal['id']}",
                headers=owner_headers,
                json={"status": "encontrado"},
            )
            self.assertEqual(marked_found.status_code, 200)
            hidden_found_photo = self.client.get(animal["foto_url"])
            self.assertEqual(hidden_found_photo.status_code, 404)

            invalid_upload = self.client.post(
                f"/api/pets/{pet_id}/foto",
                headers=owner_headers,
                data={"foto": (BytesIO(b"not an image"), "luna.png")},
                content_type="multipart/form-data",
            )
            self.assertEqual(invalid_upload.status_code, 400)


    def test_admin_petshop_registration_flow(self):
        admin_headers = self.criar_admin()
        petshop = self.client.post(
            "/api/petshops",
            headers=admin_headers,
            json={
                "nome_fantasia": "Pet Shop Central",
                "endereco": "Rua das Flores, 10",
                "cidade": "São Paulo",
                "estado": "SP",
                "cep": "01001-000",
                "email": "privado@example.com",
                "cnpj": "12.345.678/0001-90",
                "latitude": -23.5505,
                "longitude": -46.6333,
                "horario_funcionamento": "Segunda a sexta: 09:00-18:00; sábado: fechado",
            },
        )
        self.assertEqual(petshop.status_code, 201)
        horario_atualizado = (
            "Segunda-feira: 09:00-18:00; sábado: fechado"
        )
        atualizacao_horario = self.client.put(
            f"/api/petshops/{petshop.get_json()['petshop']['id']}",
            headers=admin_headers,
            json={
                "nome_fantasia": "Pet Shop Central Atualizado",
                "horario_funcionamento": horario_atualizado,
            },
        )
        self.assertEqual(atualizacao_horario.status_code, 200)
        self.assertEqual(
            atualizacao_horario.get_json()["petshop"]["nome_fantasia"],
            "Pet Shop Central Atualizado",
        )
        petshops = self.client.get("/api/petshops", headers=admin_headers)
        self.assertEqual(petshops.status_code, 200)
        self.assertEqual(petshops.get_json()[0]["latitude"], -23.5505)
        self.assertIsNone(petshops.get_json()[0]["usuario_id"])

        tutor_headers = self.criar_conta("tutor-sem-acesso-a-lojas@example.com")
        self.assertEqual(
            self.client.get("/api/petshops", headers=tutor_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                f"/api/petshops/{petshop.get_json()['petshop']['id']}",
                headers=tutor_headers,
                json={"nome_fantasia": "Alteração não autorizada"},
            ).status_code,
            403,
        )

        petshop_id = petshop.get_json()["petshop"]["id"]
        petshop_mapa = next(
            item
            for item in self.client.get(
                "/api/petshops/mapa"
            ).get_json()
            if item["id"] == petshop_id
        )
        self.assertEqual(petshop_mapa["cep"], "01001-000")
        self.assertEqual(
            petshop_mapa["tipo_estabelecimento"],
            "petshop",
        )
        self.assertTrue(petshop_mapa["ativo"])
        self.assertEqual(
            petshop_mapa["horario_funcionamento"],
            horario_atualizado,
        )
        self.assertNotIn("email", petshop_mapa)
        self.assertNotIn("cnpj", petshop_mapa)
        map_page = self.client.get("/mapa.html")
        self.assertIn(b"maplibreDisponivel", map_page.data)
        self.assertIn(b"carregarPetshops();", map_page.data)
        self.assertIn(b'id="petshopDetalhes"', map_page.data)
        self.assertIn(b"selecionarPetshop(petshop)", map_page.data)
        self.assertIn(b"marcadoresPorPetshop.set(petshop.id, marker)", map_page.data)
        self.assertIn(b"hours.js", map_page.data)
        self.assertIn(b'id="filtroAbertosHorarios"', map_page.data)
        self.assertIn(b'id="filtroPetshops"', map_page.data)
        self.assertIn(b'id="filtroVeterinarios"', map_page.data)
        self.assertIn(b"PETiskoHours.status", map_page.data)
        self.assertIn(b"tiles.openfreemap.org/styles/liberty", map_page.data)
        self.assertNotIn(b"{s}.tile.openstreetmap.org", map_page.data)
        self.assertNotIn(b"navigator.geolocation", map_page.data)
        my_pets_page = self.client.get("/meuspets.html")
        self.assertIn(b"PETiskoLocation.buscarPorCep", my_pets_page.data)
        self.assertIn(b"Ajustar ponto no mapa", my_pets_page.data)
        self.assertIn(b"Editar pet shop", my_pets_page.data)
        self.assertIn(b"Excluir pet shop", my_pets_page.data)
        self.assertIn(b"Editar veterin\xc3\xa1rio", my_pets_page.data)
        self.assertIn(b"Excluir veterin\xc3\xa1rio", my_pets_page.data)
        self.assertNotIn(b"navigator.geolocation", my_pets_page.data)
        edit_page = self.client.get(
            f"/cadastropetshop.html?editar={petshop.get_json()['petshop']['id']}"
        )
        self.assertEqual(edit_page.status_code, 200)
        self.assertIn(b"Salvar altera", edit_page.data)
        self.assertIn(b"Exibir estabelecimento no mapa", edit_page.data)
        self.assertIn(b"PETiskoAPI.hasAccessToken()", edit_page.data)
        self.assertNotIn(b"possuiSessao()", edit_page.data)

        invalid_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Admin",
                "email": "admin@example.com",
                "senha": "senha-segura",
                "tipo": "administrador",
            },
        )
        self.assertEqual(invalid_registration.status_code, 400)

    def test_admin_can_create_and_reclassify_veterinary_locations(self):
        admin_headers = self.criar_admin()
        registration = self.client.post(
            "/api/petshops",
            headers=admin_headers,
            json={
                "nome_fantasia": "Clínica Veterinária Central",
                "tipo_estabelecimento": "veterinario",
                "endereco": "Rua das Flores, 10",
                "cidade": "São Paulo",
                "estado": "SP",
                "latitude": -23.5505,
                "longitude": -46.6333,
            },
        )
        self.assertEqual(registration.status_code, 201)
        local_id = registration.get_json()["petshop"]["id"]
        self.assertEqual(
            registration.get_json()["petshop"]["tipo_estabelecimento"],
            "veterinario",
        )
        public_map = self.client.get("/api/petshops/mapa").get_json()
        public_petshop = next(
            item for item in public_map if item["id"] == local_id
        )
        self.assertEqual(
            public_petshop["tipo_estabelecimento"],
            "veterinario",
        )

        updated = self.client.put(
            f"/api/petshops/{local_id}",
            headers=admin_headers,
            json={"tipo_estabelecimento": "petshop"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(
            updated.get_json()["petshop"]["tipo_estabelecimento"],
            "petshop",
        )

        invalid_type = self.client.post(
            "/api/petshops",
            headers=admin_headers,
            json={"tipo_estabelecimento": "hotel"},
        )
        self.assertEqual(invalid_type.status_code, 400)

    def test_admin_can_delete_petshop_from_database_and_public_map(self):
        admin_headers = self.criar_admin()
        registration = self.client.post(
            "/api/petshops",
            headers=admin_headers,
            json={
                "nome_fantasia": "Pet Shop para excluir",
                "endereco": "Rua das Flores, 10",
                "cidade": "São Paulo",
                "estado": "SP",
                "latitude": -23.5505,
                "longitude": -46.6333,
            },
        )
        self.assertEqual(registration.status_code, 201)
        petshop_id = registration.get_json()["petshop"]["id"]
        tutor_headers = self.criar_conta("tutor-sem-permissao-excluir@example.com")

        forbidden = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=tutor_headers,
        )
        self.assertEqual(forbidden.status_code, 403)

        deleted = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=admin_headers,
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(
            self.client.get("/api/petshops/meus", headers=admin_headers).get_json(),
            [],
        )
        public_map_ids = {
            petshop["id"]
            for petshop in self.client.get("/api/petshops/mapa").get_json()
        }
        self.assertNotIn(petshop_id, public_map_ids)

    def test_pet_deletion_is_owner_only_and_cleans_related_records(self):
        owner_headers = self.criar_conta("tutor-dono-pet@example.com")
        other_headers = self.criar_conta("outro-tutor-pet@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=owner_headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        self.assertEqual(pet_response.status_code, 201)
        pet_id = pet_response.get_json()["pet"]["id"]

        with self.app.app_context():
            db.session.add(Vacina(
                pet_id=pet_id,
                nome="Antirrábica",
                data_aplicacao=date(2026, 1, 15),
            ))
            db.session.commit()

        unauthorized = self.client.delete(
            f"/api/pets/{pet_id}",
            headers=other_headers,
        )
        self.assertEqual(unauthorized.status_code, 404)

        deleted = self.client.delete(
            f"/api/pets/{pet_id}",
            headers=owner_headers,
        )
        self.assertEqual(deleted.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Pet, pet_id))
            self.assertEqual(
                Vacina.query.filter_by(pet_id=pet_id).count(),
                0,
            )

    def test_pet_with_consultations_cannot_be_deleted(self):
        tutor_headers = self.criar_conta("tutor-historico@example.com")
        pet_response = self.client.post(
            "/api/pets",
            headers=tutor_headers,
            json={"nome": "Nina", "especie": "Cachorro"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]
        consultation = self.client.post(
            "/api/consultas/cadastrar",
            headers=tutor_headers,
            json={
                "pet_id": pet_id,
                "data_consulta": "2026-01-15T10:00",
            },
        )
        self.assertEqual(consultation.status_code, 201)

        response = self.client.delete(
            f"/api/pets/{pet_id}",
            headers=tutor_headers,
        )
        self.assertEqual(response.status_code, 409)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Pet, pet_id))

    def test_only_admin_can_delete_petshops(self):
        admin_headers = self.criar_admin()
        tutor_headers = self.criar_conta("tutor-petshop@example.com")
        petshop_response = self.client.post(
            "/api/petshops",
            headers=admin_headers,
            json={
                "nome_fantasia": "Pet Shop do Dono",
                "endereco": "Rua Um, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "latitude": -25.095,
                "longitude": -50.161,
            },
        )
        self.assertEqual(petshop_response.status_code, 201)
        petshop_id = petshop_response.get_json()["petshop"]["id"]

        non_admin = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=tutor_headers,
        )
        self.assertEqual(
            non_admin.status_code,
            403,
        )

        admin_delete = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=admin_headers,
        )
        self.assertEqual(admin_delete.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(PetShop, petshop_id))

class DeveloperLayoutEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (
            patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite://"),
            patch.object(Config, "LAYOUT_EDITOR_ENABLED", True),
        ):
            cls.app = create_app()
        cls.app.config.update(TESTING=True)
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.drop_all()
            db.engine.dispose()

    def test_editor_is_local_and_saves_only_valid_css_adjustments(self):
        blocked = self.client.get(
            "/__dev/layout-editor",
            environ_overrides={"REMOTE_ADDR": "192.168.1.10"},
        )
        self.assertEqual(blocked.status_code, 404)

        page = self.client.get("/__dev/layout-editor")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Salvar no c\xc3\xb3digo", page.data)

        item = {
            "segments": [{
                "tag": "div",
                "id": "patient-box",
                "classes": ["patient-box"],
                "nth": 1,
            }],
            "x": 18,
            "y": -4,
            "width": 350,
            "height": 180,
            "color": "#123abc",
            "backgroundColor": "#ffffff",
            "fontSize": 18,
            "text": "Meu texto",
            "originalText": "Texto anterior",
        }
        with tempfile.TemporaryDirectory() as directory:
            css_path = os.path.join(directory, "layout-overrides.css")
            with open(css_path, "w", encoding="utf-8") as css_file:
                css_file.write("/* developer CSS */\n")
            with patch(
                "app.rota.dev_layout_editor.layout_css_path",
                return_value=Path(css_path),
            ):
                saved = self.client.post(
                    "/__dev/layout-editor/save",
                    json={"page": "prontuario", "items": [item]},
                )
                self.assertEqual(saved.status_code, 200)

                with open(css_path, encoding="utf-8") as css_file:
                    css = css_file.read()
                self.assertIn(
                    'html[data-layout-page="prontuario"] body > div#patient-box',
                    css,
                )
                self.assertIn("translate: 18px -4px !important;", css)
                self.assertIn("width: 350px !important;", css)
                self.assertIn("box-sizing: border-box !important;", css)
                self.assertIn("max-width: none !important;", css)
                self.assertIn("flex-basis: auto !important;", css)
                self.assertIn("height: 180px !important;", css)
                self.assertIn("color: #123abc !important;", css)
                self.assertIn("background-color: #ffffff !important;", css)
                self.assertIn("font-size: 18px !important;", css)

                state = self.client.get(
                    "/__dev/layout-editor/state/prontuario"
                )
                self.assertEqual(state.get_json()["items"], [item])

                invalid = self.client.post(
                    "/__dev/layout-editor/save",
                    json={
                        "page": "prontuario",
                        "items": [{
                            **item,
                            "segments": [{
                                **item["segments"][0],
                                "id": "x} body {",
                            }],
                        }],
                    },
                )
                self.assertEqual(invalid.status_code, 400)
                invalid_text = self.client.post(
                    "/__dev/layout-editor/save",
                    json={
                        "page": "prontuario",
                        "items": [{
                            **item,
                            "text": "x" * 501,
                        }],
                    },
                )
                self.assertEqual(invalid_text.status_code, 400)

                text_only_item = {
                    "segments": item["segments"],
                    "text": "Novo título",
                    "originalText": "Título anterior",
                }
                saved_text_only = self.client.post(
                    "/__dev/layout-editor/save",
                    json={
                        "page": "prontuario",
                        "items": [text_only_item],
                    },
                )
                self.assertEqual(saved_text_only.status_code, 200)
                self.assertEqual(
                    self.client.get(
                        "/__dev/layout-editor/state/prontuario"
                    ).get_json()["items"],
                    [text_only_item],
                )
                with open(css_path, encoding="utf-8") as css_file:
                    text_only_css = css_file.read()
                self.assertNotIn("translate:", text_only_css)
                self.assertNotIn("font-size:", text_only_css)

                page_background = self.client.post(
                    "/__dev/layout-editor/save",
                    json={
                        "page": "prontuario",
                        "items": [{
                            "segments": [],
                            "backgroundColor": "#123456",
                        }],
                    },
                )
                self.assertEqual(page_background.status_code, 200)
                with open(css_path, encoding="utf-8") as css_file:
                    background_css = css_file.read()
                self.assertIn(
                    'html[data-layout-page="prontuario"] body {',
                    background_css,
                )
                self.assertIn("background-color: #123456 !important;", background_css)

                reset = self.client.post(
                    "/__dev/layout-editor/save",
                    json={"page": "prontuario", "items": []},
                )
                self.assertEqual(reset.status_code, 200)
                self.assertEqual(
                    self.client.get(
                        "/__dev/layout-editor/state/prontuario"
                    ).get_json()["items"],
                    [],
                )

    def test_editor_saves_positions_for_svg_icons_and_images(self):
        items = [
            {
                "segments": [
                    {"tag": "svg", "id": "search-icon", "classes": [], "nth": 1}
                ],
                "x": 12,
                "y": -5,
            },
            {
                "segments": [
                    {"tag": "img", "id": "site-logo", "classes": [], "nth": 1}
                ],
                "x": -8,
                "y": 14,
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            css_path = os.path.join(directory, "layout-overrides.css")
            with open(css_path, "w", encoding="utf-8") as css_file:
                css_file.write("")
            with patch(
                "app.rota.dev_layout_editor.layout_css_path",
                return_value=Path(css_path),
            ):
                saved = self.client.post(
                    "/__dev/layout-editor/save",
                    json={"page": "index", "items": items},
                )
                self.assertEqual(saved.status_code, 200)
                with open(css_path, encoding="utf-8") as css_file:
                    css = css_file.read()

        self.assertIn("body > svg#search-icon", css)
        self.assertIn("translate: 12px -5px !important;", css)
        self.assertIn("body > img#site-logo", css)
        self.assertIn("translate: -8px 14px !important;", css)


class DatabaseConfigurationTests(unittest.TestCase):
    def test_secret_keys_are_required_in_production(self):
        with patch.dict(
            os.environ,
            {"APP_ENV": "production", "SECRET_KEY": ""},
            clear=True,
        ):
            with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
                get_secret_key("SECRET_KEY")

    def test_database_defaults_to_sqlite_without_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            url = make_url(get_database_uri())

        self.assertEqual(url.drivername, "sqlite")
        expected_suffix = os.path.join("app", "instance", "petisko.sqlite3")
        self.assertTrue(
            os.path.normcase(url.database).endswith(
                os.path.normcase(expected_suffix)
            )
        )

    def test_local_mysql_variables_use_embedded_sqlite_by_default(self):
        with patch.dict(
            os.environ,
            {
                "DB_HOST": "localhost",
                "DB_NAME": "petisko",
                "DB_USER": "root",
                "DB_PASSWORD": "local-password",
            },
            clear=True,
        ):
            url = make_url(get_database_uri())

        self.assertEqual(url.drivername, "sqlite")

    def test_sqlite_tables_are_created_when_the_site_starts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = os.path.join(temporary_directory, "fresh.sqlite3")
            with patch.object(
                Config,
                "SQLALCHEMY_DATABASE_URI",
                f"sqlite:///{database_path}",
            ):
                app = create_app()

            with app.app_context():
                tables = set(inspect(db.engine).get_table_names())
                db.engine.dispose()

        self.assertTrue({"usuarios", "pets", "petshops"} <= tables)
        self.assertNotIn("veterinarios", tables)

    def test_sqlite_existing_schema_is_not_changed_on_startup(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = os.path.join(temporary_directory, "existing.sqlite3")
            connection = sqlite3.connect(database_path)
            try:
                connection.execute(
                    "CREATE TABLE existing_marker (id INTEGER PRIMARY KEY)"
                )
            finally:
                connection.close()

            with patch.object(
                Config,
                "SQLALCHEMY_DATABASE_URI",
                f"sqlite:///{database_path}",
            ):
                app = create_app()

            with app.app_context():
                tables = set(inspect(db.engine).get_table_names())
                db.session.remove()
                db.engine.dispose()

        self.assertEqual(tables, {"existing_marker"})

    def test_database_url_supports_managed_postgresql_urls(self):
        with patch.dict(
            os.environ,
            {"DATABASE_URL": "postgres://db-user:p%40ss@db.example:5432/petisko"},
            clear=True,
        ):
            url = make_url(get_database_uri())

        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertEqual(url.password, "p@ss")
        self.assertEqual(url.host, "db.example")

    def test_production_config_requires_secrets_database_and_https_origins(self):
        config = {
            "APP_ENV": "production",
            "SECRET_KEY": "s" * 40,
            "JWT_SECRET_KEY": "j" * 40,
            "DATABASE_URL": "postgresql://db.example/petisko",
            "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg://db.example/petisko",
            "CORS_ORIGINS": ["https://petisko.example"],
            "UPLOAD_FOLDER": "/mnt/petisko-uploads",
            "LAYOUT_EDITOR_ENABLED": False,
            "PETISKO_ADMIN_PASSWORD": "senha-admin-teste",
        }
        validate_production_config(config)

        invalid_configs = (
            {**config, "SECRET_KEY": "curta"},
            {**config, "JWT_SECRET_KEY": "chave-jwt-desenvolvimento-petisko"},
            {**config, "JWT_SECRET_KEY": config["SECRET_KEY"]},
            {**config, "DATABASE_URL": None},
            {**config, "SQLALCHEMY_DATABASE_URI": "sqlite:///local.db"},
            {**config, "UPLOAD_FOLDER": None},
            {**config, "PETISKO_ADMIN_PASSWORD": None},
            {**config, "CORS_ORIGINS": ["*"]},
            {**config, "CORS_ORIGINS": ["http://petisko.example"]},
            {**config, "LAYOUT_EDITOR_ENABLED": True},
        )
        for invalid_config in invalid_configs:
            with self.subTest(config=invalid_config):
                with self.assertRaises(RuntimeError):
                    validate_production_config(invalid_config)

    def test_app_factory_uses_persistent_upload_root_and_cors_allowlist(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch.object(Config, "UPLOAD_FOLDER", temporary_directory),
                patch.object(Config, "CORS_ORIGINS", ["https://petisko.example"]),
                patch.object(
                    Config,
                    "SQLALCHEMY_DATABASE_URI",
                    "sqlite://",
                ),
            ):
                app = create_app()

            self.assertEqual(
                app.config["PET_UPLOAD_FOLDER"],
                os.path.join(temporary_directory, "pets"),
            )
            self.assertEqual(
                app.config["PETSHOP_UPLOAD_FOLDER"],
                os.path.join(temporary_directory, "petshops"),
            )

            response = app.test_client().get(
                "/",
                headers={"Origin": "https://petisko.example"},
            )
            self.assertEqual(
                response.headers.get("Access-Control-Allow-Origin"),
                "https://petisko.example",
            )
            response = app.test_client().get(
                "/",
                headers={"Origin": "https://other.example"},
            )
            self.assertIsNone(
                response.headers.get("Access-Control-Allow-Origin")
            )
            with app.app_context():
                db.drop_all()
                db.engine.dispose()

    def test_legacy_mysql_variables_escape_credentials(self):
        with patch.dict(
            os.environ,
            {
                "DB_HOST": "mysql.example",
                "DB_NAME": "petisko",
                "DB_USER": "db-user",
                "DB_PASSWORD": "p@ss:/word",
            },
            clear=True,
        ):
            url = make_url(get_database_uri())

        self.assertEqual(url.drivername, "mysql+mysqlconnector")
        self.assertEqual(url.password, "p@ss:/word")
        self.assertEqual(url.port, 3306)

if __name__ == "__main__":
    unittest.main()
