// Only the expanded field owns a popup, request and viewport listeners.
let closeChoices;

function setupRelations(root) {
    for (const field of root.querySelectorAll(".relation")) {
        const button = field.querySelector(".choice-trigger");
        button.onclick = () => {
            if (button.getAttribute("aria-expanded") === "true") closeChoices();
            else openChoices(field);
        };
        button.onkeydown = event => {
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                openChoices(field);
            }
        };
    }
}

// A display label is never submitted in place of its database key.
function setChoice(field, code, label) {
    const input = field.querySelector("input[type=hidden]");
    const button = field.querySelector(".choice-trigger");
    input.value = code;
    button.querySelector("span").textContent = label || "Выберите из списка";
    button.removeAttribute("aria-invalid");
    button.removeAttribute("aria-describedby");
    field.parentElement.querySelector("small.error")?.remove();
    input.dispatchEvent(new Event("change", {bubbles: true}));
}

document.addEventListener("submit", event => {
    const missing = event.target.querySelector('.relation input[value=""] + [data-required]');
    if (!missing) return;
    event.preventDefault();
    event.stopPropagation();
    const control = missing.closest(".control");
    const error = control.querySelector("small.error") || document.createElement("small");
    error.className = "error";
    error.id = "error-" + missing.id;
    error.textContent = "Выберите запись из списка или добавьте новую.";
    control.append(error);
    missing.setAttribute("aria-invalid", "true");
    missing.setAttribute("aria-describedby", error.id);
    missing.focus();
}, true);

function positionChoices(panel, button) {
    const bounds = button.getBoundingClientRect();
    const rect = new DOMRect(bounds.x / uiScale, bounds.y / uiScale,
        bounds.width / uiScale, bounds.height / uiScale);
    const viewport = window.visualViewport;
    const top = (viewport?.offsetTop || 0) / uiScale + 8;
    const bottom = top + (viewport?.height || innerHeight) / uiScale - 16;
    const right = document.documentElement.clientWidth / uiScale - 8;
    const width = Math.min(Math.max(rect.width, 320), right - 8);
    const above = rect.top - top - 6;
    const below = bottom - rect.bottom - 6;
    const upwards = below < 300 && above > below;
    const compact = Math.max(above, below) < 225;
    panel.style.width = width + "px";
    panel.style.left = Math.max(8, Math.min(rect.left, right - width)) + "px";
    panel.style.maxHeight = Math.min(390, compact ? bottom - top : upwards ? above : below) + "px";
    panel.style.top = (compact ? top : upwards ? rect.top - 6 : rect.bottom + 6) + "px";
    panel.classList.toggle("above", upwards && !compact);
}

function openChoices(field) {
    closeChoices?.();
    const button = field.querySelector(".choice-trigger");
    const current = field.querySelector("input").value;
    const panel = document.querySelector("#choice-template").content.firstElementChild.cloneNode(true);
    const search = panel.querySelector("input");
    const list = panel.querySelector("[role=listbox]");
    const status = panel.querySelector(".choice-status");
    const retry = panel.querySelector(".retry");
    const pages = panel.querySelector(".choice-pages");
    const size = pages.querySelector(".size");
    const prev = pages.querySelector(".prev");
    const next = pages.querySelector(".next");
    const clear = panel.querySelector(".clear-choice");
    const lifetime = new AbortController();
    const {signal} = lifetime;
    let request, timer, active;
    let page = 1;

    function close(refocus = true) {
        if (signal.aborted) return;
        lifetime.abort();
        clearTimeout(timer);
        request?.abort();
        closeChoices = null;
        panel.remove();
        button.setAttribute("aria-expanded", "false");
        if (refocus) button.focus({preventScroll: true});
    }

    function highlight(option, scroll = true) {
        active?.classList.remove("highlight");
        active = option;
        if (!option) {
            search.removeAttribute("aria-activedescendant");
            return;
        }
        active.classList.add("highlight");
        search.setAttribute("aria-activedescendant", active.id);
        if (scroll) active.scrollIntoView({block: "nearest", behavior: "instant"});
    }

    function choose(option) {
        setChoice(field, option.dataset.code, option.textContent);
        close();
    }

    async function load() {
        request = new AbortController();
        const url = new URL(field.dataset.options, location.href);
        url.searchParams.set("page", page);
        url.searchParams.set("size", size.value);
        const query = search.value.trim();
        if (query) url.searchParams.set("q", query);
        const {signal} = request;
        try {
            const data = await fetchWithSkeleton(url, {target: list, layout: "choices", signal, format: "json"});
            if (signal.aborted) return;
            page = data.page;
            if (page === 1 && catalogDrafts) data.options.unshift(...catalogDrafts.options(field, query));
            const options = data.options.map(([code, label], index) => {
                const option = document.createElement("div");
                option.id = "choice-" + index;
                option.setAttribute("role", "option");
                option.setAttribute("aria-selected", code === current);
                option.dataset.code = code;
                option.textContent = label;
                return option;
            });
            list.replaceChildren(...options);
            list.scrollTop = 0;
            status.textContent = options.length ? "" : query ? "Ничего не найдено" : "Пока нет записей";
            pages.hidden = data.total <= 50;
            const start = (page - 1) * data.size;
            pages.querySelector(".range").textContent = (start + 1) + "–" + (start + options.length) + " из " + data.total;
            prev.disabled = page <= 1;
            next.disabled = page >= data.pages;
            if (query) highlight(list.firstElementChild);
            else highlight(list.querySelector('[aria-selected=true]'));
        } catch {
            if (signal.aborted) return;
            status.textContent = "Не удалось загрузить список";
            retry.hidden = false;
        }
    }

    function refresh(number = 1, delay = 0) {
        clearTimeout(timer);
        request?.abort();
        page = number;
        highlight(null);
        list.replaceChildren();
        retry.hidden = pages.hidden = true;
        status.textContent = "Поиск…";
        if (delay) timer = setTimeout(load, delay);
        else load();
    }

    panel.setAttribute("aria-label", field.dataset.title);
    search.setAttribute("aria-label", "Поиск · " + field.dataset.title);
    if (field.querySelector('input[name="boiler_unit_id"]')) {
        search.placeholder = "Котельная, марка, тип или номер";
    }
    list.setAttribute("aria-label", field.dataset.title);
    clear.hidden = !current || button.hasAttribute("data-required");
    clear.onclick = () => {
        setChoice(field, "", "");
        close();
    };
    panel.querySelector(".add-related").onclick = () => {
        close();
        openRelated(field);
    };
    // Keep focus on the combobox. Otherwise a dialog can reclaim it before click.
    list.onmousedown = event => {
        if (event.target.closest("[role=option]")) event.preventDefault();
    };
    list.onmousemove = event => {
        const option = event.target.closest("[role=option]");
        if (option && active !== option) highlight(option, false);
    };
    list.onclick = event => {
        const option = event.target.closest("[role=option]");
        if (option) choose(option);
    };
    search.oninput = () => refresh(1, search.value.trim() ? 160 : 0);
    search.onkeydown = event => {
        if (event.isComposing) return;
        if (!["ArrowDown", "ArrowUp", "Enter"].includes(event.key)) return;
        event.preventDefault();
        if (list.hasAttribute("aria-busy")) return;
        if (event.key === "Enter") {
            if (active) choose(active);
        } else if (event.key === "ArrowDown") {
            highlight(active?.nextElementSibling || list.firstElementChild);
        } else {
            highlight(active?.previousElementSibling || list.lastElementChild);
        }
    };
    panel.onkeydown = event => {
        if (event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            close();
        }
    };
    prev.onclick = () => { search.focus(); refresh(page - 1); };
    next.onclick = () => { search.focus(); refresh(page + 1); };
    retry.onclick = () => { search.focus(); refresh(page); };
    size.value = preferences.read("adminPageSize", "50");
    if (!size.value) size.value = "50";
    size.onchange = () => {
        preferences.save("adminPageSize", size.value);
        search.focus();
        refresh();
    };

    const outside = event => {
        if (!field.contains(event.target)) close(false);
    };
    const position = () => positionChoices(panel, button);
    document.addEventListener("pointerdown", outside, {signal});
    document.addEventListener("focusin", outside, {signal});
    document.addEventListener("scroll", event => {
        if (!panel.contains(event.target)) position();
    }, {capture: true, signal});
    window.addEventListener("resize", position, {signal});
    window.visualViewport?.addEventListener("resize", position, {signal});
    window.visualViewport?.addEventListener("scroll", position, {signal});
    closeChoices = close;
    field.append(panel);
    button.setAttribute("aria-expanded", "true");
    panel.showPopover?.();
    position();
    search.focus({preventScroll: true});
    refresh();
}
