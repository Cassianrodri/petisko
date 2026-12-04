from flask import Blueprint, request, jsonify
from datetime import datetime
import secrets

from flask_jwt_extended import get_jwt_identity

from app.extt import db
from app.modelo.acesso_pet import AcessoPet
from app.modelo.pet import Pet
from app.seguranca.permissoes import exigir_tipo


acessos_pets_bp = Blueprint(
    "acessos_pets",
    __name__,
    url_prefix="/api/acessos-pets"
)




def transformar_acesso(acesso):
    return {
        "id": acesso.id,
        "pet_id": acesso.pet_id,
        "codigo": acesso.codigo,
        "status": acesso.status,
        "criado_em": str(acesso.criado_em),
        "atualizado_em": str(acesso.atualizado_em)
    }



@acessos_pets_bp.route(
    "/pet/<int:pet_id>",
    methods=["POST"]
)
@exigir_tipo("tutor")
def gerar_codigo_acesso(pet_id):

    usuario_id = get_jwt_identity()

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado ou não pertence ao usuário"
        }), 404

    codigo = secrets.token_hex(4).upper()

    acesso = AcessoPet(
        pet_id=pet_id,
        codigo=codigo,
        status="pendente",
        criado_em=datetime.utcnow(),
        atualizado_em=datetime.utcnow()
    )

    db.session.add(acesso)
    db.session.commit()

    return jsonify({
        "mensagem": "Código de acesso gerado com sucesso",
        "acesso": transformar_acesso(acesso)
    }), 201




@acessos_pets_bp.route(
    "/solicitar",
    methods=["POST"]
)
def solicitar_acesso():

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    codigo = dados.get("codigo")

    if not codigo:
        return jsonify({
            "erro": "Código é obrigatório"
        }), 400

    acesso = AcessoPet.query.filter_by(
        codigo=codigo
    ).first()

    if not acesso:
        return jsonify({
            "erro": "Código de acesso inválido"
        }), 404

    if acesso.status != "pendente":
        return jsonify({
            "erro": "Este código já foi utilizado"
        }), 400

    return jsonify({
        "mensagem": "Solicitação de acesso registrada",
        "acesso": transformar_acesso(acesso)
    }), 200




@acessos_pets_bp.route(
    "/pet/<int:pet_id>",
    methods=["GET"]
)
@exigir_tipo("tutor")
def listar_acessos(pet_id):

    usuario_id = get_jwt_identity()

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado ou não pertence ao usuário"
        }), 404

    acessos = AcessoPet.query.filter_by(
        pet_id=pet_id
    ).all()

    resultado = []

    for acesso in acessos:
        resultado.append(
            transformar_acesso(acesso)
        )

    return jsonify(resultado), 200





@acessos_pets_bp.route(
    "/<int:acesso_id>/aceitar",
    methods=["PUT"]
)
@exigir_tipo("tutor")
def aceitar_acesso(acesso_id):

    usuario_id = get_jwt_identity()

    acesso = AcessoPet.query.get(acesso_id)

    if not acesso:
        return jsonify({
            "erro": "Acesso não encontrado"
        }), 404

    pet = Pet.query.filter_by(
        id=acesso.pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Você não tem permissão para autorizar este acesso"
        }), 403

    if acesso.status != "pendente":
        return jsonify({
            "erro": "Este acesso não está pendente"
        }), 400

    acesso.status = "aceito"
    acesso.atualizado_em = datetime.utcnow()

    db.session.commit()

    return jsonify({
        "mensagem": "Acesso autorizado com sucesso",
        "acesso": transformar_acesso(acesso)
    }), 200


@acessos_pets_bp.route(
    "/<int:acesso_id>/recusar",
    methods=["PUT"]
)
@exigir_tipo("tutor")
def recusar_acesso(acesso_id):

    usuario_id = get_jwt_identity()

    acesso = AcessoPet.query.get(acesso_id)

    if not acesso:
        return jsonify({
            "erro": "Acesso não encontrado"
        }), 404

    pet = Pet.query.filter_by(
        id=acesso.pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Você não tem permissão para recusar este acesso"
        }), 403

    if acesso.status != "pendente":
        return jsonify({
            "erro": "Este acesso não está pendente"
        }), 400

    acesso.status = "recusado"
    acesso.atualizado_em = datetime.utcnow()

    db.session.commit()

    return jsonify({
        "mensagem": "Acesso recusado com sucesso",
        "acesso": transformar_acesso(acesso)
    }), 200



@acessos_pets_bp.route(
    "/<string:codigo>/pet",
    methods=["GET"]
)
def visualizar_pet_autorizado(codigo):

    acesso = AcessoPet.query.filter_by(
        codigo=codigo
    ).first()

    if not acesso:
        return jsonify({
            "erro": "Código de acesso inválido"
        }), 404

    if acesso.status != "aceito":
        return jsonify({
            "erro": "Acesso ainda não foi autorizado"
        }), 403

    pet = Pet.query.get(acesso.pet_id)

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    return jsonify({
        "id": pet.id,
        "nome": pet.nome,
        "especie": pet.especie,
        "raca": pet.raca,
        "sexo": pet.sexo,
        "data_nascimento": (
            str(pet.data_nascimento)
            if pet.data_nascimento
            else None
        ),
        "peso": (
            float(pet.peso)
            if pet.peso is not None
            else None
        ),
        "cor": pet.cor,
        "microchip": pet.microchip,
        "foto": pet.foto
    }), 200