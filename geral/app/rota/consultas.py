
from flask import Blueprint, request, jsonify
from datetime import datetime
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.consulta import Consulta
from app.modelo.pet import Pet
from app.modelo.acesso_pet import AcessoPet
from app.modelo.veterinario import Veterinario


consultas_bp = Blueprint(
    "consultas",
    __name__,
    url_prefix="/api/consultas"
)




def transformar_consulta(consulta):
    return {
        "id": consulta.id,
        "pet_id": consulta.pet_id,
        "veterinario_id": consulta.veterinario_id,
        "data_consulta": str(consulta.data_consulta),
        "motivo": consulta.motivo,
        "diagnostico": consulta.diagnostico,
        "tratamento": consulta.tratamento,
        "observacoes": consulta.observacoes,
        "retorno": str(consulta.retorno)
        if consulta.retorno else None,
        "criado_em": str(consulta.criado_em)
    }



@consultas_bp.route("/cadastrar", methods=["POST"])
def cadastrar_consulta():

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    codigo = dados.get("codigo")
    veterinario_id = dados.get("veterinario_id")
    data_consulta = dados.get("data_consulta")

    if not codigo:
        return jsonify({
            "erro": "Código de acesso é obrigatório"
        }), 400

    if not veterinario_id:
        return jsonify({
            "erro": "veterinario_id é obrigatório"
        }), 400

    if not data_consulta:
        return jsonify({
            "erro": "data_consulta é obrigatória"
        }), 400

    acesso = AcessoPet.query.filter_by(
        codigo=codigo
    ).first()

    if not acesso:
        return jsonify({
            "erro": "Código de acesso inválido"
        }), 404

    if acesso.status != "aceito":
        return jsonify({
            "erro": "O acesso ao pet ainda não foi autorizado"
        }), 403

    veterinario = Veterinario.query.get(veterinario_id)

    if not veterinario:
        return jsonify({
            "erro": "Veterinário não encontrado"
        }), 404

    try:
        data_consulta_obj = datetime.strptime(
            data_consulta,
            "%Y-%m-%d %H:%M:%S"
        )
    except ValueError:
        return jsonify({
            "erro": "data_consulta deve estar no formato YYYY-MM-DD HH:MM:SS"
        }), 400

    retorno = None

    if dados.get("retorno"):

        try:
            retorno = datetime.strptime(
                dados["retorno"],
                "%Y-%m-%d"
            ).date()

        except ValueError:
            return jsonify({
                "erro": "retorno deve estar no formato YYYY-MM-DD"
            }), 400

    consulta = Consulta(
        pet_id=acesso.pet_id,
        veterinario_id=veterinario_id,
        data_consulta=data_consulta_obj,
        motivo=dados.get("motivo"),
        diagnostico=dados.get("diagnostico"),
        tratamento=dados.get("tratamento"),
        observacoes=dados.get("observacoes"),
        retorno=retorno,
        criado_em=datetime.utcnow()
    )

    db.session.add(consulta)
    db.session.commit()

    return jsonify({
        "mensagem": "Consulta cadastrada com sucesso",
        "consulta": transformar_consulta(consulta)
    }), 201



@consultas_bp.route("/pet/<int:pet_id>", methods=["GET"])
def listar_consultas(pet_id):

    pet = Pet.query.get(pet_id)

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    codigo = request.args.get("codigo")

    acesso_autorizado = False

   
    if codigo:

        acesso = AcessoPet.query.filter_by(
            codigo=codigo,
            pet_id=pet_id,
            status="aceito"
        ).first()

        if acesso:
            acesso_autorizado = True

   
    if not acesso_autorizado:

        try:
            verify_jwt_in_request()

            usuario_id = get_jwt_identity()

            print("DEBUG - usuario_id do token:", usuario_id)
            print("DEBUG - usuario_id do pet:", pet.usuario_id)

            if str(pet.usuario_id) == str(usuario_id):
                acesso_autorizado = True

        except Exception as erro:

            print(
                "DEBUG - JWT não autorizado ou ausente:",
                erro
            )

    
    if not acesso_autorizado:

        return jsonify({
            "erro": "Você não possui autorização para visualizar as consultas deste pet."
        }), 403

    
    consultas = Consulta.query.filter_by(
        pet_id=pet_id
    ).order_by(
        Consulta.data_consulta.desc()
    ).all()

    return jsonify([
        transformar_consulta(consulta)
        for consulta in consultas
    ]), 200



@consultas_bp.route("/<int:consulta_id>", methods=["GET"])
def buscar_consulta(consulta_id):

    consulta = Consulta.query.get(consulta_id)

    if not consulta:
        return jsonify({
            "erro": "Consulta não encontrada"
        }), 404

    codigo = request.args.get("codigo")

    acesso_autorizado = False

    
    if codigo:

        acesso = AcessoPet.query.filter_by(
            codigo=codigo,
            pet_id=consulta.pet_id,
            status="aceito"
        ).first()

        if acesso:
            acesso_autorizado = True

    
    if not acesso_autorizado:

        try:
            verify_jwt_in_request()

            usuario_id = get_jwt_identity()

            pet = Pet.query.get(consulta.pet_id)

            print("DEBUG - usuario_id do token:", usuario_id)

            if pet:
                print(
                    "DEBUG - usuario_id do pet:",
                    pet.usuario_id
                )

            if pet and str(pet.usuario_id) == str(usuario_id):
                acesso_autorizado = True

        except Exception as erro:

            print(
                "DEBUG - JWT não autorizado ou ausente:",
                erro
            )

   
    if not acesso_autorizado:

        return jsonify({
            "erro": "Você não possui autorização para visualizar esta consulta."
        }), 403

    return jsonify(
        transformar_consulta(consulta)
    ), 200



@consultas_bp.route("/<int:consulta_id>", methods=["PUT"])
def editar_consulta(consulta_id):

    consulta = Consulta.query.get(consulta_id)

    if not consulta:
        return jsonify({
            "erro": "Consulta não encontrada"
        }), 404

    dados = request.get_json()

    if not dados:

        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    codigo = dados.get("codigo")

    if not codigo:

        return jsonify({
            "erro": "Código de acesso é obrigatório"
        }), 400

    acesso = AcessoPet.query.filter_by(
        codigo=codigo,
        pet_id=consulta.pet_id
    ).first()

    if not acesso:

        return jsonify({
            "erro": "Código de acesso inválido"
        }), 404

    if acesso.status != "aceito":

        return jsonify({
            "erro": "O acesso ao pet não está autorizado"
        }), 403

    
    if "data_consulta" in dados:

        try:

            consulta.data_consulta = datetime.strptime(
                dados["data_consulta"],
                "%Y-%m-%d %H:%M:%S"
            )

        except ValueError:

            return jsonify({
                "erro": "data_consulta deve estar no formato YYYY-MM-DD HH:MM:SS"
            }), 400

    
    if "motivo" in dados:
        consulta.motivo = dados["motivo"]

    if "diagnostico" in dados:
        consulta.diagnostico = dados["diagnostico"]

    if "tratamento" in dados:
        consulta.tratamento = dados["tratamento"]

    if "observacoes" in dados:
        consulta.observacoes = dados["observacoes"]

    
    if "retorno" in dados:

        if dados["retorno"]:

            try:

                consulta.retorno = datetime.strptime(
                    dados["retorno"],
                    "%Y-%m-%d"
                ).date()

            except ValueError:

                return jsonify({
                    "erro": "retorno deve estar no formato YYYY-MM-DD"
                }), 400

        else:

            consulta.retorno = None

    db.session.commit()

    return jsonify({
        "mensagem": "Consulta atualizada com sucesso",
        "consulta": transformar_consulta(consulta)
    }), 200
