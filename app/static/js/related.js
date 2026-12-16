let dialogNumber = 0;

function fragmentUrl(href) {
    const url = new URL(href);
    url.searchParams.set("fragment", "1");
    return url;
}

function openRelated(field) {
    openEditor(field.dataset.url, field.querySelector(".choice-trigger"), data => {
        setChoice(field, data.code, data.label);
    });
}

function setupEditor(root, url, cancel, saved) {
    const dialog = root.closest("dialog");
    const prefix = dialog ? "related-" + (++dialogNumber) + "-" : "";
    if (dialog) {
        dialog.setAttribute("aria-label", root.querySelector("h1, h2").textContent);
        for (const label of root.querySelectorAll("label[for]")) {
            const control = root.querySelector("#" + label.htmlFor);
            control.id = label.htmlFor = prefix + label.htmlFor;
            const errorId = control.getAttribute("aria-describedby");
            if (errorId) {
                root.querySelector("#" + errorId).id = prefix + errorId;
                control.setAttribute("aria-describedby", prefix + errorId);
            }
        }
    }
    setupRelations(root);
    const form = root.querySelector("form");
    for (const close of root.querySelectorAll(".cancel, .dismiss")) {
        close.onclick = event => {
            event.preventDefault();
            if (!form.inert) cancel();
        };
    }
    form.onsubmit = async event => {
        event.preventDefault();
        if (form.inert) return;
        const body = new FormData(form);
        form.inert = true;
        if (dialog) dialog.oncancel = e => e.preventDefault();
        let data;
        try {
            const response = await fetch(url, {method: "POST", body, redirect: "error"});
            if (response.status === 422) {
                root.innerHTML = await response.text();
                root.scrollTop = 0;
                setupEditor(root, url, cancel, saved);
                return;
            }
            if (!response.ok) throw new Error();
            data = await response.json();
        } catch {
            alert("Не удалось подтвердить операцию. Проверьте таблицу перед повторной попыткой.");
            return;
        } finally {
            form.inert = false;
            if (dialog) dialog.oncancel = null;
        }
        saved(data);
    };
    const first = form.querySelector("[aria-invalid]") ||
        form.querySelector(".choice-trigger, input:not([type=hidden]), select, textarea, .cancel");
    first?.focus({preventScroll: true});
    root.querySelector("[aria-invalid], [role=alert]")?.scrollIntoView({block: "nearest"});
}

async function openEditor(url, trigger, saved) {
    const dialog = document.createElement("dialog");
    if ("closedBy" in dialog) {
        dialog.closedBy = "any";
    } else {
        // Ignore drags that start inside the form and end on the backdrop.
        const outside = event => {
            if (event.target !== dialog) return false;
            const rect = dialog.getBoundingClientRect();
            return event.clientX < rect.left || event.clientX > rect.right ||
                event.clientY < rect.top || event.clientY > rect.bottom;
        };
        let startedOutside = false;
        dialog.addEventListener("pointerdown", event => {
            startedOutside = outside(event);
        });
        dialog.addEventListener("click", event => {
            if (startedOutside && outside(event) && !dialog.querySelector("form[inert]")) {
                dialog.close();
            }
        });
    }
    const controller = new AbortController();
    document.body.append(dialog);
    dialog.addEventListener("close", () => {
        controller.abort();
        if (dialog.querySelector(".choice-popup")) closeChoices?.(false);
        dialog.remove();
        trigger.focus({preventScroll: true});
    });
    dialog.showModal();
    const loading = setTimeout(() => { dialog.textContent = "Загрузка…"; }, 150);
    try {
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) throw new Error();
        const html = await response.text();
        if (!dialog.open) return;
        dialog.innerHTML = html;
        setupEditor(dialog, url, () => dialog.close(), data => {
            dialog.close();
            saved(data);
        });
    } catch {
        if (!dialog.open) return;
        dialog.close();
        alert("Не удалось загрузить форму. Повторите попытку.");
    } finally {
        clearTimeout(loading);
    }
}

async function loadDetail(detail, showList) {
    const url = fragmentUrl(location.href);
    try {
        if (!detail.querySelector("form")) {
            const response = await fetch(url);
            if (!response.ok) throw new Error();
            detail.innerHTML = await response.text();
        }
        setupEditor(detail, url, () => showList(), showList);
    } catch {
        detail.textContent = "Не удалось загрузить запись. Обновите страницу.";
    }
}
