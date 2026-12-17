const unitsHint = document.querySelector("#units-hint");

function setupUnitTable() {
    setupRelations(unitsInfo);
    for (const input of unitsInfo.querySelectorAll("input[name]")) {
        // Updating a hidden input also updates its defaultValue.
        input.dataset.original = input.value;
        if (input.type === "hidden") input.dataset.originalLabel = input.nextElementSibling.querySelector("span").textContent;
    }
}

async function reloadSavedUnits(added) {
    const url = unitsUrl;
    const {scrollTop, scrollLeft} = unitsInfo;
    resetUnits();
    await loadUnits();
    if (unitsUrl === url) unitsInfo.scrollTo(scrollLeft, added ? unitsInfo.scrollHeight : scrollTop);
}

function unitChanges(row) {
    const values = {id: row.dataset.unit, version: row.dataset.version};
    for (const input of row.querySelectorAll("input[name]")) {
        if (input.value !== (input.dataset.original ?? "")) values[input.name] = input.value;
    }
    return values;
}

function reflectUnitChanges() {
    const changed = unitsInfo.querySelector(".unit-dirty");
    dirty = houseDirty || !!changed;
    unitsHint.textContent = changed ? "Есть несохранённые изменения" : "";
    notifyAction();
}

function editCell(event) {
    const input = event.target;
    if (!input.matches("input[name]")) return;
    const row = input.closest("[data-unit]");
    if (input.type === "hidden") {
        const button = input.nextElementSibling;
        const label = button.querySelector("span");
        button.title = input.value ? label.textContent : "Выберите из списка";
        const parts = label.textContent.split(" · ");
        if (input.name === "boiler_model_id" || input.name === "burner_id") parts.pop();
        label.textContent = input.value ? parts.slice(1).join(" · ") || "№ " + input.value : "—";
    }
    input.removeAttribute("aria-invalid");
    row.classList.toggle("unit-dirty", !row.dataset.unit ||
        [...row.querySelectorAll("input[name]")].some(field => field.value !== field.dataset.original));
    reflectUnitChanges();
}

unitsInfo.addEventListener("input", editCell);
unitsInfo.addEventListener("change", event => {
    if (event.target.type === "hidden") editCell(event);
});

addUnit.onclick = () => {
    revealUnitTable();
    const row = unitsInfo.querySelector("#new-unit-row").content.firstElementChild.cloneNode(true);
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
        row.remove();
        reflectUnitChanges();
        addUnit.focus({preventScroll: true});
    }
    if (!row.dataset.unit) return removeRow();
    openEditor(button.dataset.deleteUnit, button, result => {
        removeRow();
        notifyAction(result.message);
    });
});

const divider = document.querySelector("#units-divider");
const unitsTop = document.querySelector("#units-top");
let split = Number(preferences.read("pto.units.split", "60"));

function resizeUnits(percent) {
    split = Number.isFinite(percent) ? Math.max(0, Math.min(100, Math.round(percent))) : 60;
    divider.setAttribute("aria-valuenow", split);
    unitsPanel.style.setProperty("--units-top", split + "fr");
    unitsPanel.style.setProperty("--units-bottom", (100 - split) + "fr");
    unitsTop.inert = split === 0;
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
