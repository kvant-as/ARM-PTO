let dialogNumber = 0;

async function openRelated(field) {
    const trigger = field.querySelector(".choice-trigger");
    const dialog = document.createElement("dialog");
    const prefix = "related-" + (++dialogNumber) + "-";
    const controller = new AbortController();
    dialog.setAttribute("aria-label", "Добавить запись · " + field.dataset.title);
    document.body.append(dialog);
    dialog.addEventListener("close", () => {
        controller.abort();
        if (dialog.querySelector(".choice-popup")) closeChoices?.(false);
        dialog.remove();
        trigger.focus({preventScroll: true});
    });

    function render(html) {
        dialog.innerHTML = html;
        dialog.scrollTop = 0;
        for (const label of dialog.querySelectorAll("label[for]")) {
            const control = dialog.querySelector("#" + label.htmlFor);
            control.id = label.htmlFor = prefix + label.htmlFor;
            const errorId = control.getAttribute("aria-describedby");
            if (errorId) {
                dialog.querySelector("#" + errorId).id = prefix + errorId;
                control.setAttribute("aria-describedby", prefix + errorId);
            }
        }
        setupRelations(dialog);
        const form = dialog.querySelector("form");
        for (const close of dialog.querySelectorAll(".cancel, .dismiss")) {
            close.onclick = () => { if (!form.inert) dialog.close(); };
        }
        form.onsubmit = save;
        const first = form.querySelector("[aria-invalid]") ||
            form.querySelector(".choice-trigger, input:not([type=hidden]), select, textarea");
        first?.focus({preventScroll: true});
        if (first?.hasAttribute("aria-invalid")) first.scrollIntoView({block: "nearest"});
    }

    async function save(event) {
        event.preventDefault();
        const form = event.currentTarget;
        const body = new FormData(form);
        form.inert = true;
        dialog.oncancel = e => e.preventDefault();
        try {
            const response = await fetch(field.dataset.url, {method: "POST", body});
            if (response.status === 422) {
                render(await response.text());
                return;
            }
            if (response.status !== 201) throw new Error();
            const {code, label} = await response.json();
            setChoice(field, code, label);
            dialog.close();
        } catch {
            alert("Не удалось подтвердить сохранение. Проверьте связанную таблицу перед повторной попыткой.");
        } finally {
            form.inert = false;
            dialog.oncancel = null;
        }
    }

    // Block the parent immediately, but don't flash a loading panel for a fast response.
    dialog.showModal();
    const loading = setTimeout(() => { dialog.textContent = "Загрузка…"; }, 150);
    try {
        const response = await fetch(field.dataset.url, {signal: controller.signal});
        if (!response.ok) throw new Error();
        const html = await response.text();
        if (dialog.open) render(html);
    } catch {
        if (!dialog.open) return;
        dialog.close();
        alert("Не удалось загрузить форму. Повторите попытку.");
    } finally {
        clearTimeout(loading);
    }
}

async function loadDetail(detail) {
    try {
        const response = await fetch(location.pathname + "?fragment=1");
        if (!response.ok) throw new Error();
        detail.innerHTML = await response.text();
        if (detail.querySelector(".relation")) setupRelations(detail);
    } catch {
        detail.textContent = "Не удалось загрузить запись. Обновите страницу.";
    }
}

const detail = document.querySelector("#detail");
if (detail) loadDetail(detail);
else setupRelations(document);
