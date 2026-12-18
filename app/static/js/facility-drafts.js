// Drafts belong to the currently loaded house and live only in this page.
const deletions = [];
const undoHouseDelete = document.querySelector("#undo-house-delete");
let deletingHouse = false;

function setHouseDeletion(marked) {
    deletingHouse = marked;
    house.inert = marked;
    undoHouseDelete.hidden = !marked;
    deleteHouse.hidden = marked || selectedKind !== "house";
    addHouse.disabled = marked;
}

undoHouseDelete.onclick = () => {
    setHouseDeletion(false);
    reflectUnitChanges();
};

function resetDrafts() {
    deletions.length = 0;
    catalogDrafts.entries.clear();
    setHouseDeletion(false);
}

function appendDeletions(data) {
    for (const {deletion} of deletions) data.append("deletion", JSON.stringify(deletion));
}

function stageRowDeletion(url, button, removeRow) {
    openEditor(url, button, result => {
        deletions.push(result);
        removeRow();
        notifyAction("Строка отмечена на удаление. Нажмите «Сохранить», чтобы применить изменения.");
    }, form => {
        form.addEventListener("formdata", event => appendDeletions(event.formData));
    });
}

catalogDrafts = {
    entries: new Map(),

    setup(field, form, done) {
        form.onsubmit = event => {
            event.preventDefault();
            const data = new FormData(form);
            const file = data.get("content");
            data.delete("content");
            data.delete("csrf_token");
            const values = Object.fromEntries(data);
            const code = "draft-" + (this.entries.size + 1);
            const name = values.name || values.brand || file?.name || field.dataset.title;
            const label = ["Черновик", name, values.power].filter(Boolean).join(" · ");
            this.entries.set(code, {values, file, label, title: field.dataset.title, source: field.dataset.options});
            done({code, label});
        };
    },

    options(field, query) {
        const normalize = value => value.toLowerCase().replaceAll("ё", "е");
        return [...this.entries].filter(([, entry]) => entry.source === field.dataset.options &&
            normalize(entry.label).includes(normalize(query))).map(([code, entry]) => [code, entry.label]);
    },

    append(data) {
        const fields = [];
        const include = code => {
            const entry = this.entries.get(code);
            if (!entry || data.has(code)) return;
            data.set(code, JSON.stringify(entry.values));
            if (entry.file) data.append(code, entry.file);
            fields.push([entry.title, "", entry.label]);
            for (const [name, value] of Object.entries(entry.values)) {
                if (name.endsWith("_id")) include(value);
            }
        };
        for (const input of unitsPanel.querySelectorAll('.relation input[type=hidden]')) include(input.value);
        if (fields.length) previewGroup("Новые записи справочников", fields);
    }
};
