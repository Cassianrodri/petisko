from datetime import datetime, time

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.consulta_responsavel import ConsultaResponsavel
from app.modelo.pet import Pet
from app.servico.notificacoes_agendadas import (
    cancelar_agendamento,
    enviar_confirmacao,
    registrar_agendamento,
)


consultas_bp = Blueprint(
    "consultas",
    __name__,
    url_prefix="/api/consultas",
)


def transformar_consulta(consulta):
    return {
        "id": consulta.id,
        "pet_id": consulta.pet_id,
        "data_consulta": str(consulta.data_consulta),
        "motivo": consulta.motivo,
        "diagnostico": consulta.diagnostico,
        "tratamento": consulta.tratamento,
        "observacoes": consulta.observacoes,
        "retorno": str(consulta.retorno) if consulta.retorno else None,
        "criado_em": str(consulta.criado_em),
        "origem": "responsavel",
    }


def pet_do_responsavel(pet_id):
    verify_jwt_in_request()
    pet = db.session.get(Pet, pet_id)
    if not pet:
        return None, (jsonify({"erro": "Pet não encontrado"}), 404)
    if str(pet.usuario_id) != str(get_jwt_identity()):
        return None, (
            jsonify({
                "erro": (
                    "Você não possui autorização para acessar as consultas "
                    "deste pet."
                )
            }),
            403,
        )
    return pet, None


@consultas_bp.route("/cadastrar", methods=["POST"])
def cadastrar_consulta():
    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    pet_id = dados.get("pet_id")
    if (
        not isinstance(pet_id, int)
        or isinstance(pet_id, bool)
        or pet_id <= 0
    ):
        return jsonify({"erro": "pet_id é obrigatório"}), 400

    data_consulta = dados.get("data_consulta")
    if not isinstance(data_consulta, str):
        return jsonify({
            "erro": "data_consulta deve ser uma data ou data e hora válidas"
        }), 400
    try:
        data_consulta_obj = datetime.fromisoformat(
            data_consulta.replace("Z", "+00:00")
        )
        if data_consulta_obj.tzinfo is not None:
            data_consulta_obj = data_consulta_obj.replace(tzinfo=None)
    except ValueError:
        return jsonify({
            "erro": "data_consulta deve ser uma data ou data e hora válidas"
        }), 400

    pet, erro = pet_do_responsavel(pet_id)
    if erro:
        return erro

    retorno = None
    if dados.get("retorno"):
        try:
            retorno = datetime.strptime(
                dados["retorno"],
                "%Y-%m-%d",
            ).date()
        except ValueError:
            return jsonify({
                "erro": "retorno deve estar no formato YYYY-MM-DD"
            }), 400

    consulta = ConsultaResponsavel(
        pet_id=pet.id,
        data_consulta=data_consulta_obj,
        motivo=dados.get("motivo"),
        observacoes=dados.get("observacoes"),
        diagnostico=dados.get("diagnostico"),
        tratamento=dados.get("tratamento"),
        retorno=retorno,
    )
    db.session.add(consulta)
    db.session.flush()
    notificacoes = [registrar_agendamento(
        usuario_id=pet.usuario_id,
        pet_id=pet.id,
        pet_nome=pet.nome,
        tipo="consulta",
        origem=f"consulta:{consulta.id}:agendamento",
        titulo="Consulta ou exame agendado",
        evento_em=data_consulta_obj,
        descricao=consulta.motivo or "Consulta ou exame",
    )]
    if consulta.retorno:
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="retorno",
            origem=f"consulta:{consulta.id}:retorno",
            titulo="Retorno veterinário agendado",
            evento_em=datetime.combine(consulta.retorno, time.min),
            descricao="Retorno veterinário",
        ))
    else:
        cancelar_agendamento(f"consulta:{consulta.id}:retorno")
    db.session.commit()
    emails_enviados = [
        enviar_confirmacao(notificacao)
        for notificacao in notificacoes
        if notificacao
    ]

    resposta = {
        "mensagem": "Consulta cadastrada com sucesso",
        "consulta": transformar_consulta(consulta),
    }
    if any(not email_enviado for email_enviado in emails_enviados):
        resposta["aviso_email"] = (
            "Agendamento salvo e notificação registrada, mas o e-mail não foi "
            "enviado. Verifique a configuração SMTP."
        )
    return jsonify(resposta), 201


@consultas_bp.route("/pet/<int:pet_id>", methods=["GET"])
def listar_consultas(pet_id):
    pet, erro = pet_do_responsavel(pet_id)
    if erro:
        return erro

    consultas = ConsultaResponsavel.query.filter_by(
        pet_id=pet.id
    ).order_by(
        ConsultaResponsavel.data_consulta.desc()
    ).all()
    return jsonify([
        transformar_consulta(consulta)
        for consulta in consultas
    ]), 200


@consultas_bp.route("/<int:consulta_id>", methods=["GET"])
def buscar_consulta(consulta_id):
    consulta = db.session.get(ConsultaResponsavel, consulta_id)
    if not consulta:
        return jsonify({"erro": "Consulta não encontrada"}), 404

    _, erro = pet_do_responsavel(consulta.pet_id)
    if erro:
        return erro
    return jsonify(transformar_consulta(consulta)), 200


@consultas_bp.route("/<int:consulta_id>", methods=["PUT"])
def editar_consulta(consulta_id):
    consulta = db.session.get(ConsultaResponsavel, consulta_id)
    if not consulta:
        return jsonify({"erro": "Consulta não encontrada"}), 404

    _, erro = pet_do_responsavel(consulta.pet_id)
    if erro:
        return erro

    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    if "data_consulta" in dados:
        if not isinstance(dados["data_consulta"], str):
            return jsonify({
                "erro": "data_consulta deve ser uma data ou data e hora válidas"
            }), 400
        try:
            consulta.data_consulta = datetime.fromisoformat(
                dados["data_consulta"].replace("Z", "+00:00")
            ).replace(tzinfo=None)
        except ValueError:
            return jsonify({
                "erro": "data_consulta deve ser uma data ou data e hora válidas"
            }), 400

    for campo in (
        "motivo",
        "diagnostico",
        "tratamento",
        "observacoes",
    ):
        if campo in dados:
            setattr(consulta, campo, dados[campo])

    if "retorno" in dados:
        try:
            consulta.retorno = (
                datetime.strptime(dados["retorno"], "%Y-%m-%d").date()
                if dados["retorno"]
                else None
            )
        except (TypeError, ValueError):
            return jsonify({
                "erro": "retorno deve estar no formato YYYY-MM-DD"
            }), 400

    pet = db.session.get(Pet, consulta.pet_id)
    notificacoes = [registrar_agendamento(
        usuario_id=pet.usuario_id,
        pet_id=pet.id,
        pet_nome=pet.nome,
        tipo="consulta",
        origem=f"consulta:{consulta.id}:agendamento",
        titulo="Consulta ou exame agendado",
        evento_em=consulta.data_consulta,
        descricao=consulta.motivo or "Consulta ou exame",
    )]
    if consulta.retorno:
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="retorno",
            origem=f"consulta:{consulta.id}:retorno",
            titulo="Retorno veterinário agendado",
            evento_em=datetime.combine(consulta.retorno, time.min),
            descricao="Retorno veterinário",
        ))
    else:
        cancelar_agendamento(f"consulta:{consulta.id}:retorno")
    db.session.commit()
    emails_enviados = [
        enviar_confirmacao(notificacao)
        for notificacao in notificacoes
        if notificacao
    ]
    resposta = {
        "mensagem": "Consulta atualizada com sucesso",
        "consulta": transformar_consulta(consulta),
    }
    if any(not email_enviado for email_enviado in emails_enviados):
        resposta["aviso_email"] = (
            "Agendamento atualizado, mas o e-mail não foi enviado. "
            "Verifique a configuração SMTP."
        )
    return jsonify(resposta), 200
