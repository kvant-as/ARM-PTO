const unitsHint = document.querySelector("#units-hint");
const equipmentHint = document.querySelector("#equipment-hint");
const unitsTop = document.querySelector("#units-top");
const editUnits = unitsTop.querySelector(".edit-mode");
const editDetails = unitsBottom.querySelector(".edit-mode");
const detailTabs = [...unitsBottom.querySelectorAll('[role="tab"]')];
const detailButtons = unitsBottom.querySelectorAll("[data-add-detail]");
const detailPanels = unitsBottom.querySelectorAll(".unit-details");
const equipmentTabs = [...equipmentTables.querySelectorAll('[role="tab"]')];
const equipmentButtons = equipmentTables.querySelectorAll("[data-add-detail]");
const cellSelector = "input[name], select[name]";
let selectedUnit;
let preferredUnitId;
let nextDraft = 0;

function setTableEditing(section, editing) {
    if (section.querySelector(".choice-popup")) closeChoices?.(false);
    section.classList.toggle("editing", editing);
    section.querySelector(".edit-mode").setAttribute("aria-pressed", editing);
    // Keep selection and document links usable in view mode.
    for (const control of section.querySelectorAll(".choice-trigger, td > input[name], td > select, .unit-actions button")) {
        control.disabled = !editing;
    }
    if (!editing) {
        for (const display of section.querySelectorAll(".date-display")) {
            const field = display.previousElementSibling;
            display.textContent = field.value ? field.value.split("-").reverse().join(".") : "—";
            display.title = field.title;
        }
    }
}

for (const section of [unitsTop, unitsBottom, equipmentTables]) {
    section.querySelector(".edit-mode").onclick = () => setTableEditing(section, !section.classList.contains("editing"));
}

function selectDetailTab(tab) {
    activateTab(detailTabs, tab);
    for (const button of detailButtons) button.hidden = tab.id !== "tab-" + button.dataset.addDetail;
}
setupTabs(detailTabs, selectDetailTab);

function selectEquipmentTab(tab) {
    activateTab(equipmentTabs, tab);
    for (const button of equipmentButtons) button.hidden = tab.id !== "tab-" + button.dataset.addDetail;
}
setupTabs(equipmentTabs, selectEquipmentTab);

// Keep unsaved changes when following a blocked deletion.
const referenceTabs = {
    boiler_fuels: "fuels", boiler_performance_tests: "tests", boiler_flushes: "flushes"
};
document.addEventListener("click", async event => {
    const link = event.target.closest(".delete-references a[data-reference]");
    if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const {reference, key} = link.dataset;
    const kind = referenceTabs[reference];
    const equipment = reference === "pumps" || reference === "meters";
    if (!equipment && !kind && reference !== "boiler_units") return;
    const dialog = link.closest("dialog");
    const owner = kind ? link.closest(".delete-references").dataset.parent : key;
    event.preventDefault();
    await selectTab(document.querySelector(equipment ? "#tab-equipment" : "#tab-units"));
    if (!dialog.open || !link.isConnected) return;
    const unit = unitsInfo.querySelector(`[data-unit="${owner}"]`);
    const row = equipment ? equipmentTables.querySelector(`[data-kind="${reference}"][data-detail="${key}"]`)
        : kind ? unitsBottom.querySelector(`tbody[data-owner="${owner}"] [data-kind="${kind}"][data-detail="${key}"]`) : unit;
    if ((!equipment && !unit) || !row) {
        // A record added in another session may not be in the local draft.
        link.removeAttribute("data-reference");
        link.querySelector("span").textContent = "Нет в текущей таблице. Открыть в администрировании";
        return;
    }
    dialog.addEventListener("close", () => {
        if (!equipment) selectUnit(unit);
        if (equipment) {
            selectEquipmentTab(document.getElementById("tab-" + reference));
        } else if (kind) {
            selectDetailTab(document.getElementById("tab-" + kind));
            revealDetails();
        } else {
            revealUnitTable();
        }
        row.tabIndex = -1;
        row.focus({preventScroll: true});
        row.scrollIntoView({block: "center", inline: "nearest"});
    }, {once: true});
    dialog.close();
});

function resetUnitDetails() {
    preferredUnitId = null;
    for (const body of unitsBottom.querySelectorAll("tbody")) body.remove();
    selectUnit(null);
}

function selectUnit(row) {
    if (row === selectedUnit) return;
    if (selectedUnit) {
        selectedUnit.removeAttribute("aria-current");
        selectedUnit.querySelector("[type=radio]").checked = false;
    }
    selectedUnit = row;
    if (row) {
        row.setAttribute("aria-current", "true");
        row.querySelector("[type=radio]").checked = true;
    }
    for (const button of detailButtons) button.disabled = !row;
    editDetails.disabled = !row;
    if (!row) setTableEditing(unitsBottom, false);
    for (const panel of detailPanels) {
        for (const body of panel.querySelectorAll("tbody")) body.hidden = body.dataset.owner !== row?.dataset.owner;
        const empty = panel.querySelector(".empty");
        empty.textContent = row ? empty.dataset.empty : "Выберите котлоагрегат";
        panel.scrollTo(0, 0);
    }
}

for (const type of ["focusin", "click"]) {
    unitsInfo.addEventListener(type, event => {
        const row = event.target.closest("[data-unit]");
        if (row) selectUnit(row);
    });
}

function setupTableRows(source, panel) {
    for (const template of source.querySelectorAll("[data-records]")) {
        document.querySelector("#panel-" + template.dataset.records + " table").append(template.content);
    }
    setupRelations(panel);
    for (const input of panel.querySelectorAll(cellSelector)) {
        // Updating a hidden input also updates its defaultValue.
        input.dataset.original = cellValue(input);
        if (input.type === "hidden") input.dataset.originalLabel = input.nextElementSibling.querySelector("span").textContent;
    }
}

function setupEquipmentTables() {
    setupTableRows(equipmentInfo, equipmentTables);
    setTableEditing(equipmentTables, false);
    equipmentTables.querySelector(".edit-mode").disabled = false;
    for (const button of equipmentButtons) button.disabled = false;
}

function setupUnitTable() {
    setupTableRows(unitsInfo, unitsPanel);
    setTableEditing(unitsTop, false);
    setTableEditing(unitsBottom, false);
    const rows = [...unitsInfo.querySelectorAll("[data-unit]")];
    for (const row of rows) row.dataset.owner = row.dataset.unit;
    selectUnit(rows.find(row => row.dataset.unit === String(preferredUnitId)) || rows[0] || null);
}

async function reloadSavedTables(selectedId) {
    const url = unitsUrl;
    const panel = equipmentPanel.hidden ? unitsInfo : equipmentTables.querySelector(".unit-details:not([hidden])");
    const {scrollTop, scrollLeft} = panel;
    resetDrafts();
    resetTables();
    preferredUnitId = selectedId;
    await loadActiveTable();
    if (unitsUrl === url) {
        panel.scrollTo(scrollLeft, scrollTop);
        selectedUnit?.scrollIntoView({block: "nearest", inline: "nearest"});
    }
}

function cellValue(input) {
    return input.type === "checkbox" ? (input.checked ? "1" : "0") : input.value;
}

function reflectUnitChanges() {
    const changed = deletions.length || house.querySelector(".unit-dirty");
    dirty = deletingHouse || houseDirty || !!changed;
    unitsHint.textContent = equipmentHint.textContent = changed ? "Есть несохранённые изменения" : "";
    notifyAction();
}

function editCell(event) {
    const input = event.target;
    if (!input.matches(cellSelector)) return;
    if (input.type === "hidden") {
        const button = input.nextElementSibling;
        const label = button.querySelector("span");
        button.title = input.value ? label.textContent : "Выберите из списка";
        const parts = label.textContent.split(" · ");
        if (parts.length > 2 && ["boiler_model_id", "burner_id", "pump_model_id"].includes(input.name)) parts.pop();
        label.textContent = input.value ? parts.slice(1).join(" · ") || "№ " + input.value : "—";
        if (input.name === "document_id") {
            const link = input.closest("td").querySelector("[data-download]");
            link.hidden = !input.value || input.value.startsWith("draft-");
            if (!link.hidden) link.href = link.dataset.download.replace("/0/", "/" + input.value + "/");
            else link.removeAttribute("href");
        }
    }
    if (input.type === "date") input.removeAttribute("title");
    input.removeAttribute("aria-invalid");
    const row = input.closest("[data-unit], [data-detail]");
    row.classList.toggle("unit-dirty", !row.dataset.version ||
        [...row.querySelectorAll(cellSelector)].some(field => cellValue(field) !== field.dataset.original));
    if (unitsBottom.contains(row)) markDetailChanges();
    reflectUnitChanges();
}

for (const panel of [unitsPanel, equipmentTables]) {
    panel.addEventListener("input", editCell);
    panel.addEventListener("change", event => {
        if (event.target.type === "hidden") editCell(event);
    });
}

addUnit.onclick = () => {
    revealUnitTable();
    setTableEditing(unitsTop, true);
    const row = unitsInfo.querySelector("#new-unit-row").content.firstElementChild.cloneNode(true);
    row.dataset.owner = "new-" + (++nextDraft);
    unitsInfo.querySelector("tbody").append(row);
    setupRelations(row);
    reflectUnitChanges();
    unitsInfo.scrollLeft = 0;
    row.querySelector(".choice-trigger").focus();
};

unitsInfo.addEventListener("click", event => {
    const button = event.target.closest("[data-delete-unit]");
    if (!button) return;
    const row = button.closest("[data-unit]");
    function removeRow() {
        const next = row.nextElementSibling || row.previousElementSibling;
        for (const body of unitsBottom.querySelectorAll(`tbody[data-owner="${row.dataset.owner}"]`)) body.remove();
        row.remove();
        if (selectedUnit === row) selectUnit(next);
        reflectUnitChanges();
        addUnit.focus({preventScroll: true});
    }
    if (!row.dataset.unit) return removeRow();
    stageRowDeletion(button.dataset.deleteUnit, button, removeRow);
});

function changedDetails(row) {
    return [...unitsBottom.querySelectorAll(`tbody[data-owner="${row.dataset.owner}"] .unit-dirty`)];
}

function markDetailChanges() {
    selectedUnit.classList.toggle("has-detail-changes", changedDetails(selectedUnit).length > 0);
}

function previewTableRow(row, title) {
    const {unit, detail, kind, version} = row.dataset;
    const values = {id: unit ?? detail, kind, version};
    const fields = [];
    for (const input of row.querySelectorAll(cellSelector)) {
        const value = cellValue(input);
        const original = input.dataset.original ?? "";
        if (value === original) continue;
        const control = input.type === "hidden" ? input.nextElementSibling : input;
        values[input.name] = value;
        let before = original;
        let after = value.trim();
        if (input.type === "checkbox" || input.type === "select-one") {
            before = original ? (original === "1" ? "Да" : "Нет") : "";
            after = value ? (value === "1" ? "Да" : "Нет") : "";
        } else if (input.type === "date") {
            before = original.split("-").reverse().join(".");
            after = after.split("-").reverse().join(".");
        } else if (input.type === "hidden") {
            const label = (code, text) => !code ? "" : code.startsWith("draft-") ? text + " · Новая запись"
                : text === "№ " + code ? text : text + " · № " + code;
            before = label(original, input.dataset.originalLabel);
            after = label(value, control.querySelector("span").textContent);
        }
        fields.push([control.getAttribute("aria-label"), before, after]);
    }
    if (kind) title += " · " + row.closest("table").getAttribute("aria-label") + (detail ? " № " + detail : " · Новая запись");
    if (fields.length) previewGroup(title, fields);
    return values;
}

function revealDetails() {
    if (unitsBottom.querySelector(".unit-details:not([hidden])").clientHeight < 110) resizeUnits(40);
}

for (const button of [...detailButtons, ...equipmentButtons]) {
    button.onclick = () => {
        const section = button.closest("#units-bottom, #equipment-tables");
        if (section === unitsBottom) {
            if (!selectedUnit) return;
            revealDetails();
        }
        setTableEditing(section, true);
        const panel = document.getElementById("panel-" + button.dataset.addDetail);
        const table = panel.querySelector("table");
        const body = table.querySelector("tbody:not([hidden])") || table.createTBody();
        if (section === unitsBottom) body.dataset.owner = selectedUnit.dataset.owner;
        const row = panel.querySelector("template").content.firstElementChild.cloneNode(true);
        body.append(row);
        setupRelations(row);
        if (section === unitsBottom) markDetailChanges();
        reflectUnitChanges();
        panel.scrollLeft = 0;
        row.querySelector(".choice-trigger, input:not([type=hidden])").focus();
    };
}

function deleteDetailRow(event) {
    const button = event.target.closest("[data-delete-detail]");
    if (!button) return;
    const section = event.currentTarget;
    function removeRow() {
        button.closest("tr").remove();
        if (section === unitsBottom) markDetailChanges();
        reflectUnitChanges();
        section.querySelector("[data-add-detail]:not([hidden])").focus({preventScroll: true});
    }
    if (!button.dataset.deleteDetail) return removeRow();
    stageRowDeletion(button.dataset.deleteDetail, button, removeRow);
}
unitsBottom.addEventListener("click", deleteDetailRow);
equipmentTables.addEventListener("click", deleteDetailRow);

const divider = document.querySelector("#units-divider");
let split = Number(preferences.read("pto.units.split", "60"));

function resizeUnits(percent) {
    split = Number.isFinite(percent) ? Math.max(0, Math.min(100, Math.round(percent))) : 60;
    divider.setAttribute("aria-valuenow", split);
    unitsPanel.style.setProperty("--units-top", split + "fr");
    unitsPanel.style.setProperty("--units-bottom", (100 - split) + "fr");
    unitsTop.inert = split === 0;
    unitsBottom.inert = split === 100 || unitsInfo.inert;
}

function revealUnitTable() {
    if (unitsInfo.clientHeight < 185) resizeUnits(70);
}

resizeUnits(split);
divider.onpointerdown = event => {
    if (event.button !== 0 || !event.isPrimary) return;
    divider.setPointerCapture(event.pointerId);
};
divider.onpointermove = event => {
    if (!divider.hasPointerCapture(event.pointerId)) return;
    const bounds = unitsPanel.getBoundingClientRect();
    const height = divider.getBoundingClientRect().height;
    resizeUnits(100 * (event.clientY - bounds.top - height / 2) / (bounds.height - height));
};
divider.onlostpointercapture = () => preferences.save("pto.units.split", split);
divider.ondblclick = () => {
    resizeUnits(60);
    preferences.save("pto.units.split", split);
};
divider.onkeydown = event => {
    const next = {ArrowUp: split - 5, ArrowDown: split + 5, Home: 0, End: 100, Enter: 60}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    resizeUnits(next);
    preferences.save("pto.units.split", split);
};
