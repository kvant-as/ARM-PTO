const today = document.querySelector(".today time");
const now = new Date();
today.dateTime = now.toLocaleDateString("sv-SE");
today.textContent = now.toLocaleDateString("ru-RU", {
    weekday: "long", day: "numeric", month: "long", year: "numeric"
});

const catalog = document.querySelector("#catalog");
const body = catalog.querySelector("tbody");
const rows = Array.from(body.rows);
const search = catalog.querySelector("input");
const empty = catalog.querySelector(".empty");
const chip = catalog.querySelector(".filter-chip");
const sections = document.querySelectorAll("[data-section]");
const views = catalog.querySelectorAll("[data-view]");
const sorts = catalog.querySelectorAll("[data-sort]");
const collator = new Intl.Collator("ru", {numeric: true});
let favorites = new Set(preferences.list("pto.favorites"));
let view = "all";
let group = "";
let sort = "";
let direction = 1;

function updateCatalog() {
    const query = search.value.trim().toLocaleLowerCase("ru");
    const recent = preferences.list("pto.recent");
    let visible = 0;
    for (const row of rows) {
        const data = row.dataset;
        const starred = favorites.has(data.table);
        const button = row.querySelector(".favorite");
        button.setAttribute("aria-pressed", starred);
        button.title = starred ? "Убрать из избранного" : "Добавить в избранное";
        row.hidden = (group && data.group !== group)
            || (view === "favorites" && !starred)
            || (view === "recent" && !recent.includes(data.table))
            || !data.label.toLocaleLowerCase("ru").includes(query);
        if (!row.hidden) visible++;
    }
    const ordered = [...rows];
    if (sort) {
        ordered.sort((a, b) => direction * collator.compare(a.dataset[sort], b.dataset[sort]));
    } else if (view === "recent") {
        ordered.sort((a, b) => recent.indexOf(a.dataset.table) - recent.indexOf(b.dataset.table));
    }
    if (ordered.some((row, i) => row !== body.rows[i])) body.append(...ordered);
    empty.hidden = visible > 0;
    empty.textContent = query || group ? "Ничего не найдено."
        : view === "favorites" ? "Нажмите звезду рядом с таблицей, чтобы добавить её в избранное."
        : "Здесь появятся последние открытые таблицы.";
    chip.hidden = !group;
    sections.forEach(card => {
        const selected = card.dataset.section === group;
        card.setAttribute("aria-pressed", selected);
        if (selected) chip.querySelector("span").textContent = card.querySelector("strong").textContent;
    });
    views.forEach(button => button.setAttribute("aria-pressed", button.dataset.view === view));
    sorts.forEach(button => {
        if (button.dataset.sort === sort) {
            button.parentElement.setAttribute("aria-sort", direction === 1 ? "ascending" : "descending");
        } else {
            button.parentElement.removeAttribute("aria-sort");
        }
    });
}

for (const card of sections) {
    card.onclick = () => {
        group = group === card.dataset.section ? "" : card.dataset.section;
        view = "all";
        search.value = "";
        updateCatalog();
        if (catalog.getBoundingClientRect().top > innerHeight / 2) {
            catalog.scrollIntoView({block: "start"});
        }
    };
}
chip.onclick = () => {
    group = "";
    updateCatalog();
    search.focus({preventScroll: true});
};
views.forEach(button => button.onclick = () => {
    view = button.dataset.view;
    group = sort = "";
    updateCatalog();
});
sorts.forEach(button => button.onclick = () => {
    direction = sort === button.dataset.sort ? -direction : 1;
    sort = button.dataset.sort;
    updateCatalog();
});
body.addEventListener("click", event => {
    const star = event.target.closest(".favorite");
    if (!star) return;
    const name = star.closest("tr").dataset.table;
    if (favorites.has(name)) favorites.delete(name);
    else favorites.add(name);
    preferences.save("pto.favorites", JSON.stringify([...favorites]));
    updateCatalog();
});
search.oninput = updateCatalog;
if (/Mac|iPhone|iPad/.test(navigator.platform)) catalog.querySelector("kbd").textContent = "⌘ K";
document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.code === "KeyK") {
        event.preventDefault();
        search.focus();
        search.select();
    }
});
window.addEventListener("pageshow", event => {
    if (event.persisted) {
        favorites = new Set(preferences.list("pto.favorites"));
        updateCatalog();
    }
});
updateCatalog();
