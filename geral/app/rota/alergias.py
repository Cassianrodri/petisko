from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app.extt import db
from app.modelo.alergia import Alergia
from app.modelo.pet import Pet
from app.seguranca.permissoes import exigir_tipo


alergias_bp = Blueprint(
    "alergias",
    __name__,
    url_prefix="/api/alergias",
)


def transformar_alergia(alergia):
    return {
        "id": alergia.id,
        "pet_id": alergia.pet_id,
        "nome": alergia.nome,
        "observacoes": alergia.observacoes,
        "criado_em": str(alergia.criado_em),
    }


@alergias_bp.route("", methods=["POST"])
@exigir_tipo("tutor")
def cadastrar_alergia():
    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    pet_id = dados.get("pet_id")
    nome = dados.get("nome")
    if not isinstance(pet_id, int) or isinstance(pet_id, bool) or pet_id <= 0:
        return jsonify({"erro": "Pet inválido"}), 400
    if not isinstance(nome, str) or not nome.strip():
        return jsonify({"erro": "Nome da alergia é obrigatório"}), 400

    pet = db.session.get(Pet, pet_id)
    if not pet:
        return jsonify({"erro": "Pet não encontrado"}), 404
    if str(pet.usuario_id) != str(get_jwt_identity()):
        return jsonify({
            "erro": "Você não possui autorização para alterar este pet"
        }), 403

    observacoes = dados.get("observacoes")
    if observacoes is not None and not isinstance(observacoes, str):
        return jsonify({"erro": "Observações inválidas"}), 400

    alergia = Alergia(
        pet_id=pet.id,
        nome=nome.strip(),
        observacoes=observacoes.strip() if observacoes else None,
    )
    db.session.add(alergia)
    db.session.commit()

    return jsonify({
        "mensagem": "Alergia cadastrada com sucesso",
        "alergia": transformar_alergia(alergia),
    }), 201


@alergias_bp.route("/pet/<int:pet_id>", methods=["GET"])
@exigir_tipo("tutor")
def listar_alergias(pet_id):
    pet = db.session.get(Pet, pet_id)
    if not pet:
        return jsonify({"erro": "Pet não encontrado"}), 404
    if str(pet.usuario_id) != str(get_jwt_identity()):
        return jsonify({
            "erro": (
                "Você não possui autorização para visualizar as alergias "
                "deste pet"
            )
        }), 403

    alergias = Alergia.query.filter_by(pet_id=pet.id).order_by(
        Alergia.nome.asc()
    ).all()
    return jsonify([transformar_alergia(alergia) for alergia in alergias]), 200
