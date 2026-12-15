let dialogNumber = 0;

function setupRelations(root) {
    for (const button of root.querySelectorAll(".add-related")) {
        const select = button.previousElementSibling;
        const add = new Option("+ Добавить запись…", "");
        select.add(add, 1);
        let previous = select.value;
        const pages = button.parentElement.nextElementSibling;
        const refresh = setupPager(pages, options => {
            const current = select.selectedOptions[0];
            const items = options.map(([code, label]) => new Option(label, code));
            if (previous && !items.some(item => item.value === previous)) {
                items.unshift(current);
            }
            select.replaceChildren(select.options[0], add, ...items);
            select.value = previous;
        });
        select.addEventListener("change", () => {
            if (select.selectedOptions[0] === add) {
                select.value = previous;
                button.click();
            } else {
                previous = select.value;
            }
        });
        button.addEventListener("click", () => openRelated(button, select, refresh));
    }
}

async function openRelated(button, select, refresh) {
    const dialog = document.createElement("dialog");
    const prefix = "related-" + (++dialogNumber) + "-";
    dialog.setAttribute("aria-label", button.title);
    dialog.textContent = "Загрузка…";
    document.body.append(dialog);
    dialog.addEventListener("close", () => dialog.remove());
    dialog.showModal();

    async function render(response) {
        if (response.status !== 200 && response.status !== 422) throw new Error();
        dialog.innerHTML = await response.text();
        dialog.scrollTop = 0;
        for (const label of dialog.querySelectorAll("label[for]")) {
            const field = dialog.querySelector("#" + label.htmlFor);
            field.id = label.htmlFor = prefix + label.htmlFor;
        }
        setupRelations(dialog);
        dialog.querySelector(".cancel").onclick = () => dialog.close();
        const form = dialog.querySelector("form");
        form.onsubmit = save;
        form.querySelector("input:not([type=hidden]), select, textarea")?.focus();
    }

    async function save(event) {
        event.preventDefault();
        const form = event.currentTarget;
        const body = new FormData(form);
        form.inert = true;
        dialog.oncancel = e => e.preventDefault();
        try {
            const response = await fetch(button.dataset.url, {method: "POST", body});
            if (response.status === 422) {
                await render(response);
                return;
            }
            if (response.status !== 201) throw new Error();
            const {code, label} = await response.json();
            select.add(new Option(label, code, false, true));
            select.dispatchEvent(new Event("change", {bubbles: true}));
            refresh();
            dialog.close();
            select.focus();
        } catch {
            alert("Не удалось подтвердить сохранение. Проверьте связанную таблицу перед повторной попыткой.");
        } finally {
            form.inert = false;
            dialog.oncancel = null;
        }
    }

    try {
        await render(await fetch(button.dataset.url));
    } catch {
        dialog.close();
        alert("Не удалось загрузить форму. Повторите попытку.");
    }
}

async function loadDetail(detail) {
    try {
        const response = await fetch(location.pathname + "?fragment=1");
        if (!response.ok) throw new Error();
        detail.innerHTML = await response.text();
        setupRelations(detail);
    } catch {
        detail.textContent = "Не удалось загрузить запись. Обновите страницу.";
    }
}

const detail = document.querySelector("#detail");
if (detail) loadDetail(detail);
else setupRelations(document);
