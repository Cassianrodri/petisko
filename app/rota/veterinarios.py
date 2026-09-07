from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.exc import IntegrityError
from app.extt import db
from app.modelo.veterinario import Veterinario
from app.modelo.usuario import Usuario


veterinarios_bp = Blueprint(
    "veterinarios",
    __name__,
    url_prefix="/api/veterinarios"
)


# ============================================================
# CADASTRAR VETERINÁRIO
# ============================================================

@veterinarios_bp.route("", methods=["POST"])
@jwt_required()
def cadastrar_veterinario():

    usuario_id = get_jwt_identity()

    usuario = Usuario.query.get(usuario_id)

    if not usuario:
        return jsonify({
            "erro": "Usuário não encontrado"
        }), 404

    # Verifica se o usuário já possui cadastro
    veterinario_existente = Veterinario.query.filter_by(
        usuario_id=usuario_id
    ).first()

    if veterinario_existente:
        return jsonify({
            "erro": "Este usuário já possui cadastro de veterinário"
        }), 409

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    crmv = dados.get("crmv")

    if not crmv:
        return jsonify({
            "erro": "CRMV é obrigatório"
        }), 400

    # Verifica se o CRMV já está cadastrado
    crmv_existente = Veterinario.query.filter_by(
        crmv=crmv
    ).first()

    if crmv_existente:
        return jsonify({
            "erro": "Este CRMV já está cadastrado"
        }), 409

    veterinario = Veterinario(
        usuario_id=usuario_id,
        crmv=crmv,
        especialidade=dados.get("especialidade"),
        telefone_profissional=dados.get("telefone_profissional"),
        endereco=dados.get("endereco"),
        cidade=dados.get("cidade"),
        estado=dados.get("estado"),
        descricao=dados.get("descricao"),
        foto=dados.get("foto")
    )

    db.session.add(veterinario)
    db.session.commit()

    return jsonify({
        "mensagem": "Veterinário cadastrado com sucesso",
        "veterinario": {
            "id": veterinario.id,
            "usuario_id": veterinario.usuario_id,
            "crmv": veterinario.crmv,
            "especialidade": veterinario.especialidade,
            "telefone_profissional": veterinario.telefone_profissional,
            "endereco": veterinario.endereco,
            "cidade": veterinario.cidade,
            "estado": veterinario.estado,
            "descricao": veterinario.descricao,
            "foto": veterinario.foto,
            "criado_em": str(veterinario.criado_em)
        }
    }), 201


# ============================================================
# LISTAR VETERINÁRIOS
# ============================================================

@veterinarios_bp.route("", methods=["GET"])
@jwt_required()
def listar_veterinarios():

    veterinarios = Veterinario.query.all()

    resultado = []

    for veterinario in veterinarios:

        resultado.append({
            "id": veterinario.id,
            "usuario_id": veterinario.usuario_id,
            "crmv": veterinario.crmv,
            "especialidade": veterinario.especialidade,
            "telefone_profissional": veterinario.telefone_profissional,
            "endereco": veterinario.endereco,
            "cidade": veterinario.cidade,
            "estado": veterinario.estado,
            "descricao": veterinario.descricao,
            "foto": veterinario.foto,
            "criado_em": str(veterinario.criado_em)
        })

    return jsonify(resultado), 200


# ============================================================
# BUSCAR VETERINÁRIO
# ============================================================

@veterinarios_bp.route("/<int:veterinario_id>", methods=["GET"])
@jwt_required()
def buscar_veterinario(veterinario_id):

    veterinario = Veterinario.query.get(veterinario_id)

    if not veterinario:
        return jsonify({
            "erro": "Veterinário não encontrado"
        }), 404

    return jsonify({
        "id": veterinario.id,
        "usuario_id": veterinario.usuario_id,
        "crmv": veterinario.crmv,
        "especialidade": veterinario.especialidade,
        "telefone_profissional": veterinario.telefone_profissional,
        "endereco": veterinario.endereco,
        "cidade": veterinario.cidade,
        "estado": veterinario.estado,
        "descricao": veterinario.descricao,
        "foto": veterinario.foto,
        "criado_em": str(veterinario.criado_em)
    }), 200


# ============================================================
# EDITAR VETERINÁRIO
# ============================================================

@veterinarios_bp.route("/<int:veterinario_id>", methods=["PUT"])
@jwt_required()
def editar_veterinario(veterinario_id):

    usuario_id = get_jwt_identity()

    veterinario = Veterinario.query.get(veterinario_id)

    if not veterinario:
        return jsonify({
            "erro": "Veterinário não encontrado"
        }), 404

    # Somente o próprio veterinário pode editar
    if str(veterinario.usuario_id) != str(usuario_id):
        return jsonify({
            "erro": "Você não tem permissão para editar este cadastro"
        }), 403

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    if "crmv" in dados:

        crmv_existente = Veterinario.query.filter(
            Veterinario.crmv == dados["crmv"],
            Veterinario.id != veterinario_id
        ).first()

        if crmv_existente:
            return jsonify({
                "erro": "Este CRMV já está cadastrado"
            }), 409

        veterinario.crmv = dados["crmv"]

    if "especialidade" in dados:
        veterinario.especialidade = dados["especialidade"]

    if "telefone_profissional" in dados:
        veterinario.telefone_profissional = dados["telefone_profissional"]

    if "endereco" in dados:
        veterinario.endereco = dados["endereco"]

    if "cidade" in dados:
        veterinario.cidade = dados["cidade"]

    if "estado" in dados:
        veterinario.estado = dados["estado"]

    if "descricao" in dados:
        veterinario.descricao = dados["descricao"]

    if "foto" in dados:
        veterinario.foto = dados["foto"]

    db.session.commit()

    return jsonify({
        "mensagem": "Veterinário atualizado com sucesso",
        "veterinario": {
            "id": veterinario.id,
            "usuario_id": veterinario.usuario_id,
            "crmv": veterinario.crmv,
            "especialidade": veterinario.especialidade,
            "telefone_profissional": veterinario.telefone_profissional,
            "endereco": veterinario.endereco,
            "cidade": veterinario.cidade,
            "estado": veterinario.estado,
            "descricao": veterinario.descricao,
            "foto": veterinario.foto,
            "criado_em": str(veterinario.criado_em)
        }
    }), 200


# ============================================================
# EXCLUIR VETERINÁRIO
# ============================================================

@veterinarios_bp.route("/<int:veterinario_id>", methods=["DELETE"])
@jwt_required()
def excluir_veterinario(veterinario_id):

    usuario_id = get_jwt_identity()

    veterinario = Veterinario.query.get(veterinario_id)

    if not veterinario:
        return jsonify({
            "erro": "Veterinário não encontrado"
        }), 404

    # Somente o próprio veterinário pode excluir
    if str(veterinario.usuario_id) != str(usuario_id):
        return jsonify({
            "erro": "Você não tem permissão para excluir este cadastro"
        }), 403

    try:
        db.session.delete(veterinario)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "erro": "Não é possível excluir este veterinário porque existem consultas vinculadas a ele."
        }), 409

    return jsonify({
        "mensagem": "Veterinário excluído com sucesso"
    }), 200