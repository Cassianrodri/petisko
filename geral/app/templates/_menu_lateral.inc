<div class="offcanvas offcanvas-start" tabindex="-1" id="menuLateral" aria-labelledby="menuLateralLabel">
    <div class="offcanvas-header border-bottom">
        <h5 class="offcanvas-title fw-bold" id="menuLateralLabel">
            <i class="bi bi-paw-fill me-2 text-warning"></i>PETisko
        </h5>
        <button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="Fechar"></button>
    </div>
    <div class="offcanvas-body p-0">
        <div class="sidebar-menu list-group list-group-flush text-center">
            <a href="index.html" class="list-group-item list-group-item-action{% if active_page == 'index' %} fw-bold active{% endif %}">página inicial</a>
            <a href="vacinas.html" class="list-group-item list-group-item-action{% if active_page == 'vacinas' %} fw-bold active{% endif %}">vacinas</a>
            <a href="consultas.html" class="list-group-item list-group-item-action{% if active_page == 'consultas' %} fw-bold active{% endif %}">consultas &amp; exames</a>
            <a href="lembretes.html" class="list-group-item list-group-item-action{% if active_page == 'lembretes' %} fw-bold active{% endif %}">lembretes personalizados</a>
            <a href="meuspets.html" class="list-group-item list-group-item-action{% if active_page == 'meuspets' %} fw-bold active{% endif %}">meus pets</a>
            <a href="mapa.html" class="list-group-item list-group-item-action{% if active_page == 'mapa' %} fw-bold active{% endif %}">pet shops perto de mim</a>
            <a href="animaisperdidos.html" class="list-group-item list-group-item-action{% if active_page == 'animaisperdidos' %} fw-bold active{% endif %}">animais perdidos</a>
            {% if active_page in ["index", "animaisperdidos"] %}
            <a href="/admin/denuncias" data-admin-denuncias class="list-group-item list-group-item-action" hidden>denúncias do feed</a>
            {% endif %}
            <a href="dicas.html" class="list-group-item list-group-item-action{% if active_page == 'dicas' %} fw-bold active{% endif %}">dicas para tutores</a>
            <a href="perfil.html" class="list-group-item list-group-item-action{% if active_page == 'perfil' %} fw-bold active{% endif %}">perfil</a>
            <a href="configuracoes.html" class="list-group-item list-group-item-action{% if active_page == 'configuracoes' %} fw-bold active{% endif %}">configurações</a>
            <a href="suporte.html" class="list-group-item list-group-item-action{% if active_page == 'suporte' %} fw-bold active{% endif %}">suporte</a>
            <a href="/login.html" data-logout class="list-group-item list-group-item-action" hidden>Sair</a>
        </div>
    </div>
</div>
