const tree = document.querySelector("#enterprise-tree");
const count = document.querySelector("#enterprise-count");
const sortButton = document.querySelector("#sort-enterprises");
const showAll = document.querySelector("#show-all");
const search = document.querySelector(".enterprise-filters input[type=search]");
const message = document.querySelector(".enterprise-list [role=status]");
const more = document.querySelector("#load-more");
const house = document.querySelector("#house");
const placeholder = document.querySelector("#choose-house");
const tabs = [...house.querySelectorAll('[role="tab"]')];
const tabList = house.querySelector(".house-tabs");
const title = house.querySelector(".house-title");
const generalPanel = document.querySelector("#panel-general");
const generalInfo = document.querySelector("#general-info");
const generalStatus = document.querySelector("#general-status");
const retry = generalStatus.querySelector("button");
const unitsPanel = document.querySelector("#panel-units");
const unitsInfo = document.querySelector("#units-info");
const unitsStatus = document.querySelector("#units-status");
const actions = document.querySelector(".house-actions");
const addHouse = document.querySelector("#add-house");
const deleteHouse = document.querySelector("#delete-house");
const saveHouse = document.querySelector("#save-house");
const refreshHouse = document.querySelector("#refresh-house");
const actionStatus = document.querySelector("#action-status");

let generalRequest;
let unitsRequest;
let unitsUrl;
let selectedUrl;
let selectedKind;
let selectedWithoutHouses = false;
let dirty = false;
let writing = false;

function notifyAction(text = "", error = false) {
    actionStatus.textContent = text;
    actionStatus.classList.toggle("error", error);
    actionStatus.hidden = !text;
}

function confirmDiscard(proceed) {
    if (!dirty) return proceed();
    confirmHouseAction("discard", generalInfo.querySelector("form"), proceed);
}

generalInfo.addEventListener("input", event => {
    dirty = true;
    event.target.removeAttribute("aria-invalid");
    notifyAction();
});
window.addEventListener("beforeunload", event => {
    if (dirty || writing) {
        event.preventDefault();
        event.returnValue = true;
    }
});

document.querySelector(".shell").addEventListener("click", event => {
    if (!dirty || writing || event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[href]");
    if (!link || link.hasAttribute("download") || (link.target && link.target !== "_self")) return;
    event.preventDefault();
    confirmHouseAction("leave", generalInfo.querySelector("form"), () => {
        // The user already confirmed this navigation. Avoid a second browser prompt.
        dirty = false;
        window.location.assign(link.href);
    });
});

async function loadGeneral(url) {
    generalRequest?.abort();
    generalRequest = new AbortController();
    const {signal} = generalRequest;
    addHouse.disabled = true;
    generalInfo.replaceChildren();
    generalPanel.scrollTop = 0;
    generalStatus.hidden = false;
    generalStatus.classList.add("sr-only");
    generalStatus.querySelector("p").textContent = "Загрузка сведений…";
    retry.hidden = true;
    try {
        const layout = selectedKind === "enterprise" ? "enterprise" : "house";
        const html = await fetchWithSkeleton(url, {target: generalInfo, layout, signal});
        if (signal.aborted) return;
        generalInfo.innerHTML = html;
        addHouse.disabled = false;
        const form = generalInfo.querySelector("form");
        if (form) {
            form.onsubmit = event => {
                event.preventDefault();
                saveHouse.click();
            };
            if (form.dataset.delete) {
                title.querySelector("h2").textContent = form.elements.namedItem("name").value;
                title.querySelector("p").textContent = generalInfo.querySelector(".enterprise-info dd").textContent;
            } else {
                form.elements.namedItem("name").focus();
            }
            const miniChp = form.elements.is_mini_chp;
            miniChp.indeterminate = miniChp.hasAttribute("data-unknown");
            miniChp.onchange = () => {
                form.elements.electricity_output.readOnly = !miniChp.checked;
            };
        }
        generalStatus.hidden = true;
    } catch (error) {
        if (signal.aborted) return;
        generalStatus.classList.remove("sr-only");
        generalStatus.querySelector("p").textContent = "Не удалось загрузить сведения об объекте";
        retry.hidden = false;
        retry.onclick = () => loadGeneral(url);
    }
}

function resetUnits() {
    unitsRequest?.abort();
    unitsRequest = null;
    unitsInfo.replaceChildren();
    unitsStatus.hidden = true;
    unitsPanel.scrollTo(0, 0);
}

async function loadUnits() {
    if (!unitsUrl || unitsPanel.hidden || unitsRequest || unitsInfo.childElementCount) return;
    unitsRequest = new AbortController();
    const {signal} = unitsRequest;
    unitsStatus.hidden = true;
    try {
        const html = await fetchWithSkeleton(unitsUrl, {target: unitsInfo, layout: "table", signal});
        if (!signal.aborted) unitsInfo.innerHTML = html;
    } catch (error) {
        if (!signal.aborted) unitsStatus.hidden = false;
    } finally {
        if (!signal.aborted) unitsRequest = null;
    }
}
unitsStatus.querySelector("button").onclick = loadUnits;

function selectTab(selected) {
    for (const tab of tabs) {
        const active = tab === selected;
        tab.setAttribute("aria-selected", active);
        tab.tabIndex = active ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
    }
    loadUnits();
}

tabs.forEach((tab, index) => {
    tab.onclick = () => selectTab(tab);
    tab.onkeydown = event => {
        const target = {
            ArrowLeft: tabs.at(index - 1),
            ArrowRight: tabs[(index + 1) % tabs.length],
            Home: tabs[0],
            End: tabs.at(-1)
        }[event.key];
        if (!target) return;
        event.preventDefault();
        selectTab(target);
        target.focus();
    };
});

function highlightObject(button) {
    tree.querySelector("[aria-current]")?.removeAttribute("aria-current");
    button?.setAttribute("aria-current", "true");
}

function showObject(url, kind, {withoutHouses = false, units} = {}) {
    resetUnits();
    unitsUrl = units;
    selectedUrl = url;
    selectedKind = kind;
    selectedWithoutHouses = withoutHouses;
    dirty = false;
    notifyAction();
    addHouse.hidden = kind !== "enterprise" && kind !== "house";
    deleteHouse.hidden = kind !== "house";
    placeholder.hidden = !!url;
    house.hidden = !url;
    if (!url) {
        generalRequest?.abort();
        generalInfo.replaceChildren();
        return;
    }
    const isHouse = kind === "house";
    title.hidden = tabList.hidden = !isHouse;
    generalPanel.setAttribute("role", isHouse ? "tabpanel" : "region");
    generalPanel.setAttribute("aria-labelledby", isHouse ? "tab-general" : "enterprise-heading");
    selectTab(tabs[0]);
    return loadGeneral(url);
}

tree.onclick = event => {
    const button = event.target.closest("[data-general]");
    if (!button) return;
    if (dirty && selectedUrl !== button.dataset.general) {
        event.preventDefault();
        confirmDiscard(() => {
            if (!button.isConnected) return;
            if (button.matches("summary")) {
                const details = button.closest("details");
                details.open = !details.open;
            }
            selectTreeObject(button);
        });
        return;
    }
    selectTreeObject(button);
};

function selectTreeObject(button) {
    const enterprise = button.closest("details");
    const isEnterprise = button.matches("summary");
    if (selectedUrl !== button.dataset.general) {
        if (!isEnterprise) {
            title.querySelector("p").textContent = enterprise.querySelector("summary span").textContent;
            title.querySelector("h2").textContent = button.querySelector("span").textContent;
        }
        showObject(button.dataset.general, isEnterprise ? "enterprise" : "house", {
            withoutHouses: isEnterprise && !enterprise.querySelector("[data-house]"),
            units: button.dataset.units
        });
    }
    highlightObject(button);
    if (document.body.clientWidth <= 760 && (!isEnterprise || selectedWithoutHouses)) {
        house.scrollIntoView({block: "nearest"});
    }
}

let pending;
let debounce;
async function loadTree(append = false, restore = false) {
    clearTimeout(debounce);
    pending?.abort();
    pending = new AbortController();
    const {signal} = pending;
    const offset = append ? tree.childElementCount : 0;
    const params = new URLSearchParams({q: search.value.trim(), all: showAll.checked ? 1 : 0, offset});
    if (sortButton.value) params.set("sort", sortButton.value);
    if (restore) params.set("limit", tree.childElementCount);
    more.disabled = true;
    message.hidden = true;
    tree.inert = !append;
    const scroll = restore ? tree.parentElement.scrollTop : 0;
    try {
        const {html, total} = await fetchWithSkeleton(tree.dataset.url + "?" + params, {
            target: tree, layout: append ? "more" : "tree", signal, format: "json"
        });
        if (signal.aborted) return;
        if (!append) {
            const expanded = restore ? [...tree.querySelectorAll("details[open]")].map(el => el.dataset.enterprise) : [];
            tree.innerHTML = html;
            for (const id of expanded) {
                const item = tree.querySelector(`[data-enterprise="${id}"]`);
                if (item) item.open = true;
            }
        } else {
            tree.insertAdjacentHTML("beforeend", html);
        }
        count.textContent = total;
        more.hidden = tree.childElementCount >= total;
        more.textContent = "Показать ещё";
        if (!total) {
            message.textContent = params.get("q") ? "Ничего не найдено"
                : showAll.checked ? "Нет предприятий" : "Нет предприятий с котельными";
            message.hidden = false;
        }
        if (selectedUrl) {
            const active = tree.querySelector(`[data-general="${CSS.escape(selectedUrl.split("?")[0])}"]`);
            if (active && !active.hasAttribute("aria-current")) {
                highlightObject(active);
                if (active.matches("[data-house]")) active.closest("details").open = true;
            }
        }
        if (!append) tree.parentElement.scrollTop = scroll;
    } catch (error) {
        if (signal.aborted) return;
        if (!append) {
            tree.replaceChildren();
            count.textContent = "";
        }
        message.textContent = "Не удалось загрузить предприятия";
        message.hidden = more.hidden = false;
        more.textContent = "Повторить";
    } finally {
        if (!signal.aborted) {
            tree.inert = false;
            more.disabled = false;
        }
    }
}

more.onclick = () => loadTree(true);
const enterpriseOrders = {
    "": {next: "asc", label: "", title: sortButton.title},
    asc: {next: "desc", label: "А–Я", title: "Предприятия от А до Я. Сортировать от Я до А"},
    desc: {next: "", label: "Я–А", title: "Предприятия от Я до А. Убрать сортировку"}
};
sortButton.onclick = () => {
    sortButton.value = enterpriseOrders[sortButton.value].next;
    const {label, title} = enterpriseOrders[sortButton.value];
    sortButton.querySelector("span").textContent = label;
    sortButton.title = title;
    sortButton.setAttribute("aria-label", title);
    tree.parentElement.scrollTop = 0;
    loadTree(false, true);
};
showAll.onchange = () => {
    if (!showAll.checked && selectedWithoutHouses) {
        showAll.checked = true;
        confirmDiscard(() => {
            showAll.checked = false;
            showObject(null);
            loadTree();
        });
        return;
    }
    loadTree();
};
search.oninput = () => {
    clearTimeout(debounce);
    pending?.abort();
    more.disabled = true;
    debounce = setTimeout(loadTree, 200);
};

addHouse.onclick = () => {
    const url = generalInfo.querySelector("[data-new-house]")?.dataset.newHouse;
    if (!url) return;
    confirmDiscard(() => {
        const parent = tree.querySelector(`summary[data-general="${CSS.escape(url.split("?")[0])}"]`);
        highlightObject(parent);
        showObject(url, "new", {withoutHouses: selectedWithoutHouses});
    });
};

function confirmHouseAction(action, form, onConfirm) {
    const dialog = document.querySelector(`#${action}-house-dialog`);
    const name = form.elements.namedItem("name");
    dialog.querySelector(`#${action}-name`).textContent = form.dataset.id
        ? name.defaultValue : name.value.trim() || "Новая котельная";
    const code = dialog.querySelector(`#${action}-code`);
    code.parentElement.hidden = !form.dataset.id;
    code.textContent = form.dataset.id || "";
    dialog.querySelector(`#${action}-enterprise`).textContent = generalInfo.querySelector(".enterprise-info dd").textContent;
    dialog.querySelector('button[type="button"]').onclick = () => {
        dialog.close();
        if (form.isConnected) onConfirm();
    };
    dialog.showModal();
}

function refreshData() {
    dirty = false;
    notifyAction();
    loadTree(false, true);
    if (selectedUrl) loadGeneral(selectedUrl);
    resetUnits();
    loadUnits();
}

refreshHouse.onclick = () => {
    const form = generalInfo.querySelector("form");
    if (dirty && form) confirmHouseAction("refresh", form, refreshData);
    else refreshData();
};

async function writeHouse(form, deleting) {
    if (writing) return;
    const data = new FormData(form);
    const miniChp = form.elements.is_mini_chp;
    data.set("is_mini_chp", miniChp.indeterminate ? "" : miniChp.checked ? "1" : "0");
    if (!miniChp.checked) data.delete("electricity_output");
    // Keep untouched legacy strings, including the distinction between blank and null.
    if (form.dataset.delete) {
        for (const field of form.querySelectorAll("input:not([type]), textarea")) {
            if (field.value === field.defaultValue) data.delete(field.name);
        }
    }
    writing = true;
    actions.inert = true;
    document.querySelector(".facilities").inert = true;
    notifyAction(deleting ? "Удаление…" : "Сохранение…");
    try {
        const response = await fetch(deleting ? form.dataset.delete : form.action, {method: "POST", body: data});
        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
            const field = form.elements.namedItem(result.field);
            if (field) {
                selectTab(tabs[0]);
                field.setAttribute("aria-invalid", "true");
                requestAnimationFrame(() => field.focus());
            }
            const fallback = response.status === 404 ? "Запись не найдена. Обновите список."
                : response.status === 400 ? "Обновите страницу и повторите действие." : "Не удалось изменить запись.";
            notifyAction(result.message || fallback, true);
            return;
        }
        if (!result.url) throw new Error();
        dirty = false;
        if (deleting) {
            if (!showAll.checked && !result.has_houses) showObject(null);
            else showObject(result.url, "enterprise", {withoutHouses: !result.has_houses});
        } else {
            title.querySelector("h2").textContent = result.name;
            title.querySelector("p").textContent = generalInfo.querySelector(".enterprise-info dd").textContent;
            showObject(result.url, "house", {units: result.units_url});
        }
        notifyAction(result.message);
        loadTree(false, true);
    } catch (error) {
        notifyAction("Не удалось подтвердить результат. Обновите данные перед повтором.", true);
    } finally {
        writing = false;
        actions.inert = false;
        document.querySelector(".facilities").inert = false;
    }
}

saveHouse.onclick = () => {
    const form = generalInfo.querySelector("form");
    if (!form) {
        notifyAction("Для сохранения выберите котельную или добавьте новую.");
        return;
    }
    if (!form.checkValidity()) {
        selectTab(tabs[0]);
        form.reportValidity();
        return;
    }
    writeHouse(form, false);
};

deleteHouse.onclick = () => {
    const form = generalInfo.querySelector("form[data-delete]");
    if (!form || writing) return;
    confirmHouseAction("delete", form, () => writeHouse(form, true));
};
