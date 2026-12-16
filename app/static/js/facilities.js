const tree = document.querySelector("#enterprise-tree");
const count = document.querySelector("#enterprise-count");
const showAll = document.querySelector("#show-all");
const search = document.querySelector(".enterprise-filters input[type=search]");
const message = document.querySelector(".enterprise-list [role=status]");
const more = document.querySelector("#load-more");
const house = document.querySelector("#house");
const placeholder = document.querySelector("#choose-house");
const tabs = [...house.querySelectorAll('[role="tab"]')];

function selectTab(selected) {
    for (const tab of tabs) {
        const active = tab === selected;
        tab.setAttribute("aria-selected", active);
        tab.tabIndex = active ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
    }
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

function highlightHouse(button) {
    tree.querySelector("[aria-current]")?.removeAttribute("aria-current");
    button?.setAttribute("aria-current", "true");
}

tree.onclick = event => {
    const button = event.target.closest("[data-house]");
    if (!button) return;
    const enterprise = button.closest("details");
    highlightHouse(button);
    if (house.dataset.id !== button.dataset.house) selectTab(tabs[0]);
    house.dataset.id = button.dataset.house;
    house.querySelector("p").textContent = enterprise.querySelector("summary span").textContent;
    house.querySelector("h2").textContent = button.querySelector("span").textContent;
    placeholder.hidden = true;
    house.hidden = false;
    if (matchMedia("(max-width: 760px)").matches) house.scrollIntoView({block: "nearest"});
};

let pending;
let debounce;
async function loadTree(append = false) {
    clearTimeout(debounce);
    pending?.abort();
    pending = new AbortController();
    const {signal} = pending;
    const offset = append ? tree.childElementCount : 0;
    const params = new URLSearchParams({q: search.value.trim(), all: showAll.checked ? 1 : 0, offset});
    more.disabled = true;
    message.hidden = true;
    tree.inert = !append;
    try {
        const response = await fetch(tree.dataset.url + "?" + params, {signal});
        if (!response.ok) throw new Error();
        const {html, total} = await response.json();
        if (signal.aborted) return;
        if (!append) {
            tree.replaceChildren();
            tree.parentElement.scrollTop = 0;
        }
        tree.insertAdjacentHTML("beforeend", html);
        count.textContent = total;
        more.hidden = tree.childElementCount >= total;
        more.textContent = "Показать ещё";
        if (!total) {
            message.textContent = params.get("q") ? "Ничего не найдено"
                : showAll.checked ? "Нет предприятий" : "Нет предприятий с котельными";
            message.hidden = false;
        }
        if (!house.hidden) {
            const active = tree.querySelector(`[data-house="${house.dataset.id}"]`);
            if (active && !active.hasAttribute("aria-current")) {
                highlightHouse(active);
                active.closest("details").open = true;
            }
        }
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
showAll.onchange = () => loadTree();
search.oninput = () => {
    clearTimeout(debounce);
    pending?.abort();
    more.disabled = true;
    debounce = setTimeout(loadTree, 200);
};
