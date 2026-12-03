(() => {
    const pageSelect = document.getElementById("pageSelect");
    const preview = document.getElementById("pagePreview");
    const toggleButton = document.getElementById("toggleEditing");
    const selectPageBackgroundButton =
        document.getElementById("selectPageBackground");
    const selectParentButton = document.getElementById("selectParent");
    const saveButton = document.getElementById("saveLayout");
    const resetButton = document.getElementById("resetLayout");
    const textColorInput = document.getElementById("textColor");
    const backgroundColorInput = document.getElementById("backgroundColor");
    const fontSizeInput = document.getElementById("fontSize");
    const elementWidthInput = document.getElementById("elementWidth");
    const elementHeightInput = document.getElementById("elementHeight");
    const selectedElementLabel = document.getElementById("selectedElement");
    const status = document.getElementById("editorStatus");
    const blockedTags = new Set([
        "HTML",
        "HEAD",
        "SCRIPT",
        "STYLE",
        "LINK",
        "META",
        "TITLE",
        "BASE"
    ]);

    let activePage = pageSelect.value;
    let items = [];
    let editing = false;
    let dirty = false;
    let drag = null;
    let resizeDrag = null;
    let previewDocument;
    let selectedElement = null;
    let selectedSegments = null;
    let selectionOverlay = null;
    let selectionFrame = null;

    function setStatus(message, isError = false) {
        status.textContent = message;
        status.style.color = isError ? "#b91c1c" : "#334155";
    }

    function setDirty(value) {
        dirty = value;
        saveButton.disabled = !dirty;
    }

    function previewUrl(page) {
        return page === "index" ? "/" : `/${encodeURIComponent(page)}.html`;
    }

    function pageSelector(page) {
        return `/__dev/layout-editor/state/${encodeURIComponent(page)}`;
    }

    async function request(url, options = {}) {
        const response = await fetch(url, {
            ...options,
            headers: {
                "Content-Type": "application/json",
                ...(options.headers || {})
            }
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.erro || `A solicitação falhou (${response.status}).`);
        }
        return data;
    }

    async function loadPage(page) {
        setStatus("Carregando página...");
        try {
            const state = await request(pageSelector(page));
            items = state.items;
            activePage = page;
            clearSelection();
            setDirty(false);
            preview.src = previewUrl(page);
            setStatus(`Editando ${page}.html`);
        } catch (error) {
            setStatus(error.message, true);
        }
    }

    function validClassName(value) {
        return /^[A-Za-z_][A-Za-z0-9_-]{0,80}$/.test(value);
    }

    function segmentFor(element) {
        const parent = element.parentElement;
        const siblings = parent
            ? Array.from(parent.children).filter(
                (sibling) => sibling.tagName === element.tagName
            )
            : [];
        const classes = Array.from(element.classList)
            .filter(validClassName)
            .slice(0, 5);
        const id = validClassName(element.id) ? element.id : null;
        return {
            tag: element.tagName.toLowerCase(),
            id,
            classes,
            nth: siblings.indexOf(element) + 1
        };
    }

    function segmentsFor(element) {
        const segments = [];
        let current = element;
        while (current && current !== previewDocument.body) {
            segments.unshift(segmentFor(current));
            current = current.parentElement;
        }
        return current === previewDocument.body ? segments : null;
    }

    function translateFor(element) {
        const value = preview.contentWindow
            .getComputedStyle(element)
            .getPropertyValue("translate")
            .trim();
        if (!value || value === "none") {
            return { x: 0, y: 0 };
        }
        const numbers = value.match(/-?\d+(?:\.\d+)?px/g);
        if (!numbers || numbers.length === 0 || numbers.length > 2) {
            return null;
        }
        return {
            x: Number.parseFloat(numbers[0]),
            y: numbers[1] ? Number.parseFloat(numbers[1]) : 0
        };
    }

    function itemKey(segments) {
        return JSON.stringify(segments);
    }

    function findItem(segments) {
        const key = itemKey(segments);
        return items.find((item) => itemKey(item.segments) === key);
    }

    function saveItem(segments, values) {
        let item = findItem(segments);
        if (!item) {
            item = { segments };
            items.push(item);
        }
        Object.assign(item, values);
    }

    function colorToHex(value, fallback) {
        const channels = value.match(/\d+(?:\.\d+)?/g);
        if (
            !channels
            || channels.length < 3
            || (value.startsWith("rgba") && Number(channels[3]) === 0)
        ) {
            return fallback;
        }
        return `#${channels.slice(0, 3).map((channel) => {
            const component = Math.max(0, Math.min(255, Math.round(Number(channel))));
            return component.toString(16).padStart(2, "0");
        }).join("")}`;
    }

    function clearSelection() {
        if (selectedElement) {
            selectedElement.removeAttribute("data-dev-layout-selected");
        }
        selectedElement = null;
        selectedSegments = null;
        selectParentButton.disabled = true;
        textColorInput.disabled = true;
        backgroundColorInput.disabled = true;
        fontSizeInput.disabled = true;
        elementWidthInput.disabled = true;
        elementHeightInput.disabled = true;
        selectedElementLabel.textContent = "Selecione um elemento";
        if (selectionOverlay) {
            selectionOverlay.style.display = "none";
        }
    }

    function updateSelectionOverlay() {
        if (!selectionFrame || !selectedElement || !editing) {
            if (selectionOverlay) {
                selectionOverlay.style.display = "none";
            }
            return;
        }
        const rect = selectedElement.getBoundingClientRect();
        selectionOverlay.style.display = "block";
        selectionFrame.style.left = `${rect.left}px`;
        selectionFrame.style.top = `${rect.top}px`;
        selectionFrame.style.width = `${rect.width}px`;
        selectionFrame.style.height = `${rect.height}px`;
        for (const handle of selectionFrame.querySelectorAll("[data-resize]")) {
            handle.hidden = selectedElement === previewDocument.body;
        }
    }

    function selectElement(element, segments) {
        if (selectedElement && selectedElement !== element) {
            selectedElement.removeAttribute("data-dev-layout-selected");
        }
        selectedElement = element;
        selectedSegments = segments;
        element.setAttribute("data-dev-layout-selected", "true");
        const computed = preview.contentWindow.getComputedStyle(element);
        textColorInput.value = colorToHex(computed.color, "#000000");
        backgroundColorInput.value = colorToHex(
            computed.backgroundColor,
            "#ffffff"
        );
        fontSizeInput.value = String(Math.round(Number.parseFloat(computed.fontSize)));
        const rect = element.getBoundingClientRect();
        elementWidthInput.value = String(Math.round(rect.width));
        elementHeightInput.value = String(Math.round(rect.height));
        textColorInput.disabled = !editing;
        backgroundColorInput.disabled = !editing;
        fontSizeInput.disabled = !editing;
        const canResize = editing && element !== previewDocument.body;
        elementWidthInput.disabled = !canResize;
        elementHeightInput.disabled = !canResize;
        selectParentButton.disabled =
            !editing
            || element === previewDocument.body
            || !element.parentElement
            || element.parentElement === previewDocument.documentElement;
        const classSuffix = Array.from(element.classList)
            .slice(0, 2)
            .map((name) => `.${name}`)
            .join("");
        selectedElementLabel.textContent =
            `${element.tagName.toLowerCase()}${element.id ? `#${element.id}` : ""}`
            + classSuffix;
        updateSelectionOverlay();
    }

    function updateSelectedProperty(
        itemProperty,
        cssProperty,
        cssValue,
        savedValue = cssValue
    ) {
        if (!editing || !selectedElement || !selectedSegments) {
            return;
        }
        selectedElement.style.setProperty(cssProperty, cssValue, "important");
        saveItem(selectedSegments, { [itemProperty]: savedValue });
        setDirty(true);
        setStatus("Alteração pendente. Salve para gravar no código.");
        updateSelectionOverlay();
    }

    function setElementDimension(element, dimension, value) {
        element.style.setProperty("box-sizing", "border-box", "important");
        element.style.setProperty(dimension, `${value}px`, "important");
        if (dimension === "width") {
            element.style.setProperty("min-width", "0", "important");
            element.style.setProperty("max-width", "none", "important");
            element.style.setProperty("flex-basis", "auto", "important");
            element.style.setProperty("flex-grow", "0", "important");
        } else {
            element.style.setProperty("min-height", "0", "important");
        }
    }

    function updateSelectedDimension(dimension, input) {
        if (!editing || !selectedElement || !selectedSegments) {
            return;
        }
        const value = Number(input.value);
        if (!Number.isFinite(value) || value < 20 || value > 5000) {
            setStatus("O tamanho deve estar entre 20 e 5000 px.", true);
            return;
        }
        const roundedValue = Math.round(value);
        input.value = String(roundedValue);
        setElementDimension(selectedElement, dimension, roundedValue);
        saveItem(selectedSegments, { [dimension]: roundedValue });
        setDirty(true);
        setStatus("Alteração pendente. Salve para gravar no código.");
        updateSelectionOverlay();
    }

    function beginDrag(event) {
        if (!editing || event.button !== 0) {
            return;
        }
        const eventTarget = event.target instanceof preview.contentWindow.Element
            ? event.target
            : null;
        const svgTarget = eventTarget && eventTarget.closest("svg");
        const target = svgTarget || eventTarget;
        if (
            !target
            || target.closest("[data-dev-layout-overlay]")
            || target.isContentEditable
            || blockedTags.has(target.tagName)
        ) {
            return;
        }
        const position = translateFor(target);
        if (!position) {
            setStatus(
                "Este elemento já usa uma posição CSS complexa e não pode ser movido com segurança.",
                true
            );
            return;
        }
        const segments = segmentsFor(target);
        if (
            !segments
            || (segments.length === 0 && target !== previewDocument.body)
        ) {
            return;
        }

        selectElement(target, segments);
        if (target === previewDocument.body) {
            return;
        }
        event.preventDefault();
        event.stopPropagation();
        drag = {
            element: target,
            pointerId: event.pointerId,
            startX: event.clientX,
            startY: event.clientY,
            baseX: position.x,
            baseY: position.y,
            segments,
            moved: false
        };
        target.setPointerCapture(event.pointerId);
    }

    function moveElement(event) {
        if (!drag || event.pointerId !== drag.pointerId) {
            return;
        }
        const deltaX = event.clientX - drag.startX;
        const deltaY = event.clientY - drag.startY;
        if (!drag.moved && Math.hypot(deltaX, deltaY) < 2) {
            return;
        }
        drag.moved = true;
        event.preventDefault();
        const x = drag.baseX + deltaX;
        const y = drag.baseY + deltaY;
        drag.element.style.setProperty(
            "translate",
            `${x}px ${y}px`,
            "important"
        );
        updateSelectionOverlay();
        setStatus(`Posição: ${Math.round(x)} px, ${Math.round(y)} px`);
    }

    function finishDrag(event) {
        if (!drag || event.pointerId !== drag.pointerId) {
            return;
        }
        const completedDrag = drag;
        drag = null;
        if (!completedDrag.moved) {
            return;
        }
        const x = completedDrag.baseX + event.clientX - completedDrag.startX;
        const y = completedDrag.baseY + event.clientY - completedDrag.startY;
        completedDrag.element.style.setProperty(
            "translate",
            `${x}px ${y}px`,
            "important"
        );
        saveItem(completedDrag.segments, {
            x: Math.round(x),
            y: Math.round(y)
        });
        setDirty(true);
        updateSelectionOverlay();
        setStatus("Alteração pendente. Salve para gravar no código.");
    }

    function beginResize(event) {
        if (!editing || event.button !== 0 || !selectedElement) {
            return;
        }
        const rect = selectedElement.getBoundingClientRect();
        const mode = event.currentTarget.dataset.resize;
        resizeDrag = {
            element: selectedElement,
            segments: selectedSegments,
            pointerId: event.pointerId,
            startX: event.clientX,
            startY: event.clientY,
            width: rect.width,
            height: rect.height,
            resizeWidth: mode !== "bottom",
            resizeHeight: mode !== "right",
            moved: false
        };
        event.preventDefault();
        event.stopPropagation();
        event.currentTarget.setPointerCapture(event.pointerId);
    }

    function moveResize(event) {
        if (!resizeDrag || event.pointerId !== resizeDrag.pointerId) {
            return;
        }
        const deltaX = event.clientX - resizeDrag.startX;
        const deltaY = event.clientY - resizeDrag.startY;
        if (!resizeDrag.moved && Math.hypot(deltaX, deltaY) < 2) {
            return;
        }
        resizeDrag.moved = true;
        event.preventDefault();
        const width = Math.max(20, Math.min(5000, resizeDrag.width + deltaX));
        const height = Math.max(20, Math.min(5000, resizeDrag.height + deltaY));
        if (resizeDrag.resizeWidth) {
            setElementDimension(resizeDrag.element, "width", width);
            resizeDrag.currentWidth = width;
        }
        if (resizeDrag.resizeHeight) {
            setElementDimension(resizeDrag.element, "height", height);
            resizeDrag.currentHeight = height;
        }
        updateSelectionOverlay();
        setStatus(
            `Tamanho: ${Math.round(resizeDrag.currentWidth || resizeDrag.width)} × `
            + `${Math.round(resizeDrag.currentHeight || resizeDrag.height)} px`
        );
    }

    function finishResize(event) {
        if (!resizeDrag || event.pointerId !== resizeDrag.pointerId) {
            return;
        }
        const completedResize = resizeDrag;
        resizeDrag = null;
        if (!completedResize.moved) {
            return;
        }
        const values = {};
        if (completedResize.resizeWidth) {
            values.width = Math.round(completedResize.currentWidth);
        }
        if (completedResize.resizeHeight) {
            values.height = Math.round(completedResize.currentHeight);
        }
        saveItem(completedResize.segments, values);
        setDirty(true);
        updateSelectionOverlay();
        setStatus("Alteração pendente. Salve para gravar no código.");
    }

    function createSelectionOverlay() {
        selectionOverlay = previewDocument.createElement("div");
        selectionOverlay.dataset.devLayoutOverlay = "true";
        Object.assign(selectionOverlay.style, {
            position: "fixed",
            inset: "0",
            zIndex: "2147483647",
            pointerEvents: "none"
        });

        selectionFrame = previewDocument.createElement("div");
        Object.assign(selectionFrame.style, {
            position: "absolute",
            border: "2px dashed #2563eb",
            boxSizing: "border-box",
            pointerEvents: "none"
        });
        selectionOverlay.append(selectionFrame);

        const handles = [
            { mode: "right", left: "100%", top: "50%", cursor: "ew-resize" },
            { mode: "bottom", left: "50%", top: "100%", cursor: "ns-resize" },
            { mode: "corner", left: "100%", top: "100%", cursor: "nwse-resize" }
        ];
        for (const handleOptions of handles) {
            const handle = previewDocument.createElement("button");
            handle.type = "button";
            handle.dataset.resize = handleOptions.mode;
            handle.setAttribute("aria-label", "Redimensionar elemento");
            Object.assign(handle.style, {
                position: "absolute",
                left: handleOptions.left,
                top: handleOptions.top,
                width: "14px",
                height: "14px",
                padding: "0",
                border: "2px solid #1d4ed8",
                borderRadius: "50%",
                background: "#fff",
                transform: "translate(-50%, -50%)",
                cursor: handleOptions.cursor,
                pointerEvents: "auto",
                touchAction: "none"
            });
            handle.addEventListener("pointerdown", beginResize);
            selectionFrame.append(handle);
        }
        previewDocument.body.append(selectionOverlay);
    }

    function finishTextEditing(target, previousText, originalText, segments) {
        target.removeAttribute("contenteditable");
        target.removeEventListener("keydown", handleTextKeydown);
        const text = target.textContent;
        if (text.length > 500) {
            target.textContent = previousText;
            setStatus("O texto pode ter no máximo 500 caracteres.", true);
            return;
        }
        if (text !== previousText) {
            saveItem(segments, { text, originalText });
            setDirty(true);
            setStatus("Alteração pendente. Salve para gravar no código.");
        }
        updateSelectionOverlay();
    }

    function handleTextKeydown(event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            event.currentTarget.blur();
        } else if (event.key === "Escape") {
            event.preventDefault();
            event.currentTarget.textContent =
                event.currentTarget.dataset.devLayoutOriginalText;
            event.currentTarget.blur();
        }
    }

    function beginTextEditing(event) {
        if (!editing) {
            return;
        }
        const target = event.target instanceof preview.contentWindow.Element
            ? event.target
            : null;
        if (!target || target.closest("[data-dev-layout-overlay]")) {
            return;
        }
        event.preventDefault();
        event.stopPropagation();
        const segments = segmentsFor(target);
        if (!segments || target.children.length > 0 || !target.textContent.trim()) {
            setStatus(
                "Edite por duplo clique apenas textos simples, sem elementos internos.",
                true
            );
            return;
        }
        selectElement(target, segments);
        const previousText = target.textContent;
        const savedItem = findItem(segments);
        const originalText = savedItem && typeof savedItem.originalText === "string"
            ? savedItem.originalText
            : previousText;
        target.dataset.devLayoutOriginalText = previousText;
        target.setAttribute("contenteditable", "true");
        target.focus();
        target.addEventListener("keydown", handleTextKeydown);
        target.addEventListener("blur", () => {
            delete target.dataset.devLayoutOriginalText;
            finishTextEditing(target, previousText, originalText, segments);
        }, { once: true });
        const selection = preview.contentWindow.getSelection();
        const range = previewDocument.createRange();
        range.selectNodeContents(target);
        range.collapse(false);
        selection.removeAllRanges();
        selection.addRange(range);
        setStatus("Edite o texto diretamente. Pressione Enter para concluir.");
    }

    function installPreviewEditor() {
        try {
            previewDocument = preview.contentDocument;
            if (!previewDocument || !previewDocument.body) {
                throw new Error("A prévia não carregou corretamente.");
            }
            const editorStyle = previewDocument.createElement("style");
            editorStyle.textContent = `
                html.dev-layout-editing * {
                    user-select: none !important;
                }
                html.dev-layout-editing *:hover {
                    outline: 2px dashed #2563eb !important;
                    cursor: move !important;
                }
                html.dev-layout-editing [data-dev-layout-selected="true"] {
                    outline: 2px solid #dc2626 !important;
                    opacity: 0.9;
                }
                html.dev-layout-editing [contenteditable="true"] {
                    user-select: text !important;
                    cursor: text !important;
                    outline: 2px solid #dc2626 !important;
                }
            `;
            previewDocument.head.append(editorStyle);
            createSelectionOverlay();
            previewDocument.addEventListener("pointerdown", beginDrag, true);
            previewDocument.addEventListener("pointermove", moveElement, true);
            previewDocument.addEventListener("pointermove", moveResize, true);
            previewDocument.addEventListener("pointerup", finishDrag, true);
            previewDocument.addEventListener("pointerup", finishResize, true);
            previewDocument.addEventListener("pointercancel", finishDrag, true);
            previewDocument.addEventListener("pointercancel", finishResize, true);
            previewDocument.addEventListener("dragstart", (event) => {
                if (editing) {
                    event.preventDefault();
                }
            }, true);
            previewDocument.addEventListener("dblclick", beginTextEditing, true);
            previewDocument.addEventListener("click", (event) => {
                if (
                    editing
                    && !(event.target instanceof preview.contentWindow.Element
                        && event.target.isContentEditable)
                ) {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                }
            }, true);
            previewDocument.addEventListener("scroll", updateSelectionOverlay, true);
            preview.contentWindow.addEventListener("resize", updateSelectionOverlay);
            previewDocument.documentElement.classList.toggle(
                "dev-layout-editing",
                editing
            );
            updateSelectionOverlay();
        } catch (error) {
            setStatus(error.message, true);
        }
    }

    textColorInput.addEventListener("input", () => {
        updateSelectedProperty("color", "color", textColorInput.value);
    });
    backgroundColorInput.addEventListener("input", () => {
        updateSelectedProperty(
            "backgroundColor",
            "background-color",
            backgroundColorInput.value
        );
    });
    fontSizeInput.addEventListener("change", () => {
        const value = Number(fontSizeInput.value);
        if (!Number.isFinite(value) || value < 8 || value > 200) {
            setStatus("A fonte deve ter entre 8 e 200 px.", true);
            return;
        }
        updateSelectedProperty("fontSize", "font-size", `${value}px`, value);
    });
    elementWidthInput.addEventListener("change", () => {
        updateSelectedDimension("width", elementWidthInput);
    });
    elementHeightInput.addEventListener("change", () => {
        updateSelectedDimension("height", elementHeightInput);
    });

    selectPageBackgroundButton.addEventListener("click", () => {
        if (!editing || !previewDocument) {
            return;
        }
        selectElement(previewDocument.body, []);
        setStatus("Fundo da página selecionado. Escolha uma cor e salve.");
    });

    selectParentButton.addEventListener("click", () => {
        if (!editing || !selectedElement) {
            return;
        }
        const parent = selectedElement.parentElement;
        const segments = parent ? segmentsFor(parent) : null;
        if (!parent || !segments || parent === previewDocument.documentElement) {
            setStatus("Não há outro elemento pai para selecionar.", true);
            return;
        }
        selectElement(parent, segments);
        setStatus("Elemento pai selecionado. Ajuste tamanho e salve.");
    });

    toggleButton.addEventListener("click", () => {
        editing = !editing;
        toggleButton.textContent = editing ? "Concluir edição" : "Ativar edição";
        selectPageBackgroundButton.disabled = !editing;
        selectParentButton.disabled =
            !editing
            || !selectedElement
            || selectedElement === previewDocument.body
            || !selectedElement.parentElement
            || selectedElement.parentElement === previewDocument.documentElement;
        if (previewDocument) {
            previewDocument.documentElement.classList.toggle(
                "dev-layout-editing",
                editing
            );
        }
        for (const control of [
            textColorInput,
            backgroundColorInput,
            fontSizeInput
        ]) {
            control.disabled = !editing || !selectedElement;
        }
        for (const control of [elementWidthInput, elementHeightInput]) {
            control.disabled =
                !editing
                || !selectedElement
                || selectedElement === previewDocument.body;
        }
        updateSelectionOverlay();
        setStatus(
            editing
                ? "Arraste qualquer elemento visual, incluindo imagens e ícones, para mover."
                : "Modo de edição desativado."
        );
    });

    saveButton.addEventListener("click", async () => {
        saveButton.disabled = true;
        try {
            const result = await request("/__dev/layout-editor/save", {
                method: "POST",
                body: JSON.stringify({ page: activePage, items })
            });
            editing = false;
            toggleButton.textContent = "Ativar edição";
            selectPageBackgroundButton.disabled = true;
            selectParentButton.disabled = true;
            for (const control of [
                textColorInput,
                backgroundColorInput,
                fontSizeInput,
                elementWidthInput,
                elementHeightInput
            ]) {
                control.disabled = true;
            }
            setDirty(false);
            clearSelection();
            setStatus(result.mensagem);
            preview.src = previewUrl(activePage);
        } catch (error) {
            saveButton.disabled = false;
            setStatus(error.message, true);
        }
    });

    resetButton.addEventListener("click", async () => {
        if (!window.confirm(`Remover os ajustes de ${activePage}.html?`)) {
            return;
        }
        resetButton.disabled = true;
        try {
            await request("/__dev/layout-editor/save", {
                method: "POST",
                body: JSON.stringify({ page: activePage, items: [] })
            });
            items = [];
            editing = false;
            toggleButton.textContent = "Ativar edição";
            selectPageBackgroundButton.disabled = true;
            clearSelection();
            setDirty(false);
            preview.src = previewUrl(activePage);
            setStatus("A página voltou ao layout definido no HTML e CSS.");
        } catch (error) {
            setStatus(error.message, true);
        } finally {
            resetButton.disabled = false;
        }
    });

    pageSelect.addEventListener("change", () => {
        if (dirty && !window.confirm("Descartar os movimentos ainda não salvos?")) {
            pageSelect.value = activePage;
            return;
        }
        editing = false;
        toggleButton.textContent = "Ativar edição";
        selectPageBackgroundButton.disabled = true;
        loadPage(pageSelect.value);
    });

    preview.addEventListener("load", installPreviewEditor);
    loadPage(activePage);
})();
