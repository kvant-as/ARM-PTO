let dialogNumber = 0;
let catalogDrafts;

document.addEventListener("click", async event => {
    const button = event.target.closest("[data-more-references]");
    if (!button || button.disabled) return;
    button.disabled = true;
    try {
        const response = await fetch(button.dataset.moreReferences);
        if (!response.ok) throw new Error();
        const html = await response.text();
        const previous = button.previousElementSibling;
        button.insertAdjacentHTML("beforebegin", html);
        button.remove();
        previous.nextElementSibling?.focus({preventScroll: true});
    } catch {
        button.disabled = false;
        button.textContent = "Не удалось загрузить. Повторить";
    }
});

function fragmentUrl(href) {
    const url = new URL(href);
    url.searchParams.set("fragment", "1");
    return url;
}

function openRelated(field) {
    const url = new URL(field.dataset.url, location.href);
    if (catalogDrafts) url.searchParams.set("draft", "1");
    openEditor(url, field.querySelector(".choice-trigger"), data => {
        setChoice(field, data.code, data.label);
    }, catalogDrafts && ((form, done) => catalogDrafts.setup(field, form, done)));
}

function setupEditor(root, url, cancel, saved) {
    const dialog = root.closest("dialog");
    const prefix = dialog ? "related-" + (++dialogNumber) + "-" : "";
    if (dialog) {
        dialog.setAttribute("aria-label", root.querySelector("h1, h2").textContent);
        for (const label of root.querySelectorAll("label[for]")) {
            const control = root.querySelector("#" + label.htmlFor);
            control.id = label.htmlFor = prefix + label.htmlFor;
            const description = control.getAttribute("aria-describedby");
            if (description) {
                root.querySelector("#" + description).id = prefix + description;
                control.setAttribute("aria-describedby", prefix + description);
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
            if (response.status === 404 || ([400, 409].includes(response.status) &&
                response.headers.get("content-type")?.includes("application/json"))) {
                const result = response.status === 404 ? {message: "Запись не найдена. Закройте форму и обновите данные."}
                    : await response.json();
                const error = root.querySelector("[role=alert]") || document.createElement("p");
                error.setAttribute("role", "alert");
                error.className = "error";
                error.textContent = result.message;
                root.querySelector(".delete-references")?.remove();
                form.before(error);
                if (result.references) error.insertAdjacentHTML("afterend", result.references);
                error.scrollIntoView({block: "start"});
                return;
            }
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

async function openEditor(url, trigger, saved, configure) {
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
    dialog.setAttribute("aria-label", "Загрузка формы");
    dialog.showModal();
    try {
        const html = await fetchWithSkeleton(url, {target: dialog, layout: "editor", signal: controller.signal});
        if (!dialog.open) return;
        dialog.innerHTML = html;
        const done = data => {
            dialog.close();
            saved(data);
        };
        setupEditor(dialog, url, () => dialog.close(), done);
        configure?.(dialog.querySelector("form"), done);
    } catch {
        if (!dialog.open) return;
        dialog.close();
        alert("Не удалось загрузить форму. Повторите попытку.");
    }
}

async function loadDetail(detail, showList) {
    const url = fragmentUrl(location.href);
    try {
        if (!detail.querySelector("form")) {
            detail.innerHTML = await fetchWithSkeleton(url, {target: detail, layout: "editor"});
        }
        setupEditor(detail, url, () => showList(), showList);
    } catch {
        detail.textContent = "Не удалось загрузить запись. Обновите страницу.";
    }
}
