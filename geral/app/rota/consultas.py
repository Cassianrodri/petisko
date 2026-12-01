
from flask import Blueprint, request, jsonify
from datetime import datetime
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.consulta import Consulta
from app.modelo.consulta_responsavel import ConsultaResponsavel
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
        "veterinario": None,
        "data_consulta": str(consulta.data_consulta),
        "motivo": consulta.motivo,
        "diagnostico": consulta.diagnostico,
        "tratamento": consulta.tratamento,
        "observacoes": consulta.observacoes,
        "retorno": str(consulta.retorno)
        if consulta.retorno else None,
        "criado_em": str(consulta.criado_em)
    }


def transformar_consulta_responsavel(consulta):
    return {
        "id": consulta.id,
        "pet_id": consulta.pet_id,
        "veterinario_id": None,
        "veterinario": consulta.veterinario,
        "data_consulta": str(consulta.data_consulta),
        "motivo": consulta.motivo,
        "diagnostico": None,
        "tratamento": None,
        "observacoes": consulta.observacoes,
        "retorno": None,
        "criado_em": str(consulta.criado_em),
        "origem": "responsavel",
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
    pet_id = dados.get("pet_id")
    data_consulta = dados.get("data_consulta")

    if not data_consulta:
        return jsonify({
            "erro": "data_consulta é obrigatória"
        }), 400

    if codigo:
        if not veterinario_id:
            return jsonify({
                "erro": "veterinario_id é obrigatório"
            }), 400

        acesso = AcessoPet.query.filter_by(codigo=codigo).first()
        if not acesso:
            return jsonify({"erro": "Código de acesso inválido"}), 404
        if acesso.status != "aceito":
            return jsonify({
                "erro": "O acesso ao pet ainda não foi autorizado"
            }), 403

        veterinario = db.session.get(Veterinario, veterinario_id)
        if not veterinario:
            return jsonify({"erro": "Veterinário não encontrado"}), 404

        try:
            data_consulta_obj = datetime.strptime(
                data_consulta,
                "%Y-%m-%d %H:%M:%S"
            )
        except ValueError:
            return jsonify({
                "erro": "data_consulta deve estar no formato YYYY-MM-DD HH:MM:SS"
            }), 400

        consulta = Consulta(
            pet_id=acesso.pet_id,
            veterinario_id=veterinario_id,
            data_consulta=data_consulta_obj,
            motivo=dados.get("motivo"),
            diagnostico=dados.get("diagnostico"),
            tratamento=dados.get("tratamento"),
            observacoes=dados.get("observacoes"),
            retorno=None,
            criado_em=datetime.utcnow()
        )
    else:
        if (
            not isinstance(pet_id, int)
            or isinstance(pet_id, bool)
            or pet_id <= 0
        ):
            return jsonify({
                "erro": "Código de acesso ou pet_id é obrigatório"
            }), 400
        veterinario_nome = dados.get("veterinario")
        if (
            not isinstance(veterinario_nome, str)
            or not veterinario_nome.strip()
        ):
            return jsonify({
                "erro": "Veterinário ou clínica é obrigatório"
            }), 400
        if not isinstance(data_consulta, str):
            return jsonify({
                "erro": "data_consulta deve ser uma data ou data e hora válidas"
            }), 400

        verify_jwt_in_request()
        pet = db.session.get(Pet, pet_id)
        if not pet:
            return jsonify({"erro": "Pet não encontrado"}), 404
        if str(pet.usuario_id) != str(get_jwt_identity()):
            return jsonify({
                "erro": (
                    "Você não possui autorização para cadastrar consultas "
                    "deste pet."
                )
            }), 403

        try:
            data_consulta_obj = datetime.fromisoformat(
                data_consulta.replace("Z", "+00:00")
            )
            if data_consulta_obj.tzinfo is not None:
                data_consulta_obj = data_consulta_obj.replace(tzinfo=None)
        except (TypeError, ValueError):
            return jsonify({
                "erro": "data_consulta deve ser uma data ou data e hora válidas"
            }), 400

        consulta = ConsultaResponsavel(
            pet_id=pet.id,
            data_consulta=data_consulta_obj,
            veterinario=veterinario_nome.strip(),
            motivo=dados.get("motivo"),
            observacoes=dados.get("observacoes"),
        )

    retorno = None
    if codigo and dados.get("retorno"):

        try:
            retorno = datetime.strptime(
                dados["retorno"],
                "%Y-%m-%d"
            ).date()

        except ValueError:
            return jsonify({
                "erro": "retorno deve estar no formato YYYY-MM-DD"
            }), 400

    if codigo:
        consulta.retorno = retorno

    db.session.add(consulta)
    db.session.commit()

    return jsonify({
        "mensagem": "Consulta cadastrada com sucesso",
        "consulta": (
            transformar_consulta(consulta)
            if codigo
            else transformar_consulta_responsavel(consulta)
        )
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

    consultas_responsavel = ConsultaResponsavel.query.filter_by(
        pet_id=pet_id
    ).order_by(
        ConsultaResponsavel.data_consulta.desc()
    ).all()

    resultado = [
        transformar_consulta(consulta)
        for consulta in consultas
    ]
    resultado.extend(
        transformar_consulta_responsavel(consulta)
        for consulta in consultas_responsavel
    )
    resultado.sort(key=lambda item: item["data_consulta"], reverse=True)
    return jsonify(resultado), 200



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
