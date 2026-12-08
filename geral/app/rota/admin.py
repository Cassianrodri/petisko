from flask import Blueprint, jsonify, render_template

from app.extt import db
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.denuncia_animal_perdido import DenunciaAnimalPerdido
from app.modelo.pet import Pet
from app.modelo.usuario import Usuario
from app.seguranca.permissoes import exigir_tipo


admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin/denuncias", methods=["GET"])
def pagina_denuncias():
    return render_template("admin_denuncias.html")


@admin_bp.route("/api/admin/denuncias", methods=["GET"])
@exigir_tipo("admin")
def listar_denuncias():
    registros = (
        db.session.query(DenunciaAnimalPerdido, AnimalPerdido)
        .join(
            AnimalPerdido,
            AnimalPerdido.id == DenunciaAnimalPerdido.animal_perdido_id,
        )
        .order_by(DenunciaAnimalPerdido.criado_em.asc())
        .all()
    )

    resultado = []
    for denuncia, animal in registros:
        denunciante = db.session.get(Usuario, denuncia.usuario_id)
        responsavel = db.session.get(Usuario, animal.usuario_id)
        pet = db.session.get(Pet, animal.pet_id) if animal.pet_id else None
        resultado.append({
            "id": denuncia.id,
            "motivo": denuncia.motivo,
            "criado_em": denuncia.criado_em.isoformat(),
            "denunciante": denunciante.nome if denunciante else "Conta removida",
            "animal": {
                "id": animal.id,
                "nome": animal.animal_nome or (pet.nome if pet else "Animal"),
                "especie": animal.animal_especie or (
                    pet.especie if pet else "Espécie não informada"
                ),
                "status": animal.status,
                "local": animal.local_desaparecimento,
                "cidade": animal.cidade,
                "estado": animal.estado,
                "descricao": animal.descricao,
                "contato": animal.contato,
                "responsavel": responsavel.nome if responsavel else "Conta removida",
                "email_responsavel": responsavel.email if responsavel else None,
            },
        })

    return jsonify(resultado), 200


@admin_bp.route(
    "/api/admin/denuncias/<int:denuncia_id>",
    methods=["DELETE"],
)
@exigir_tipo("admin")
def dispensar_denuncia(denuncia_id):
    denuncia = db.session.get(DenunciaAnimalPerdido, denuncia_id)
    if not denuncia:
        return jsonify({"erro": "Denúncia não encontrada"}), 404

    db.session.delete(denuncia)
    db.session.commit()
    return jsonify({"mensagem": "Denúncia dispensada"}), 200