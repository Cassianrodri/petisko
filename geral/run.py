import os
import threading
import time

from app import create_app
from app.servico.notificacoes_agendadas import processar_lembretes_agendados
from sqlalchemy.exc import SQLAlchemyError

app = create_app()


def _processar_notificacoes_periodicamente():
    while True:
        try:
            with app.app_context():
                processar_lembretes_agendados()
        except SQLAlchemyError:
            app.logger.exception("Falha ao processar notificações agendadas.")
        time.sleep(15 * 60)


if __name__ == "__main__":
    threading.Thread(
        target=_processar_notificacoes_periodicamente,
        daemon=True,
        name="petisko-notification-worker",
    ).start()
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"},
        use_reloader=False,
    )