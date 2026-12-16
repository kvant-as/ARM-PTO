const tree = document.querySelector("#enterprise-tree");
const count = document.querySelector("#enterprise-count");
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

let generalRequest;
let selectedUrl;
let selectedWithoutHouses = false;
async function loadGeneral(url) {
    generalRequest?.abort();
    generalRequest = new AbortController();
    const {signal} = generalRequest;
    generalInfo.replaceChildren();
    generalPanel.scrollTop = 0;
    generalStatus.hidden = false;
    generalStatus.querySelector("p").textContent = "Загрузка сведений…";
    retry.hidden = true;
    try {
        const response = await fetch(url, {signal});
        if (!response.ok) throw new Error();
        const html = await response.text();
        if (signal.aborted) return;
        generalInfo.innerHTML = html;
        const miniChp = generalInfo.querySelector('[name="is_mini_chp"]');
        if (miniChp) {
            miniChp.indeterminate = miniChp.hasAttribute("data-unknown");
            const electricity = generalInfo.querySelector('[name="electricity_output"]');
            miniChp.onchange = () => {
                electricity.disabled = !miniChp.checked;
                electricity.closest("label").hidden = !miniChp.checked;
            };
        }
        generalStatus.hidden = true;
    } catch (error) {
        if (signal.aborted) return;
        generalStatus.querySelector("p").textContent = "Не удалось загрузить сведения об объекте";
        retry.hidden = false;
        retry.onclick = () => loadGeneral(url);
    }
}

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

function highlightObject(button) {
    tree.querySelector("[aria-current]")?.removeAttribute("aria-current");
    button?.setAttribute("aria-current", "true");
}

tree.onclick = event => {
    const button = event.target.closest("[data-general]");
    if (!button) return;
    const enterprise = button.closest("details");
    const isEnterprise = button.matches("summary");
    highlightObject(button);
    if (selectedUrl !== button.dataset.general) {
        selectedUrl = button.dataset.general;
        selectedWithoutHouses = isEnterprise && !enterprise.querySelector("[data-house]");
        title.hidden = tabList.hidden = isEnterprise;
        generalPanel.setAttribute("role", isEnterprise ? "region" : "tabpanel");
        generalPanel.setAttribute("aria-labelledby", isEnterprise ? "enterprise-heading" : "tab-general");
        if (!isEnterprise) {
            title.querySelector("p").textContent = enterprise.querySelector("summary span").textContent;
            title.querySelector("h2").textContent = button.querySelector("span").textContent;
        }
        selectTab(tabs[0]);
        loadGeneral(selectedUrl);
    }
    placeholder.hidden = true;
    house.hidden = false;
    if (matchMedia("(max-width: 760px)").matches && (!isEnterprise || selectedWithoutHouses)) {
        house.scrollIntoView({block: "nearest"});
    }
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
        if (selectedUrl) {
            const active = tree.querySelector(`[data-general="${CSS.escape(selectedUrl)}"]`);
            if (active && !active.hasAttribute("aria-current")) {
                highlightObject(active);
                if (active.matches("[data-house]")) active.closest("details").open = true;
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
showAll.onchange = () => {
    if (!showAll.checked && selectedWithoutHouses) {
        generalRequest?.abort();
        selectedUrl = null;
        selectedWithoutHouses = false;
        house.hidden = true;
        placeholder.hidden = false;
    }
    loadTree();
};
search.oninput = () => {
    clearTimeout(debounce);
    pending?.abort();
    more.disabled = true;
    debounce = setTimeout(loadTree, 200);
};
