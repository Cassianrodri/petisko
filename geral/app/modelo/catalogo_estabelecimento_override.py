from app.extt import db


class CatalogoEstabelecimentoOverride(db.Model):
    __tablename__ = "catalogo_estabelecimento_overrides"

    catalogo_id = db.Column(
        db.String(150),
        primary_key=True,
    )

    dados = db.Column(
        db.JSON,
        nullable=False,
    )
