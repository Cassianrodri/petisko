from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extt import db
from app.modelo.pet import Pet


pets_bp = Blueprint("pets", __name__, url_prefix="/api/pets")


def converter_data_nascimento(valor):
    if valor is None or valor == "":
        return None

    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except (TypeError, ValueError) as erro:
        raise ValueError(
            "data_nascimento deve estar no formato YYYY-MM-DD"
        ) from erro


@pets_bp.route("", methods=["POST"])
@jwt_required()
def cadastrar_pet():

    usuario_id = get_jwt_identity()

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    nome = dados.get("nome")
    especie = dados.get("especie")

    if not nome or not especie:
        return jsonify({
            "erro": "Nome e espécie são obrigatórios"
        }), 400

    try:
        data_nascimento = converter_data_nascimento(
            dados.get("data_nascimento")
        )
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400

    pet = Pet(
        usuario_id=usuario_id,
        nome=nome,
        especie=especie,
        raca=dados.get("raca"),
        sexo=dados.get("sexo"),
        data_nascimento=data_nascimento,
        peso=dados.get("peso"),
        cor=dados.get("cor"),
        microchip=dados.get("microchip"),
        foto=dados.get("foto")
    )

    db.session.add(pet)
    db.session.commit()

    return jsonify({
        "mensagem": "Pet cadastrado com sucesso",
        "pet": {
            "id": pet.id,
            "usuario_id": pet.usuario_id,
            "nome": pet.nome,
            "especie": pet.especie,
            "raca": pet.raca,
            "sexo": pet.sexo,
            "data_nascimento": str(pet.data_nascimento)
                if pet.data_nascimento else None,
            "peso": float(pet.peso)
                if pet.peso else None,
            "cor": pet.cor,
            "microchip": pet.microchip,
            "foto": pet.foto
        }
    }), 201


@pets_bp.route("", methods=["GET"])
@jwt_required()
def listar_pets():

    usuario_id = get_jwt_identity()

    pets = Pet.query.filter_by(usuario_id=usuario_id).all()

    resultado = []

    for pet in pets:
        resultado.append({
            "id": pet.id,
            "usuario_id": pet.usuario_id,
            "nome": pet.nome,
            "especie": pet.especie,
            "raca": pet.raca,
            "sexo": pet.sexo,
            "data_nascimento": str(pet.data_nascimento)
                if pet.data_nascimento else None,
            "peso": float(pet.peso)
                if pet.peso else None,
            "cor": pet.cor,
            "microchip": pet.microchip,
            "foto": pet.foto
        })

    return jsonify(resultado), 200


@pets_bp.route("/<int:pet_id>", methods=["GET"])
@jwt_required()
def buscar_pet(pet_id):

    usuario_id = get_jwt_identity()

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    return jsonify({
        "id": pet.id,
        "usuario_id": pet.usuario_id,
        "nome": pet.nome,
        "especie": pet.especie,
        "raca": pet.raca,
        "sexo": pet.sexo,
        "data_nascimento": str(pet.data_nascimento)
            if pet.data_nascimento else None,
        "peso": float(pet.peso)
            if pet.peso else None,
        "cor": pet.cor,
        "microchip": pet.microchip,
        "foto": pet.foto
    }), 200


@pets_bp.route("/<int:pet_id>", methods=["PUT"])
@jwt_required()
def editar_pet(pet_id):

    usuario_id = get_jwt_identity()

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    if "nome" in dados:
        pet.nome = dados["nome"]

    if "especie" in dados:
        pet.especie = dados["especie"]

    if "raca" in dados:
        pet.raca = dados["raca"]

    if "sexo" in dados:
        pet.sexo = dados["sexo"]

    if "data_nascimento" in dados:
        try:
            pet.data_nascimento = converter_data_nascimento(
                dados["data_nascimento"]
            )
        except ValueError as erro:
            return jsonify({"erro": str(erro)}), 400

    if "peso" in dados:
        pet.peso = dados["peso"]

    if "cor" in dados:
        pet.cor = dados["cor"]

    if "microchip" in dados:
        pet.microchip = dados["microchip"]

    if "foto" in dados:
        pet.foto = dados["foto"]

    db.session.commit()

    return jsonify({
        "mensagem": "Pet atualizado com sucesso",
        "pet": {
            "id": pet.id,
            "usuario_id": pet.usuario_id,
            "nome": pet.nome,
            "especie": pet.especie,
            "raca": pet.raca,
            "sexo": pet.sexo,
            "data_nascimento": str(pet.data_nascimento)
                if pet.data_nascimento else None,
            "peso": float(pet.peso)
                if pet.peso else None,
            "cor": pet.cor,
            "microchip": pet.microchip,
            "foto": pet.foto
        }
    }), 200


@pets_bp.route("/<int:pet_id>", methods=["DELETE"])
@jwt_required()
def excluir_pet(pet_id):

    usuario_id = get_jwt_identity()

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    db.session.delete(pet)
    db.session.commit()

    return jsonify({
        "mensagem": "Pet excluído com sucesso"
    }), 200