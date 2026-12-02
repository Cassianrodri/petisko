import unittest
import os
import runpy
import tempfile
from datetime import date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from sqlalchemy import inspect
from sqlalchemy.engine import make_url
from flask_jwt_extended import create_access_token

from app import create_app
from app.extt import db
from app.modelo.consulta import Consulta
from app.modelo.pet import Pet
from app.modelo.petshop import PetShop
from app.modelo.usuario import Usuario
from app.modelo.vacina import Vacina
from app.modelo.veterinario import Veterinario
from config import Config, get_database_uri


class WebIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite://"):
            cls.app = create_app()

        cls.app.config.update(TESTING=True)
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

    def criar_conta(self, email, tipo="tutor"):
        cadastro = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": email.split("@", maxsplit=1)[0],
                "email": email,
                "senha": "senha-segura",
                "tipo": tipo,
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

    def test_run_script_listens_on_network_interface_and_configured_port(self):
        with (
            patch.dict(os.environ, {"PORT": "8080", "FLASK_DEBUG": "0"}),
            patch("flask.app.Flask.run") as flask_run,
        ):
            runpy.run_path("run.py", run_name="__main__")

        flask_run.assert_called_once_with(
            host="0.0.0.0",
            port=8080,
            debug=False,
            use_reloader=False,
        )

    def test_all_html_templates_are_served(self):
        home_page = self.client.get("/")
        self.assertEqual(home_page.status_code, 200)
        self.assertIn(b"30000", home_page.data)
        self.assertIn(b"mapaPetshopsHome", home_page.data)
        self.assertIn(b"/api/petshops/mapa", home_page.data)
        self.assertIn(b"buscarCepPetshopsHome", home_page.data)
        self.assertIn(b"PETiskoLocation.buscarPorCep", home_page.data)
        self.assertNotIn(b"navigator.geolocation", home_page.data)
        self.assertIn(b'id="animaisPerdidosHome"', home_page.data)
        self.assertIn(b'PETiskoAPI.request("/api/animais-perdidos")', home_page.data)
        self.assertIn(b"EXEMPLO", home_page.data)

        self.assertIn(b"tiles.openfreemap.org/styles/liberty", home_page.data)
        with self.client.get("/static/js/api.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"PETiskoAPI", response.data)
            self.assertIn(b"/api/auth/refresh", response.data)
            self.assertIn(b"Token has expired", response.data)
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
            self.assertIn(b"access_token", response.data)
            self.assertIn(b"Entre ou crie uma conta para cadastrar o pet shop", response.data)
            self.assertIn(b"horariosPetshopEditor", response.data)
            self.assertIn(b"hours-editor.js", response.data)
            self.assertNotIn(b"obterLocalizacaoPetshop", response.data)
            self.assertNotIn(b"navigator.geolocation", response.data)

        with self.client.get("/mapa.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"30000", response.data)
            self.assertIn(b"buscarCepPetshops", response.data)
            self.assertIn(b"PETiskoLocation.buscarPorCep", response.data)
            self.assertNotIn(b"navigator.geolocation", response.data)

        with self.client.get("/consultas.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'id="consultaForm"', response.data)
            self.assertIn(b"/api/consultas/cadastrar", response.data)

        with self.client.get("/vacinas.html") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'id="vacinaForm"', response.data)
            self.assertIn(b"/api/vacinas/cadastrar", response.data)

        my_pets_page = self.client.get("/meuspets.html")
        self.assertIn(b"api/pets/", my_pets_page.data)
        self.assertIn(b"api/petshops/meus", my_pets_page.data)
        self.assertIn(b"Cadastrar outro pet shop", my_pets_page.data)
        self.assertIn(b"Ajustar ", my_pets_page.data)
        self.assertIn(b"horario_funcionamento: horario", my_pets_page.data)
        self.assertIn(b"Excluir pet", my_pets_page.data)
        profile_page = self.client.get("/perfil.html")
        self.assertIn(b"excluirContaVeterinario", profile_page.data)
        self.assertIn(b'method: "DELETE"', profile_page.data)
        lost_animals_page = self.client.get("/animaisperdidos.html")
        self.assertIn(b'PETiskoAPI.request("/api/animais-perdidos")', lost_animals_page.data)
        self.assertIn(b'id="alertaForm" hidden', lost_animals_page.data)
        self.assertIn(b'id="cadastroAlerta" class="pet-feed-card p-3 p-md-4" hidden', lost_animals_page.data)
        self.assertIn(b"EXEMPLO", lost_animals_page.data)
        self.assertLess(
            lost_animals_page.data.index(b'id="feedAnimais"'),
            lost_animals_page.data.index(b'id="cadastroAlerta"'),
        )
        settings_page = self.client.get("/configuracoes.html")
        self.assertIn(b'id="modoTelaEscura"', settings_page.data)
        support_page = self.client.get("/suporte.html")
        self.assertIn(b'fetch(\'/api/suporte\'', support_page.data)
        self.assertNotIn(b"formsubmit.co", support_page.data)

        for template in self.app.jinja_env.list_templates():
            if template.endswith(".html"):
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
            "index.html",
            "meuspets.html",
            "perfil.html",
            "suporte.html",
            "vacinas.html",
        )
        for page in pages:
            with self.subTest(page=page):
                response = self.client.get(f"/{page}")
                self.assertEqual(response.status_code, 200)
                self.assertIn(b">p\xc3\xa1gina inicial</a>", response.data)
                self.assertNotIn(b">mais</a>", response.data.lower())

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
            patch("app.rota.suporte.smtplib.SMTP") as smtp_factory,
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
            patch("app.rota.suporte.smtplib.SMTP") as smtp_factory,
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

        pets = self.client.get("/api/pets", headers=headers)
        self.assertEqual(pets.status_code, 200)
        self.assertEqual([pet["nome"] for pet in pets.get_json()], ["Luna"])

    def test_tutors_and_petshop_accounts_can_register_pets_and_stores(self):
        for account_type in ("tutor", "petshop"):
            with self.subTest(account_type=account_type):
                headers = self.criar_conta(
                    f"{account_type}@example.com",
                    tipo=account_type,
                )
                pet = self.client.post(
                    "/api/pets",
                    headers=headers,
                    json={"nome": "Luna", "especie": "Gato"},
                )
                self.assertEqual(pet.status_code, 201)

                petshop = self.client.post(
                    "/api/petshops",
                    headers=headers,
                    json={
                        "nome_fantasia": f"Loja {account_type}",
                        "endereco": "Rua Um, 10",
                        "cidade": "Ponta Grossa",
                        "estado": "PR",
                        "latitude": -25.095,
                        "longitude": -50.161,
                    },
                )
                self.assertEqual(petshop.status_code, 201)
                second_petshop = self.client.post(
                    "/api/petshops",
                    headers=headers,
                    json={
                        "nome_fantasia": f"Filial {account_type}",
                        "endereco": "Rua Dois, 20",
                        "cidade": "Ponta Grossa",
                        "estado": "PR",
                        "latitude": -25.096,
                        "longitude": -50.162,
                    },
                )
                self.assertEqual(second_petshop.status_code, 201)
                meus_petshops = self.client.get(
                    "/api/petshops/meus",
                    headers=headers,
                )
                self.assertEqual(meus_petshops.status_code, 200)
                self.assertEqual(
                    [
                        item["nome_fantasia"]
                        for item in meus_petshops.get_json()
                    ],
                    [f"Loja {account_type}", f"Filial {account_type}"],
                )
                self.assertEqual(
                    self.client.get(
                        "/api/petshops/me",
                        headers=headers,
                    ).get_json()["id"],
                    petshop.get_json()["petshop"]["id"],
                )
                self.assertEqual(
                    self.client.get(
                        "/api/pets",
                        headers=headers,
                    ).get_json()[0]["nome"],
                    "Luna",
                )

    def test_petshop_registration_requires_map_location(self):
        headers = self.criar_conta("petshop-sem-localizacao@example.com")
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
        self.assertEqual(self.client.get("/api/petshops/mapa").get_json(), [])

    def test_petshop_registration_automatically_locates_completed_cep(self):
        response = self.client.get("/cadastropetshop.html")

        self.assertEqual(response.status_code, 200)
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
            "Segunda a sexta: 09:00-18:00; sábado: fechado".encode(),
            response.data,
        )

    def test_existing_petshop_can_add_location_and_appear_on_map(self):
        headers = self.criar_conta(
            "petshop-localizacao-antiga@example.com",
            tipo="petshop",
        )
        with self.app.app_context():
            usuario = Usuario.query.filter_by(
                email="petshop-localizacao-antiga@example.com"
            ).first()
            petshop = PetShop(
                usuario_id=usuario.id,
                nome_fantasia="Pet Shop antigo",
                endereco="Rua Um, 10",
                cidade="Ponta Grossa",
                estado="PR",
            )
            db.session.add(petshop)
            db.session.commit()
            petshop_id = petshop.id

        unlocated = self.client.get("/api/petshops/mapa").get_json()
        self.assertEqual(len(unlocated), 1)
        self.assertIsNone(unlocated[0]["latitude"])
        self.assertIsNone(unlocated[0]["longitude"])

        response = self.client.put(
            f"/api/petshops/{petshop_id}",
            headers=headers,
            json={"latitude": -25.095, "longitude": -50.161},
        )

        self.assertEqual(response.status_code, 200)
        map_petshops = self.client.get("/api/petshops/mapa").get_json()
        self.assertEqual([shop["id"] for shop in map_petshops], [petshop_id])

    def test_public_registrations_are_shared_with_other_clients(self):
        public_client = self.app.test_client()
        petshop_headers = self.criar_conta(
            "petshop-compartilhado@example.com",
            tipo="petshop",
        )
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
        petshops = public_client.get("/api/petshops/mapa").get_json()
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
                "cpf": "123.456.789-00",
            },
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.get_json()["usuario"]["telefone"], "(42) 98888-1111")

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
                "veterinario": "Dra. Silva",
                "motivo": "Consulta de rotina",
            },
        )
        self.assertEqual(consultation.status_code, 201)
        self.assertEqual(
            consultation.get_json()["consulta"]["veterinario"],
            "Dra. Silva",
        )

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
                    "veterinario": "Dra. Silva",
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

    def test_lost_animals_are_publicly_visible_without_pet_registration(self):
        public_page = self.client.get("/animaisperdidos.html")
        self.assertEqual(public_page.status_code, 200)
        self.assertIn(b"30000", public_page.data)
        self.assertIn(b'Consulte os an', public_page.data)
        self.assertIn(b'id="alertaPetModo"', public_page.data)
        self.assertIn(b'id="alertaNovoPetNome"', public_page.data)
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
            },
        )

        self.assertEqual(response.status_code, 201)
        animal = response.get_json()["animal_perdido"]
        self.assertEqual(animal["pet_nome"], "Pipoca")
        self.assertEqual(animal["pet_especie"], "Gato")
        self.assertEqual(animal["pet_cor"], "Branca")
        with self.app.app_context():
            self.assertEqual(Pet.query.count(), 1)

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
            self.assertEqual(Pet.query.count(), 1)

        veterinarian_headers = self.criar_conta(
            "veterinario-cadastro-direto@example.com",
            tipo="veterinario",
        )
        forbidden_response = self.client.post(
            "/api/animais-perdidos",
            headers=veterinarian_headers,
            json={
                "pet": {"nome": "Frajola", "especie": "Gato"},
                "data_desaparecimento": "2026-10-28 15:30:00",
                "local_desaparecimento": "Rua das Flores",
                "cidade": "Ponta Grossa",
                "estado": "PR",
            },
        )
        self.assertEqual(forbidden_response.status_code, 403)
        with self.app.app_context():
            self.assertEqual(Pet.query.count(), 1)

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


    def test_veterinarians_cannot_change_pet_information(self):
        registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Clínica Veterinária",
                "email": "vet@example.com",
                "senha": "senha-segura",
                "tipo": "veterinario",
            },
        )
        self.assertEqual(registration.status_code, 201)

        login = self.client.post(
            "/api/auth/login",
            json={"email": "vet@example.com", "senha": "senha-segura"},
        )
        token = login.get_json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        create_pet = self.client.post(
            "/api/pets",
            headers=headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        self.assertEqual(create_pet.status_code, 403)

        tutor_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Tutor Teste",
                "email": "tutor@example.com",
                "senha": "senha-segura",
            },
        )
        self.assertEqual(tutor_registration.status_code, 201)

        tutor_login = self.client.post(
            "/api/auth/login",
            json={"email": "tutor@example.com", "senha": "senha-segura"},
        )
        tutor_headers = {
            "Authorization": f"Bearer {tutor_login.get_json()['access_token']}"
        }
        tutor_pet = self.client.post(
            "/api/pets",
            headers=tutor_headers,
            json={"nome": "Luna", "especie": "Gato"},
        )
        self.assertEqual(tutor_pet.status_code, 201)
        pet_id = tutor_pet.get_json()["pet"]["id"]

        edit_pet = self.client.put(
            f"/api/pets/{pet_id}",
            headers=headers,
            json={"nome": "Luna Atualizada"},
        )
        self.assertEqual(edit_pet.status_code, 403)

        delete_pet = self.client.delete(
            f"/api/pets/{pet_id}",
            headers=headers,
        )
        self.assertEqual(delete_pet.status_code, 403)


    def test_veterinarian_and_petshop_registration_flows(self):
        veterinarian_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Dra. Vet",
                "email": "vet@example.com",
                "senha": "senha-segura",
                "tipo": "veterinario",
            },
        )
        self.assertEqual(veterinarian_registration.status_code, 201)
        veterinarian_login = self.client.post(
            "/api/auth/login",
            json={"email": "vet@example.com", "senha": "senha-segura"},
        )
        veterinarian_token = veterinarian_login.get_json()["access_token"]
        veterinarian_headers = {
            "Authorization": f"Bearer {veterinarian_token}"
        }
        veterinarian = self.client.post(
            "/api/veterinarios",
            headers=veterinarian_headers,
            json={"crmv": "CRMV-123", "cidade": "São Paulo", "estado": "SP"},
        )
        self.assertEqual(veterinarian.status_code, 201)

        petshop_registration = self.client.post(
            "/api/auth/cadastro",
            json={
                "nome": "Loja Pet",
                "email": "petshop@example.com",
                "senha": "senha-segura",
                "tipo": "petshop",
            },
        )
        self.assertEqual(petshop_registration.status_code, 201)
        petshop_login = self.client.post(
            "/api/auth/login",
            json={"email": "petshop@example.com", "senha": "senha-segura"},
        )
        petshop_token = petshop_login.get_json()["access_token"]
        petshop_headers = {"Authorization": f"Bearer {petshop_token}"}
        petshop = self.client.post(
            "/api/petshops",
            headers=petshop_headers,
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
            headers=petshop_headers,
            json={"horario_funcionamento": horario_atualizado},
        )
        self.assertEqual(atualizacao_horario.status_code, 200)
        petshops = self.client.get("/api/petshops", headers=petshop_headers)
        self.assertEqual(petshops.status_code, 200)
        self.assertEqual(petshops.get_json()[0]["latitude"], -23.5505)

        petshops_map = self.client.get("/api/petshops/mapa")
        self.assertEqual(petshops_map.status_code, 200)
        self.assertEqual(petshops_map.get_json()[0]["cep"], "01001-000")
        self.assertTrue(petshops_map.get_json()[0]["ativo"])
        self.assertEqual(
            petshops_map.get_json()[0]["horario_funcionamento"],
            horario_atualizado,
        )
        self.assertNotIn("email", petshops_map.get_json()[0])
        self.assertNotIn("cnpj", petshops_map.get_json()[0])
        map_page = self.client.get("/mapa.html")
        self.assertIn(b"maplibreDisponivel", map_page.data)
        self.assertIn(b"carregarPetshops();", map_page.data)
        self.assertIn(b'id="petshopDetalhes"', map_page.data)
        self.assertIn(b"selecionarPetshop(petshop)", map_page.data)
        self.assertIn(b"marcadoresPorPetshop.set(petshop.id, marker)", map_page.data)
        self.assertIn(b"hours.js", map_page.data)
        self.assertIn(b'id="filtroAbertosHorarios"', map_page.data)
        self.assertIn(b"PETiskoHours.status", map_page.data)
        self.assertIn(b"tiles.openfreemap.org/styles/liberty", map_page.data)
        self.assertNotIn(b"{s}.tile.openstreetmap.org", map_page.data)
        self.assertNotIn(b"navigator.geolocation", map_page.data)
        my_pets_page = self.client.get("/meuspets.html")
        self.assertIn(b"PETiskoLocation.buscarPorCep", my_pets_page.data)
        self.assertIn(b"Ajustar ponto no mapa", my_pets_page.data)
        self.assertNotIn(b"navigator.geolocation", my_pets_page.data)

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
        veterinarian_headers = self.criar_conta(
            "veterinario-historico@example.com",
            tipo="veterinario",
        )
        pet_response = self.client.post(
            "/api/pets",
            headers=tutor_headers,
            json={"nome": "Nina", "especie": "Cachorro"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]
        veterinarian_response = self.client.post(
            "/api/veterinarios",
            headers=veterinarian_headers,
            json={"crmv": "CRMV-HIST-1"},
        )
        veterinarian_id = veterinarian_response.get_json()["veterinario"]["id"]

        with self.app.app_context():
            db.session.add(Consulta(
                pet_id=pet_id,
                veterinario_id=veterinarian_id,
                data_consulta=datetime(2026, 1, 15, 10, 0),
            ))
            db.session.commit()

        response = self.client.delete(
            f"/api/pets/{pet_id}",
            headers=tutor_headers,
        )
        self.assertEqual(response.status_code, 409)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Pet, pet_id))

    def test_petshop_deletion_is_limited_to_its_owner(self):
        owner_headers = self.criar_conta(
            "petshop-dono@example.com",
            tipo="petshop",
        )
        other_headers = self.criar_conta(
            "outro-petshop@example.com",
            tipo="petshop",
        )
        tutor_headers = self.criar_conta("tutor-petshop@example.com")
        petshop_response = self.client.post(
            "/api/petshops",
            headers=owner_headers,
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

        own_petshop = self.client.get(
            "/api/petshops/me",
            headers=owner_headers,
        )
        self.assertEqual(own_petshop.status_code, 200)
        self.assertEqual(own_petshop.get_json()["id"], petshop_id)

        other_owner = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=other_headers,
        )
        self.assertEqual(other_owner.status_code, 404)
        non_petshop = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=tutor_headers,
        )
        self.assertEqual(non_petshop.status_code, 404)
        self.assertEqual(
            self.client.get(
                "/api/petshops/me",
                headers=other_headers,
            ).status_code,
            404,
        )

        owner_delete = self.client.delete(
            f"/api/petshops/{petshop_id}",
            headers=owner_headers,
        )
        self.assertEqual(owner_delete.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(PetShop, petshop_id))

    def test_veterinarian_can_delete_account_while_preserving_medical_history(self):
        veterinarian_headers = self.criar_conta(
            "vet-exclusao@example.com",
            tipo="veterinario",
        )
        tutor_headers = self.criar_conta("tutor-consulta@example.com")
        veterinarian_profile = self.client.get(
            "/api/auth/perfil",
            headers=veterinarian_headers,
        ).get_json()
        veterinarian_id_usuario = veterinarian_profile["id"]
        veterinarian_response = self.client.post(
            "/api/veterinarios",
            headers=veterinarian_headers,
            json={
                "crmv": "CRMV-EXCLUSAO-1",
                "telefone_profissional": "999999999",
                "endereco": "Rua profissional, 10",
                "cidade": "Ponta Grossa",
                "estado": "PR",
                "descricao": "Dados particulares",
            },
        )
        veterinarian_id = veterinarian_response.get_json()["veterinario"]["id"]
        pet_response = self.client.post(
            "/api/pets",
            headers=tutor_headers,
            json={"nome": "Mel", "especie": "Cachorro"},
        )
        pet_id = pet_response.get_json()["pet"]["id"]

        with self.app.app_context():
            db.session.add_all([
                Consulta(
                    pet_id=pet_id,
                    veterinario_id=veterinarian_id,
                    data_consulta=datetime(2026, 2, 1, 9, 0),
                ),
                Vacina(
                    pet_id=pet_id,
                    nome="V8",
                    data_aplicacao=date(2026, 2, 1),
                    veterinario="Veterinário registrado",
                ),
            ])
            db.session.commit()

        denied = self.client.delete(
            "/api/auth/perfil",
            headers=tutor_headers,
        )
        self.assertEqual(denied.status_code, 403)

        deleted = self.client.delete(
            "/api/auth/perfil",
            headers=veterinarian_headers,
        )
        self.assertEqual(deleted.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Usuario, veterinarian_id_usuario))
            professional_record = db.session.get(Veterinario, veterinarian_id)
            self.assertIsNotNone(professional_record)
            self.assertIsNone(professional_record.usuario_id)
            self.assertEqual(professional_record.crmv, "CRMV-EXCLUSAO-1")
            self.assertIsNone(professional_record.telefone_profissional)
            self.assertIsNone(professional_record.endereco)
            self.assertEqual(Consulta.query.filter_by(
                veterinario_id=veterinarian_id
            ).count(), 1)
            self.assertEqual(Vacina.query.filter_by(pet_id=pet_id).count(), 1)

        old_token_profile = self.client.get(
            "/api/auth/perfil",
            headers=veterinarian_headers,
        )
        self.assertEqual(old_token_profile.status_code, 404)

    def test_veterinarian_account_deletion_is_blocked_if_it_owns_pets(self):
        veterinarian_headers = self.criar_conta(
            "vet-com-pet@example.com",
            tipo="veterinario",
        )
        veterinarian_id_usuario = self.client.get(
            "/api/auth/perfil",
            headers=veterinarian_headers,
        ).get_json()["id"]
        with self.app.app_context():
            db.session.add(Pet(
                usuario_id=veterinarian_id_usuario,
                nome="Pet vinculado",
                especie="Gato",
            ))
            db.session.commit()

        response = self.client.delete(
            "/api/auth/perfil",
            headers=veterinarian_headers,
        )
        self.assertEqual(response.status_code, 409)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(
                Usuario,
                veterinarian_id_usuario,
            ))


class DatabaseConfigurationTests(unittest.TestCase):
    def test_database_defaults_to_sqlite_without_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            url = make_url(get_database_uri())

        self.assertEqual(url.drivername, "sqlite")
        self.assertTrue(url.database.endswith("app/instance/petisko.sqlite3"))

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

        self.assertTrue({"usuarios", "pets", "veterinarios", "petshops"} <= tables)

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
