import base64
import json
import math
import re
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    render_template,
    request,
)


dev_layout_editor_bp = Blueprint("dev_layout_editor", __name__)

_SLUG_PATTERN = re.compile(r"^[a-z0-9_-]{1,80}$")
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,80}$")
_TAG_PATTERN = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


def layout_css_path():
    return Path(current_app.root_path) / "static" / "css" / "layout-overrides.css"


def _validate_local_request():
    if not current_app.config.get("LAYOUT_EDITOR_ENABLED"):
        abort(404)
    if request.remote_addr not in {"127.0.0.1", "::1", "::ffff:127.0.0.1"}:
        abort(404)


def _available_pages():
    return sorted(
        template[:-5]
        for template in current_app.jinja_env.list_templates()
        if template.endswith(".html")
        and "/" not in template
        and template != "layout_editor.html"
    )


def _validate_page(page):
    if (
        not isinstance(page, str)
        or not _SLUG_PATTERN.fullmatch(page)
        or page not in _available_pages()
    ):
        return False
    return True


def _validate_items(items):
    if not isinstance(items, list) or len(items) > 500:
        return False

    for item in items:
        if not isinstance(item, dict):
            return False
        segments = item.get("segments")
        if not isinstance(segments, list) or len(segments) > 64:
            return False
        if not segments and not set(item).issubset({
            "segments",
            "color",
            "backgroundColor",
            "fontSize",
        }):
            return False
        for coordinate in ("x", "y"):
            if coordinate not in item:
                continue
            value = item[coordinate]
            if not _is_bounded_number(value, -5000, 5000):
                return False
        if ("x" in item) != ("y" in item):
            return False
        for dimension in ("width", "height"):
            if dimension in item and not _is_bounded_number(
                item[dimension], 20, 5000
            ):
                return False
        if "fontSize" in item and not _is_bounded_number(
            item["fontSize"], 8, 200
        ):
            return False
        for color in ("color", "backgroundColor"):
            if color in item and (
                not isinstance(item[color], str)
                or not _COLOR_PATTERN.fullmatch(item[color])
            ):
                return False
        if "text" in item and (
            not isinstance(item["text"], str) or len(item["text"]) > 500
        ):
            return False
        if "text" in item and (
            not isinstance(item.get("originalText"), str)
            or len(item["originalText"]) > 500
        ):
            return False
        for segment in segments:
            if not isinstance(segment, dict):
                return False
            tag = segment.get("tag")
            element_id = segment.get("id")
            classes = segment.get("classes", [])
            nth = segment.get("nth")
            if not isinstance(tag, str) or not _TAG_PATTERN.fullmatch(tag):
                return False
            if element_id is not None and (
                not isinstance(element_id, str)
                or not _IDENTIFIER_PATTERN.fullmatch(element_id)
            ):
                return False
            if (
                not isinstance(classes, list)
                or len(classes) > 5
                or any(
                    not isinstance(name, str)
                    or not _IDENTIFIER_PATTERN.fullmatch(name)
                    for name in classes
                )
            ):
                return False
            if (
                isinstance(nth, bool)
                or not isinstance(nth, int)
                or not 1 <= nth <= 10000
            ):
                return False
    return True


def _is_bounded_number(value, minimum, maximum):
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and minimum <= value <= maximum
        and math.isfinite(value)
    )


def _selector_for(segments):
    selector = "body"
    for segment in segments:
        part = segment["tag"]
        if segment.get("id"):
            part += f"#{segment['id']}"
        else:
            part += "".join(f".{name}" for name in segment.get("classes", []))
            part += f":nth-of-type({segment['nth']})"
        selector += f" > {part}"
    return selector


def _page_markers(page):
    return (
        f"/* layout-editor-page:{page}:start */",
        f"/* layout-editor-page:{page}:end */",
    )


def _page_data_comment(page, items):
    encoded = base64.urlsafe_b64encode(
        json.dumps(items, separators=(",", ":")).encode("utf-8")
    ).decode("ascii").rstrip("=")
    return f"/* layout-editor-data:{page}:{encoded} */"


def _read_page_items(page):
    content = layout_css_path().read_text(encoding="utf-8")
    match = re.search(
        rf"(?m)^/\* layout-editor-data:{re.escape(page)}:([A-Za-z0-9_-]*) \*/$",
        content,
    )
    if not match:
        return []

    encoded = match.group(1)
    encoded += "=" * (-len(encoded) % 4)
    try:
        items = json.loads(base64.urlsafe_b64decode(encoded).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Não foi possível ler os ajustes visuais de {page}."
        ) from error
    if not _validate_items(items):
        raise RuntimeError(f"Os ajustes visuais salvos para {page} são inválidos.")
    return items


def _replace_page_block(content, page, items):
    start, end = _page_markers(page)
    block_pattern = re.compile(
        rf"(?ms)^{re.escape(start)}\r?\n.*?^{re.escape(end)}(?:\r?\n)?"
    )
    existing = block_pattern.search(content)
    if not items:
        return block_pattern.sub("", content).rstrip() + "\n"

    rules = []
    for item in items:
        selector = _selector_for(item["segments"])
        declarations = []
        if "x" in item:
            declarations.append(
                f'translate: {int(round(item["x"]))}px '
                f'{int(round(item["y"]))}px !important;'
            )
        if "width" in item or "height" in item:
            declarations.append("box-sizing: border-box !important;")
        if "width" in item:
            declarations.extend([
                f'width: {int(round(item["width"]))}px !important;',
                "min-width: 0 !important;",
                "max-width: none !important;",
                "flex-basis: auto !important;",
                "flex-grow: 0 !important;",
            ])
        if "height" in item:
            declarations.extend([
                f'height: {int(round(item["height"]))}px !important;',
                "min-height: 0 !important;",
            ])
        if "color" in item:
            declarations.append(f'color: {item["color"]} !important;')
        if "backgroundColor" in item:
            declarations.append(
                f'background-color: {item["backgroundColor"]} !important;'
            )
        if "fontSize" in item:
            declarations.append(
                f'font-size: {int(round(item["fontSize"]))}px !important;'
            )
        if not declarations:
            continue
        rules.append(
            f'html[data-layout-page="{page}"] {selector} {{\n'
            + "".join(f"    {declaration}\n" for declaration in declarations)
            + "}"
        )

    block = "\n".join((
        start,
        _page_data_comment(page, items),
        *rules,
        end,
    ))
    if existing:
        return content[:existing.start()] + block + "\n" + content[existing.end():]
    return content.rstrip() + "\n\n" + block + "\n"


@dev_layout_editor_bp.before_request
def require_local_development():
    _validate_local_request()


@dev_layout_editor_bp.route("/__dev/layout-editor")
def editor():
    pages = _available_pages()
    requested_page = request.args.get("pagina", "prontuario")
    initial_page = requested_page if _validate_page(requested_page) else "prontuario"
    return render_template(
        "dev/layout_editor.html",
        pages=pages,
        initial_page=initial_page,
    )


@dev_layout_editor_bp.route(
    "/__dev/layout-editor/state/<string:page>",
    methods=["GET"],
)
def page_state(page):
    if not _validate_page(page):
        abort(404)
    css_path = layout_css_path()
    items = _read_page_items(page) if css_path.exists() else []
    return jsonify({"page": page, "items": items}), 200


@dev_layout_editor_bp.route(
    "/__dev/layout-editor/save",
    methods=["POST"],
)
def save_page_state():
    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or not _validate_page(data.get("page"))
        or not _validate_items(data.get("items"))
    ):
        return jsonify({"erro": "Os ajustes visuais enviados são inválidos."}), 400

    css_path = layout_css_path()
    content = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    updated = _replace_page_block(content, data["page"], data["items"])
    css_path.write_text(updated, encoding="utf-8")
    return jsonify({
        "mensagem": "Ajustes gravados em layout-overrides.css.",
        "page": data["page"],
    }), 200
