const tree = document.querySelector("#enterprise-tree");
const count = document.querySelector("#enterprise-count");
const sortButton = document.querySelector("#sort-enterprises");
const showAll = document.querySelector("#show-all");
const search = document.querySelector(".enterprise-filters input[type=search]");
const message = document.querySelector(".enterprise-list [role=status]");
const more = document.querySelector("#load-more");
const house = document.querySelector("#house");
const placeholder = document.querySelector("#choose-house");
const tabList = house.querySelector(".house-tabs");
const tabs = [...tabList.querySelectorAll('[role="tab"]')];
const title = house.querySelector(".house-title");
const generalPanel = document.querySelector("#panel-general");
const generalInfo = document.querySelector("#general-info");
const generalStatus = document.querySelector("#general-status");
const auxiliaryInfo = document.querySelector("#auxiliary-info");
const auxiliaryStatus = document.querySelector("#auxiliary-status");
const unitsPanel = document.querySelector("#panel-units");
const unitsInfo = document.querySelector("#units-info");
const unitsBottom = document.querySelector("#units-bottom");
const unitsStatus = document.querySelector("#units-status");
const addUnit = document.querySelector("#add-unit");
const houseSections = ["equipment", "heat-network"].map(key => {
    const panel = document.getElementById("panel-" + key);
    const tab = document.getElementById("tab-" + key);
    const info = document.getElementById(key + "-info");
    const tables = document.getElementById(key + "-tables");
    const hint = document.getElementById(key + "-hint");
    const loader = tableLoader(info, document.getElementById(key + "-status"), () => {
        setupTableRows(info, tables);
        setTableEditing(tables, false);
        for (const button of tables.querySelectorAll(".unit-tools button")) button.disabled = false;
        info.hidden = true;
        tables.hidden = false;
    });
    return {panel, tab, info, tables, hint, loader};
});
const [equipmentSection, heatNetworkSection] = houseSections;
const actions = document.querySelector(".house-actions");
const addHouse = document.querySelector("#add-house");
const deleteHouse = document.querySelector("#delete-house");
const saveHouse = document.querySelector("#save-house");
const refreshHouse = document.querySelector("#refresh-house");
const actionStatus = document.querySelector("#action-status");

let generalRequest;
let unitsUrl;
let houseTab = tabs[0];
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

function reflectChanges() {
    const changed = deletions.length || house.querySelector(".unit-dirty");
    dirty = deletingHouse || !!changed || !!house.querySelector(".house-editor.has-changes");
    unitsHint.textContent = changed ? "Есть несохранённые изменения" : "";
    for (const {hint} of houseSections) hint.textContent = unitsHint.textContent;
    notifyAction();
}

function houseValue(field) {
    if (field.type === "checkbox") return field.indeterminate ? "" : field.checked ? "Да" : "Нет";
    if (field.type === "select-one") return field.selectedOptions[0].textContent;
    if (field.type === "hidden") return field.nextElementSibling.querySelector("span").textContent;
    return field.readOnly ? field.defaultValue : field.value.trim();
}

function houseChanges(section, creating = false) {
    const changes = [];
    for (const field of section.querySelectorAll(".house-fields [name]")) {
        if (field.readOnly) continue;
        const original = creating ? "" : field.dataset.original;
        const value = cellValue(field);
        if (value === original) continue;
        const [before, after] = previewValues(field, original, value);
        if (before !== after) changes.push({field, before, after});
    }
    return changes;
}

function setHouseEditing(section, editing) {
    const fields = section.querySelector("fieldset");
    if (fields.querySelector(".choice-popup")) closeChoices?.(false);
    fields.disabled = !editing;
    section.querySelector(".edit-mode").setAttribute("aria-pressed", editing);
    if (!editing) {
        for (const field of fields.querySelectorAll("[name]")) {
            const container = field.closest(".house-field, label");
            container.querySelector(".house-value").textContent = houseValue(field) || "—";
        }
    }
}

function setupHouseEditor(section) {
    const fields = section.querySelector("fieldset");
    setupRecordFields(fields);
    const toggle = section.querySelector(".edit-mode");
    toggle.disabled = false;
    toggle.onclick = () => setHouseEditing(section, fields.disabled);
    setHouseEditing(section, !fields.disabled);
    function update(field) {
        if (field.name === "is_mini_chp") field.form.elements.electricity_output.readOnly = !field.checked;
        if (field.type === "hidden") formatRelation(field);
        field.removeAttribute("aria-invalid");
        const changed = houseChanges(section).length > 0;
        section.classList.toggle("has-changes", changed);
        section.querySelector("[role=status]").textContent = changed ? "Есть несохранённые изменения" : "";
        reflectChanges();
    }
    fields.oninput = event => {
        if (event.target.name) update(event.target);
    };
    fields.onchange = event => {
        if (event.target.type === "hidden") update(event.target);
    };
}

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
    for (const {tables} of houseSections) tables.inert = true;
    unitsInfo.inert = unitsBottom.inert = editUnits.disabled = addUnit.disabled = true;
    generalInfo.replaceChildren();
    auxiliaryInfo.replaceChildren();
    auxiliaryInfo.parentElement.scrollTop = 0;
    generalPanel.scrollTop = 0;
    generalStatus.classList.add("sr-only");
    for (const status of [generalStatus, auxiliaryStatus]) {
        status.hidden = false;
        status.querySelector("p").textContent = "Загрузка сведений…";
        status.querySelector("button").hidden = true;
    }
    try {
        const layout = selectedKind === "enterprise" ? "enterprise" : "house";
        const html = await fetchWithSkeleton(url, {target: generalInfo, layout, signal});
        if (signal.aborted) return;
        generalInfo.innerHTML = html;
        addHouse.disabled = false;
        const form = generalInfo.querySelector("form");
        for (const {tables} of houseSections) tables.inert = !form;
        unitsInfo.inert = !form;
        unitsBottom.inert = !form || split === 100;
        editUnits.disabled = addUnit.disabled = !form || !unitsInfo.querySelector("table");
        if (form) {
            const miniChp = form.elements.is_mini_chp;
            miniChp.indeterminate = miniChp.hasAttribute("data-unknown");
            const blocks = generalInfo.querySelector("#auxiliary-blocks");
            if (blocks) auxiliaryInfo.append(blocks.content);
            for (const section of house.querySelectorAll(".house-editor")) setupHouseEditor(section);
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
        }
        generalStatus.hidden = auxiliaryStatus.hidden = true;
    } catch (error) {
        if (signal.aborted) return;
        generalStatus.classList.remove("sr-only");
        for (const status of [generalStatus, auxiliaryStatus]) {
            status.querySelector("p").textContent = "Не удалось загрузить сведения об объекте";
            const retry = status.querySelector("button");
            retry.hidden = false;
            retry.onclick = () => loadGeneral(url);
        }
    }
}

function resetTables() {
    unitLoader.reset();
    if (house.querySelector(".choice-popup")) closeChoices?.(false);
    resetUnitDetails();
    for (const {loader, tables, info, hint} of houseSections) {
        loader.reset();
        for (const body of tables.querySelectorAll("tbody")) body.remove();
        for (const panel of tables.querySelectorAll(".unit-details")) panel.scrollTo(0, 0);
        tables.hidden = true;
        info.hidden = false;
        setTableEditing(tables, false);
        hint.textContent = "";
    }
    unitsHint.textContent = "";
    editUnits.disabled = addUnit.disabled = true;
    setTableEditing(unitsTop, false);
    unitsInfo.scrollTo(0, 0);
}

function tableLoader(target, status, setup) {
    let controller, loading;
    async function fetchTable(url, signal) {
        status.hidden = true;
        try {
            const html = await fetchWithSkeleton(url, {target, layout: "table", signal});
            if (signal.aborted) return;
            target.innerHTML = html;
            setup();
        } catch (error) {
            if (signal.aborted) return;
            controller = null;
            status.hidden = false;
        }
    }
    status.querySelector("button").onclick = loadActiveTable;
    return {
        load(url) {
            if (!url) return;
            if (!controller) {
                controller = new AbortController();
                loading = fetchTable(url, controller.signal);
            }
            return loading;
        },
        reset() {
            controller?.abort();
            controller = null;
            target.replaceChildren();
            status.hidden = true;
        }
    };
}
const unitLoader = tableLoader(unitsInfo, unitsStatus, () => {
    setupUnitTable();
    editUnits.disabled = addUnit.disabled = unitsInfo.inert;
});

function loadActiveTable() {
    if (!unitsPanel.hidden) return unitLoader.load(unitsUrl);
    const active = houseSections.find(({panel}) => !panel.hidden);
    if (active) return active.loader.load(active.url);
}

function activateTab(group, selected) {
    for (const tab of group) {
        const active = tab === selected;
        tab.setAttribute("aria-selected", active);
        tab.tabIndex = active ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
    }
}

function selectTab(selected) {
    if (selectedKind === "house") houseTab = selected;
    activateTab(tabs, selected);
    addHouse.hidden = selectedKind !== "enterprise" && selectedKind !== "house";
    deleteHouse.hidden = selectedKind !== "house";
    return loadActiveTable();
}

function setupTabs(group, select) {
    group.forEach((tab, index) => {
        tab.onclick = () => select(tab);
        tab.onkeydown = event => {
            const target = {
                ArrowLeft: group.at(index - 1),
                ArrowRight: group[(index + 1) % group.length],
                Home: group[0],
                End: group.at(-1)
            }[event.key];
            if (!target) return;
            event.preventDefault();
            select(target);
            target.focus();
        };
    });
}
setupTabs(tabs, selectTab);

function highlightObject(button) {
    tree.querySelector("[aria-current]")?.removeAttribute("aria-current");
    button?.setAttribute("aria-current", "true");
}

function showObject(url, kind, {withoutHouses = false, units, equipment, heatNetwork} = {}) {
    resetDrafts();
    resetTables();
    unitsUrl = units;
    equipmentSection.url = equipment;
    heatNetworkSection.url = heatNetwork;
    selectedUrl = url;
    selectedKind = kind;
    selectedWithoutHouses = withoutHouses;
    dirty = false;
    notifyAction();
    placeholder.hidden = !!url;
    house.hidden = !url;
    const isHouse = kind === "house";
    selectTab(isHouse ? houseTab : tabs[0]);
    if (!url) {
        generalRequest?.abort();
        generalInfo.replaceChildren();
        auxiliaryInfo.replaceChildren();
        return;
    }
    title.hidden = tabList.hidden = !isHouse;
    generalPanel.setAttribute("role", isHouse ? "tabpanel" : "region");
    generalPanel.setAttribute("aria-labelledby", isHouse ? "tab-general" : "enterprise-heading");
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
            units: button.dataset.units, equipment: button.dataset.equipment, heatNetwork: button.dataset.heatNetwork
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
    resetDrafts();
    dirty = false;
    notifyAction();
    loadTree(false, true);
    if (selectedUrl) loadGeneral(selectedUrl);
    resetTables();
    loadActiveTable();
}

refreshHouse.onclick = () => {
    const form = generalInfo.querySelector("form");
    if (dirty && form) confirmHouseAction("refresh", form, refreshData);
    else refreshData();
};

const previewTable = document.querySelector("#save-preview table");
const houseLabels = JSON.parse(previewTable.dataset.labels);

function previewGroup(title, changes) {
    const group = previewTable.createTBody();
    const heading = document.createElement("th");
    heading.scope = "rowgroup";
    heading.colSpan = 3;
    heading.textContent = title;
    group.insertRow().append(heading);
    for (const [label, before, after] of changes) {
        const row = group.insertRow();
        for (const value of [label, before, after]) row.insertCell().textContent = value || "—";
    }
}

function prepareSave(form) {
    for (const group of [...previewTable.tBodies]) group.remove();
    const data = new FormData(form);
    appendDeletions(data);
    const removed = deletions.map(({label}) => ["Удаление", label, "Будет удалено"]);
    if (deletingHouse) {
        data.set("delete_house", "1");
        removed.push(["Удаление", "Котельная № " + form.dataset.id, "Будет удалена"]);
    }
    if (removed.length) previewGroup("Удаляемые записи", removed);
    if (deletingHouse) return {data, changedRows: []};
    const creating = !form.dataset.id;
    let houseChanged = false;
    // A disabled fieldset is omitted from FormData. Submit the same draft in either mode.
    for (const name of Object.keys(houseLabels)) data.delete(name);
    for (const section of house.querySelectorAll(".house-editor")) {
        const changes = houseChanges(section, creating);
        if (!changes.length) continue;
        houseChanged = true;
        for (const {field} of changes) data.set(field.name, cellValue(field));
        previewGroup(creating ? "Новая котельная" : section.dataset.preview || "Общие сведения",
            changes.map(({field, before, after}) => [houseLabels[field.name], before, after]));
    }

    const changedRows = [...unitsInfo.querySelectorAll(".unit-dirty, .has-detail-changes")];
    let added = 0;
    for (const row of changedRows) {
        const brand = row.querySelector('[name="boiler_model_id"]');
        const title = row.dataset.unit ? "Котлоагрегат № " + row.dataset.unit + " · " + brand.dataset.originalLabel
            : "Новый котлоагрегат · " + (++added);
        const values = previewTableRow(row, title);
        values.details = changedDetails(row).map(detail => previewTableRow(detail, title));
        data.append("unit_changes", JSON.stringify(values));
    }
    const equipmentRows = [...house.querySelectorAll(".house-tables .unit-dirty")];
    for (const row of equipmentRows) {
        const title = equipmentSection.tables.contains(row) ? equipmentSection.tab.textContent.trim() : "";
        data.append("equipment_changes", JSON.stringify(previewTableRow(row, title)));
    }
    if (!houseChanged && !changedRows.length && !equipmentRows.length && !deletions.length) return null;
    catalogDrafts.append(data);
    return {data, changedRows, equipmentRows, tablesOnly: !houseChanged};
}

function showUnitError(row, name, detailIndex) {
    selectTab(document.querySelector("#tab-units"));
    selectUnit(row);
    if (detailIndex === undefined) {
        setTableEditing(unitsTop, true);
        revealUnitTable();
    } else {
        setTableEditing(unitsBottom, true);
        row = changedDetails(row)[detailIndex];
        selectDetailTab(document.getElementById("tab-" + row.dataset.kind));
        revealDetails();
    }
    return focusTableField(row, name);
}

function showEquipmentError(row, name) {
    const section = houseSections.find(({tables}) => tables.contains(row));
    selectTab(section.tab);
    if (section === equipmentSection) selectEquipmentTab(document.getElementById("tab-" + row.dataset.kind));
    setTableEditing(section.tables, true);
    return focusTableField(row, name);
}

function focusTableField(row, name) {
    const input = row.querySelector(`[name="${name}"]`);
    const control = input.type === "hidden" ? input.nextElementSibling : input;
    control.setAttribute("aria-invalid", "true");
    requestAnimationFrame(() => control.focus());
    return control.getAttribute("aria-label");
}

async function writeHouse(form, save) {
    if (writing) return;
    const checkingDeletion = !save;
    const {data, changedRows, equipmentRows = [], tablesOnly} = save || {data: new FormData(form), changedRows: []};
    if (checkingDeletion) appendDeletions(data);
    writing = true;
    actions.inert = true;
    document.querySelector(".facilities").inert = true;
    notifyAction(checkingDeletion ? "Проверка связанных записей…" : "Сохранение…");
    try {
        const response = await fetch(checkingDeletion ? form.dataset.delete : form.action, {method: "POST", body: data});
        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (result.references) {
                notifyAction();
                const dialog = document.querySelector("#blocked-house-dialog");
                dialog.querySelector("h2").textContent = result.message;
                dialog.querySelector("p").textContent = form.elements.namedItem("name").defaultValue + " · № " + form.dataset.id;
                dialog.querySelector(".blocked-records").innerHTML = result.references;
                dialog.showModal();
                return;
            }
            if (save && response.status === 409 && result.duplicate_confirmation) {
                notifyAction();
                const comparison = document.querySelector("#duplicate-comparison");
                comparison.innerHTML = result.comparison;
                confirmHouseAction("duplicate", form, () => {
                    data.set("duplicate_confirmation", result.duplicate_confirmation);
                    writeHouse(form, save);
                });
                comparison.scrollTop = 0;
                return;
            }
            const row = changedRows[result.unit_index];
            if (row) {
                showUnitError(row, result.field, result.detail_index);
            } else if (equipmentRows[result.equipment_index]) {
                showEquipmentError(equipmentRows[result.equipment_index], result.field);
            } else if (result.field) {
                const field = house.querySelector(`.house-fields [name="${result.field}"]`);
                selectTab(auxiliaryInfo.contains(field) ? document.querySelector("#tab-auxiliary") : tabs[0]);
                const section = field.closest(".house-editor");
                setHouseEditing(section, true);
                focusTableField(section, result.field);
            }
            const fallback = response.status === 404 ? "Запись не найдена. Обновите список."
                : response.status === 400 ? "Обновите страницу и повторите действие." : "Не удалось изменить запись.";
            notifyAction(result.message || fallback, true);
            return;
        }
        if (checkingDeletion && result.can_delete) {
            setHouseDeletion(true);
            dirty = true;
            notifyAction("Котельная отмечена на удаление. Нажмите «Сохранить», чтобы удалить её.");
            return;
        }
        if (!result.url) throw new Error();
        dirty = false;
        const selectedId = result.saved_unit_ids?.[changedRows.indexOf(selectedUnit)] ?? selectedUnit?.dataset.unit;
        if (tablesOnly) {
            for (const section of house.querySelectorAll(".house-editor")) setHouseEditing(section, false);
            notifyAction(result.message);
            await reloadSavedTables(selectedId);
            return;
        }
        if (deletingHouse) {
            if (!showAll.checked && !result.has_houses) showObject(null);
            else showObject(result.url, "enterprise", {withoutHouses: !result.has_houses});
        } else {
            title.querySelector("h2").textContent = result.name;
            title.querySelector("p").textContent = generalInfo.querySelector(".enterprise-info dd").textContent;
            showObject(result.url, "house", {
                units: result.units_url, equipment: result.equipment_url, heatNetwork: result.heat_network_url
            });
            preferredUnitId = selectedId;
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

function validateDetailRow(row, showError) {
    if (row.dataset.kind === "heat_network_segments" &&
        ![...row.querySelectorAll(cellSelector)].some(field => field.value.trim())) {
        showError("number");
        notifyAction("Заполните хотя бы одно поле участка теплотрассы.", true);
        return false;
    }
    for (const field of row.querySelectorAll("input[name]")) {
        let error;
        if (field.type === "hidden" && !field.value && field.nextElementSibling.hasAttribute("data-required")) {
            error = "выберите запись из списка";
        } else if (field.type === "date" && field.validity.badInput) {
            error = "проверьте дату";
        } else if (field.required && !field.value.trim()) {
            error = "заполните поле";
        }
        if (error) {
            notifyAction(showError(field.name) + " — " + error + ".", true);
            return false;
        }
    }
    return true;
}

saveHouse.onclick = () => {
    const form = generalInfo.querySelector("form");
    if (!form) {
        notifyAction("Для сохранения выберите котельную или добавьте новую.");
        return;
    }
    if (deletingHouse) {
        const save = prepareSave(form);
        confirmHouseAction("save", form, () => writeHouse(form, save));
        previewTable.parentElement.scrollTop = 0;
        return;
    }
    // Validate the draft even when the fields are disabled for viewing.
    const fields = form.querySelector("fieldset");
    const viewing = fields.disabled;
    fields.disabled = false;
    if (!form.checkValidity()) {
        selectTab(tabs[0]);
        setHouseEditing(form, true);
        form.reportValidity();
        return;
    }
    fields.disabled = viewing;
    const missing = unitsInfo.querySelector('.relation input[value=""] + [data-required]');
    if (missing) {
        showUnitError(missing.closest("[data-unit]"), missing.previousElementSibling.name);
        notifyAction("Выберите марку и тип для каждого котлоагрегата.", true);
        return;
    }
    for (const row of unitsInfo.querySelectorAll(".has-detail-changes")) {
        for (const [index, detail] of changedDetails(row).entries()) {
            if (!validateDetailRow(detail, name => showUnitError(row, name, index))) return;
        }
    }
    for (const row of house.querySelectorAll(".house-tables .unit-dirty")) {
        if (!validateDetailRow(row, name => showEquipmentError(row, name))) return;
    }
    const save = prepareSave(form);
    if (!save) {
        dirty = false;
        notifyAction("Нет изменений для сохранения.");
        return;
    }
    confirmHouseAction("save", form, () => writeHouse(form, save));
    previewTable.parentElement.scrollTop = 0;
};

deleteHouse.onclick = () => {
    const form = generalInfo.querySelector("form[data-delete]");
    if (!form || writing) return;
    confirmHouseAction("delete", form, () => writeHouse(form));
};
