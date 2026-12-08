<nav class="d-flex align-items-center gap-3" aria-label="Atalhos de navegação" data-page-shortcuts>
    <a href="/admin/denuncias" data-admin-denuncias class="btn btn-outline-warning btn-sm" title="Revisar denúncias do feed" hidden>Denúncias</a>
    {% if active_page|default('') != "perfil" %}
    <a href="perfil.html" class="text-secondary text-decoration-none fs-5" title="Meu perfil" aria-label="Meu perfil">
        <i class="bi bi-person-circle" aria-hidden="true"></i>
    </a>
    {% endif %}
    {% if active_page|default('') != "index" %}
    <a href="index.html" class="text-secondary text-decoration-none fs-5" title="Página inicial" aria-label="Página inicial">
        <i class="bi bi-house-door" aria-hidden="true"></i>
    </a>
    {% endif %}
</nav>
