import unittest
from unittest.mock import patch

from app import create_app
from app.extt import db
from config import Config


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

    def test_all_html_templates_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        with self.client.get("/static/js/api.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"PETiskoAPI", response.data)

        for template in self.app.jinja_env.list_templates():
            if template.endswith(".html"):
                with self.subTest(template=template):
                    response = self.client.get(f"/{template}")
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("text/html", response.content_type)

        self.assertEqual(self.client.get("/pagina-inexistente.html").status_code, 404)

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
        headers = {"Authorization": f"Bearer {token}"}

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
                "data_nascimento": "2022-05-10",
                "peso": 4.2,
            },
        )
        self.assertEqual(create_pet.status_code, 201)

        pets = self.client.get("/api/pets", headers=headers)
        self.assertEqual(pets.status_code, 200)
        self.assertEqual([pet["nome"] for pet in pets.get_json()], ["Luna"])


if __name__ == "__main__":
    unittest.main()
