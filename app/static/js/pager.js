function setupPager(root, operation) {
    const pager = root.querySelector(".pager");
    const search = pager.querySelector("input");
    const size = pager.querySelector(".size");
    const prev = pager.querySelector(".prev");
    const next = pager.querySelector(".next");
    const status = pager.querySelector(".status");
    const position = pager.querySelector(".position");
    const results = root.querySelector(".results");
    const params = new URLSearchParams(location.search);
    const saved = params.get("size") || preferences.read("adminPageSize");
    size.value = ["50", "100", "200"].includes(saved) ? saved : "50";
    search.value = params.get("q") || "";

    let controller;
    let page = 1;
    let query = "";
    let sort = params.get("sort") || "id";
    let direction = params.get("dir") || (sort === "id" ? "desc" : "asc");
    async function load(requestedPage, keepScroll = false, sorting = false) {
        controller?.abort();
        controller = new AbortController();
        const {signal} = controller;
        const url = new URL(root.dataset.url, location.href);
        const text = search.value.trim();
        url.searchParams.set("size", size.value);
        url.searchParams.set("page", requestedPage);
        url.searchParams.set("sort", sort);
        url.searchParams.set("dir", direction);
        if (text) url.searchParams.set("q", text);
        status.textContent = "Загрузка…";
        prev.disabled = next.disabled = true;
        results.inert = true;
        try {
            const response = await fetch(url, {signal});
            if (!response.ok) throw new Error();
            const data = await response.json();
            if (signal.aborted) return;
            page = data.page;
            query = text;
            const previous = results.querySelector(".scroll");
            const left = previous?.scrollLeft;
            const top = previous?.scrollTop;
            results.innerHTML = data.html;
            if (previous) results.querySelector(".scroll")?.scrollTo(left, keepScroll ? top : 0);
            url.searchParams.set("page", page);
            history.replaceState(null, "", location.pathname + url.search);
            position.textContent = page + " из " + data.pages;
            status.textContent = "Записей — " + data.total;
            prev.disabled = page <= 1;
            next.disabled = page >= data.pages;
        } catch (error) {
            if (signal.aborted) return;
            status.textContent = "Ошибка загрузки. Нажмите «Найти» для повтора.";
            position.textContent = "";
            results.replaceChildren();
        } finally {
            if (!signal.aborted) {
                results.inert = false;
                if (sorting) results.querySelector("th[aria-sort] button")?.focus({preventScroll: true});
            }
        }
    }

    results.addEventListener("click", event => {
        const button = event.target.closest("[data-sort]");
        if (!button) return;
        const column = button.dataset.sort;
        direction = column === sort && direction === "asc" ? "desc" : "asc";
        sort = column;
        load(1, false, true);
    });
    prev.onclick = () => load(search.value.trim() === query ? page - 1 : 1);
    next.onclick = () => load(search.value.trim() === query ? page + 1 : 1);
    pager.querySelector(".find").onclick = () => load(1);
    search.onkeydown = event => {
        if (event.key === "Enter") {
            event.preventDefault();
            load(1);
        }
    };
    search.oninput = () => { if (!search.value) load(1); };
    size.onchange = () => {
        preferences.save("adminPageSize", size.value);
        load(1);
    };
    load(params.get("page") || 1);

    const message = document.querySelector("#record-message");
    function notifySaved(data) {
        message.textContent = data.message;
        message.hidden = false;
    }
    if (operation) notifySaved(operation);
    function openRecord(event) {
        const link = event.target.closest("a[data-record], a[data-new]");
        if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        message.hidden = true;
        openEditor(fragmentUrl(link.href), link, data => {
            notifySaved(data);
            const creating = link.hasAttribute("data-new");
            load(creating ? 1 : page, !creating);
        });
    }
    results.addEventListener("click", openRecord);
    document.querySelector("[data-new]").onclick = openRecord;
}

function showList(data) {
    const template = document.querySelector("#list-template");
    history.replaceState(null, "", template.dataset.url);
    const crumb = document.querySelector(".crumb");
    crumb.replaceChildren(crumb.firstElementChild);
    document.querySelector("#detail").replaceWith(template.content);
    template.remove();
    setupPager(document.querySelector("#records"), data);
}

const records = document.querySelector("#records");
if (records) setupPager(records);
else loadDetail(document.querySelector("#detail"), showList);
