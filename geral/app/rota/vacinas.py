
from flask import Blueprint, request, jsonify
from datetime import datetime, time
from flask_jwt_extended import (
    get_jwt_identity,
    verify_jwt_in_request,
)

from app.extt import db
from app.modelo.vacina import Vacina
from app.modelo.pet import Pet
from app.modelo.acesso_pet import AcessoPet
from app.servico.notificacoes_agendadas import (
    cancelar_agendamento,
    enviar_confirmacao,
    registrar_agendamento,
)


vacinas_bp = Blueprint(
    "vacinas",
    __name__,
    url_prefix="/api/vacinas"
)


def transformar_vacina(vacina):
    return {
        "id": vacina.id,
        "pet_id": vacina.pet_id,
        "nome": vacina.nome,
        "fabricante": vacina.fabricante,
        "lote": vacina.lote,
        "data_aplicacao": str(vacina.data_aplicacao),
        "hora_aplicacao": (
            vacina.hora_aplicacao.strftime("%H:%M")
            if vacina.hora_aplicacao
            else None
        ),
        "proxima_dose": (
            str(vacina.proxima_dose)
            if vacina.proxima_dose
            else None
        ),
        "hora_proxima_dose": (
            vacina.hora_proxima_dose.strftime("%H:%M")
            if vacina.hora_proxima_dose
            else None
        ),
        "observacoes": vacina.observacoes,
        "criado_em": str(vacina.criado_em)
    }


@vacinas_bp.route("/cadastrar", methods=["POST"])
def cadastrar_vacina():

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    codigo = dados.get("codigo")
    pet_id = dados.get("pet_id")
    nome = dados.get("nome")
    data_aplicacao = dados.get("data_aplicacao")

    if not nome:
        return jsonify({
            "erro": "Nome da vacina é obrigatório"
        }), 400

    if not data_aplicacao:
        return jsonify({
            "erro": "data_aplicacao é obrigatória"
        }), 400

    if codigo:
        acesso = AcessoPet.query.filter_by(codigo=codigo).first()
        if not acesso:
            return jsonify({"erro": "Código de acesso inválido"}), 404
        if acesso.status != "aceito":
            return jsonify({
                "erro": "O acesso ao pet ainda não foi autorizado"
            }), 403
        pet_id = acesso.pet_id
    else:
        if (
            not isinstance(pet_id, int)
            or isinstance(pet_id, bool)
            or pet_id <= 0
        ):
            return jsonify({
                "erro": "Código de acesso ou pet_id é obrigatório"
            }), 400

        verify_jwt_in_request()
        pet = db.session.get(Pet, pet_id)
        if not pet:
            return jsonify({"erro": "Pet não encontrado"}), 404
        if str(pet.usuario_id) != str(get_jwt_identity()):
            return jsonify({
                "erro": (
                    "Você não possui autorização para cadastrar vacinas "
                    "deste pet."
                )
            }), 403

    pet = db.session.get(Pet, pet_id)
    if not pet:
        return jsonify({"erro": "Pet não encontrado"}), 404

    try:
        data_aplicacao_obj = datetime.strptime(
            data_aplicacao,
            "%Y-%m-%d"
        ).date()

    except ValueError:
        return jsonify({
            "erro": "data_aplicacao deve estar no formato YYYY-MM-DD"
        }), 400

    proxima_dose = None

    if dados.get("proxima_dose"):

        try:
            proxima_dose = datetime.strptime(
                dados["proxima_dose"],
                "%Y-%m-%d"
            ).date()

        except ValueError:
            return jsonify({
                "erro": "proxima_dose deve estar no formato YYYY-MM-DD"
            }), 400

    try:
        hora_aplicacao = (
            datetime.strptime(dados["hora_aplicacao"], "%H:%M").time()
            if dados.get("hora_aplicacao")
            else None
        )
        hora_proxima_dose = (
            datetime.strptime(dados["hora_proxima_dose"], "%H:%M").time()
            if dados.get("hora_proxima_dose")
            else None
        )
    except (TypeError, ValueError):
        return jsonify({
            "erro": "Os horários devem estar no formato HH:MM"
        }), 400
    if hora_proxima_dose and not proxima_dose:
        return jsonify({
            "erro": "Informe a data da próxima dose para definir um horário."
        }), 400

    vacina = Vacina(
        pet_id=pet_id,
        nome=nome,
        fabricante=dados.get("fabricante"),
        lote=dados.get("lote"),
        data_aplicacao=data_aplicacao_obj,
        hora_aplicacao=hora_aplicacao,
        proxima_dose=proxima_dose,
        hora_proxima_dose=hora_proxima_dose,
        observacoes=dados.get("observacoes"),
        criado_em=datetime.utcnow()
    )

    db.session.add(vacina)
    db.session.flush()

    notificacoes = []
    evento_aplicacao = datetime.combine(
        data_aplicacao_obj,
        hora_aplicacao or time.min,
    )
    if evento_aplicacao > datetime.utcnow():
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="vacina",
            origem=f"vacina:{vacina.id}:aplicacao",
            titulo=f"Vacina agendada: {vacina.nome}",
            evento_em=evento_aplicacao,
            descricao=f"Vacina {vacina.nome}",
        ))
    evento_proxima_dose = (
        datetime.combine(
            proxima_dose,
            hora_proxima_dose or time.min,
        )
        if proxima_dose
        else None
    )
    if evento_proxima_dose and evento_proxima_dose > datetime.utcnow():
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="vacina",
            origem=f"vacina:{vacina.id}:proxima-dose",
            titulo=f"Próxima dose: {vacina.nome}",
            evento_em=evento_proxima_dose,
            descricao=f"Próxima dose da vacina {vacina.nome}",
        ))

    db.session.commit()
    emails_enviados = [
        enviar_confirmacao(notificacao)
        for notificacao in notificacoes
        if notificacao
    ]

    resposta = {
        "mensagem": "Vacina cadastrada com sucesso",
        "vacina": transformar_vacina(vacina)
    }
    if any(not email_enviado for email_enviado in emails_enviados):
        resposta["aviso_email"] = (
            "Vacina salva e notificação registrada, mas o e-mail não foi "
            "enviado. Verifique a configuração SMTP."
        )
    return jsonify(resposta), 201


@vacinas_bp.route("/pet/<int:pet_id>", methods=["GET"])
def listar_vacinas(pet_id):

    pet = Pet.query.get(pet_id)

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado"
        }), 404

    codigo = request.args.get("codigo")

    acesso_autorizado = False

    # Verifica código de acesso aceito
    if codigo:

        acesso = AcessoPet.query.filter_by(
            codigo=codigo,
            pet_id=pet_id,
            status="aceito"
        ).first()

        if acesso:
            acesso_autorizado = True

    # Verifica se o usuário autenticado é o tutor do pet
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
            "erro": "Você não possui autorização para visualizar as vacinas deste pet."
        }), 403

    vacinas = (
        Vacina.query
        .filter_by(pet_id=pet_id)
        .order_by(Vacina.data_aplicacao.desc())
        .all()
    )

    resultado = []

    for vacina in vacinas:
        resultado.append(
            transformar_vacina(vacina)
        )

    return jsonify(resultado), 200

@vacinas_bp.route("/<int:vacina_id>", methods=["GET"])
def buscar_vacina(vacina_id):

    vacina = Vacina.query.get(vacina_id)

    if not vacina:
        return jsonify({
            "erro": "Vacina não encontrada"
        }), 404

    codigo = request.args.get("codigo")

    acesso_autorizado = False

    # Verifica código de acesso aceito
    if codigo:

        acesso = AcessoPet.query.filter_by(
            codigo=codigo,
            pet_id=vacina.pet_id,
            status="aceito"
        ).first()

        if acesso:
            acesso_autorizado = True

    # Verifica se o usuário autenticado é o tutor do pet
    if not acesso_autorizado:

        try:
            verify_jwt_in_request()

            usuario_id = get_jwt_identity()

            pet = Pet.query.get(vacina.pet_id)

            if pet and str(pet.usuario_id) == str(usuario_id):
                acesso_autorizado = True

        except Exception as erro:
            print(
                "DEBUG - JWT não autorizado ou ausente:",
                erro
            )

    if not acesso_autorizado:
        return jsonify({
            "erro": "Você não possui autorização para visualizar esta vacina."
        }), 403

    return jsonify(
        transformar_vacina(vacina)
    ), 200


@vacinas_bp.route("/<int:vacina_id>", methods=["PUT"])
def editar_vacina(vacina_id):

    vacina = Vacina.query.get(vacina_id)

    if not vacina:
        return jsonify({
            "erro": "Vacina não encontrada"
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
        pet_id=vacina.pet_id
    ).first()

    if not acesso:
        return jsonify({
            "erro": "Código de acesso inválido"
        }), 404

    if acesso.status != "aceito":
        return jsonify({
            "erro": "O acesso ao pet não está autorizado"
        }), 403

    if "nome" in dados:
        vacina.nome = dados["nome"]

    if "fabricante" in dados:
        vacina.fabricante = dados["fabricante"]

    if "lote" in dados:
        vacina.lote = dados["lote"]

    if "data_aplicacao" in dados:

        try:
            vacina.data_aplicacao = datetime.strptime(
                dados["data_aplicacao"],
                "%Y-%m-%d"
            ).date()

        except ValueError:
            return jsonify({
                "erro": "data_aplicacao deve estar no formato YYYY-MM-DD"
            }), 400

    for campo in ("hora_aplicacao", "hora_proxima_dose"):
        if campo in dados:
            try:
                setattr(
                    vacina,
                    campo,
                    datetime.strptime(dados[campo], "%H:%M").time()
                    if dados[campo]
                    else None,
                )
            except (TypeError, ValueError):
                return jsonify({
                    "erro": "Os horários devem estar no formato HH:MM"
                }), 400

    if "proxima_dose" in dados:

        if dados["proxima_dose"]:

            try:
                vacina.proxima_dose = datetime.strptime(
                    dados["proxima_dose"],
                    "%Y-%m-%d"
                ).date()

            except ValueError:
                return jsonify({
                    "erro": "proxima_dose deve estar no formato YYYY-MM-DD"
                }), 400

        else:
            vacina.proxima_dose = None
            vacina.hora_proxima_dose = None

    if (
        "hora_proxima_dose" in dados
        and dados["hora_proxima_dose"]
        and not vacina.proxima_dose
    ):
        return jsonify({
            "erro": "Informe a data da próxima dose para definir um horário."
        }), 400

    if "observacoes" in dados:
        vacina.observacoes = dados["observacoes"]

    pet = db.session.get(Pet, vacina.pet_id)
    notificacoes = []
    if vacina.data_aplicacao:
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="vacina",
            origem=f"vacina:{vacina.id}:aplicacao",
            titulo=f"Vacina agendada: {vacina.nome}",
            evento_em=datetime.combine(
                vacina.data_aplicacao,
                vacina.hora_aplicacao or time.min,
            ),
            descricao=f"Vacina {vacina.nome}",
        ))
    if vacina.proxima_dose:
        notificacoes.append(registrar_agendamento(
            usuario_id=pet.usuario_id,
            pet_id=pet.id,
            pet_nome=pet.nome,
            tipo="vacina",
            origem=f"vacina:{vacina.id}:proxima-dose",
            titulo=f"Próxima dose: {vacina.nome}",
            evento_em=datetime.combine(
                vacina.proxima_dose,
                vacina.hora_proxima_dose or time.min,
            ),
            descricao=f"Próxima dose da vacina {vacina.nome}",
        ))
    else:
        cancelar_agendamento(f"vacina:{vacina.id}:proxima-dose")

    db.session.commit()
    emails_enviados = [
        enviar_confirmacao(notificacao)
        for notificacao in notificacoes
        if notificacao
    ]

    resposta = {
        "mensagem": "Vacina atualizada com sucesso",
        "vacina": transformar_vacina(vacina)
    }
    if any(not email_enviado for email_enviado in emails_enviados):
        resposta["aviso_email"] = (
            "Vacina atualizada, mas o e-mail não foi enviado. "
            "Verifique a configuração SMTP."
        )
    return jsonify(resposta), 200
