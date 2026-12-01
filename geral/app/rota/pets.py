from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, request, jsonify, send_from_directory
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy.exc import SQLAlchemyError

from app.extt import db
from app.modelo.acesso_pet import AcessoPet
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.consulta import Consulta
from app.modelo.consulta_responsavel import ConsultaResponsavel
from app.modelo.alergia import Alergia
from app.modelo.notificacao import Notificacao
from app.modelo.pet import Pet
from app.modelo.vacina import Vacina
from app.seguranca.permissoes import exigir_tipo


pets_bp = Blueprint("pets", __name__, url_prefix="/api/pets")
FORMATOS_FOTO = {
    ".jpg": ("jpeg", lambda conteudo: conteudo.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("jpeg", lambda conteudo: conteudo.startswith(b"\xff\xd8\xff")),
    ".png": ("png", lambda conteudo: conteudo.startswith(b"\x89PNG\r\n\x1a\n")),
    ".webp": (
        "webp",
        lambda conteudo: (
            conteudo.startswith(b"RIFF")
            and conteudo[8:12] == b"WEBP"
        ),
    ),
}


def converter_data_nascimento(valor):
    if valor is None or valor == "":
        return None

    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except (TypeError, ValueError) as erro:
        raise ValueError(
            "data_nascimento deve estar no formato YYYY-MM-DD"
        ) from erro


@pets_bp.route("/<int:pet_id>/foto", methods=["POST"])
@exigir_tipo("tutor", "petshop")
def atualizar_foto_pet(pet_id):
    usuario_id = get_jwt_identity()
    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({"erro": "Pet não encontrado"}), 404

    arquivo = request.files.get("foto")
    if not arquivo or not arquivo.filename:
        return jsonify({"erro": "Selecione uma foto para enviar."}), 400

    extensao = Path(arquivo.filename).suffix.lower()
    formato = FORMATOS_FOTO.get(extensao)
    if not formato:
        return jsonify({
            "erro": "Formato inválido. Envie uma imagem JPG, PNG ou WEBP."
        }), 400

    assinatura = arquivo.read(12)
    arquivo.seek(0)
    _, validar_assinatura = formato
    if not validar_assinatura(assinatura):
        return jsonify({
            "erro": "O arquivo enviado não corresponde a uma imagem válida."
        }), 400

    diretorio = Path(current_app.config["PET_UPLOAD_FOLDER"])
    diretorio.mkdir(parents=True, exist_ok=True)
    nome_arquivo = f"{pet.id}_{uuid4().hex}.{extensao.lstrip('.')}"
    caminho_arquivo = diretorio / nome_arquivo
    arquivo.save(caminho_arquivo)

    foto_anterior = pet.foto
    pet.foto = nome_arquivo
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        caminho_arquivo.unlink(missing_ok=True)
        raise

    if foto_anterior and Path(foto_anterior).name == foto_anterior:
        caminho_anterior = diretorio / foto_anterior
        if caminho_anterior.is_file():
            caminho_anterior.unlink()

    return jsonify({
        "mensagem": "Foto do pet atualizada com sucesso.",
        "foto": pet.foto
    }), 200


@pets_bp.route("/<int:pet_id>/foto", methods=["GET"])
@jwt_required()
def obter_foto_pet(pet_id):
    usuario_id = get_jwt_identity()
    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({"erro": "Pet não encontrado"}), 404

    if not pet.foto or Path(pet.foto).name != pet.foto:
        return jsonify({"erro": "Foto do pet não encontrada"}), 404

    return send_from_directory(
        current_app.config["PET_UPLOAD_FOLDER"],
        pet.foto,
        mimetype=f"image/{Path(pet.foto).suffix.lstrip('.').replace('jpg', 'jpeg')}",
    )


@pets_bp.route("", methods=["POST"])
@exigir_tipo("tutor", "petshop")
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
@exigir_tipo("tutor", "petshop")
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
@exigir_tipo("tutor", "petshop")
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

    if (
        Consulta.query.filter_by(pet_id=pet.id).first()
        or ConsultaResponsavel.query.filter_by(pet_id=pet.id).first()
    ):
        return jsonify({
            "erro": (
                "Este pet tem consultas no prontuário e não pode ser excluído. "
                "O histórico médico precisa ser preservado."
            )
        }), 409

    diretorio = Path(current_app.config["PET_UPLOAD_FOLDER"])
    foto_pet = pet.foto
    db.session.query(AnimalPerdido).filter_by(pet_id=pet.id).delete(
        synchronize_session=False
    )
    db.session.query(Vacina).filter_by(pet_id=pet.id).delete(
        synchronize_session=False
    )
    db.session.query(Alergia).filter_by(pet_id=pet.id).delete(
        synchronize_session=False
    )
    db.session.query(AcessoPet).filter_by(pet_id=pet.id).delete(
        synchronize_session=False
    )
    db.session.query(Notificacao).filter_by(pet_id=pet.id).delete(
        synchronize_session=False
    )
    db.session.delete(pet)
    db.session.commit()

    if foto_pet and Path(foto_pet).name == foto_pet:
        (diretorio / foto_pet).unlink(missing_ok=True)

    return jsonify({
        "mensagem": (
            "Pet e registros associados excluídos com sucesso."
        )
    }), 200