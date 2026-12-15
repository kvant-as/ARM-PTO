function setupPager(root, updateOptions) {
    const pager = root.querySelector(".pager");
    const search = pager.querySelector("input");
    const size = pager.querySelector(".size");
    const prev = pager.querySelector(".prev");
    const next = pager.querySelector(".next");
    const status = pager.querySelector(".status");
    const position = pager.querySelector(".position");
    const results = root.querySelector(".results");
    const summary = root.querySelector(".summary-count");
    const params = new URLSearchParams(location.search);
    const saved = (!updateOptions && params.get("size")) || localStorage.getItem("adminPageSize");
    size.value = ["50", "100", "200"].includes(saved) ? saved : "50";
    if (!updateOptions) search.value = params.get("q") || "";

    let controller;
    let page = 1;
    let query = "";
    async function load(requestedPage) {
        controller?.abort();
        controller = new AbortController();
        const {signal} = controller;
        const url = new URL(root.dataset.url, location.href);
        const text = search.value.trim();
        url.searchParams.set("size", size.value);
        url.searchParams.set("page", requestedPage);
        if (text) url.searchParams.set("q", text);
        status.textContent = "Загрузка…";
        if (summary) summary.textContent = "· загрузка…";
        prev.disabled = next.disabled = true;
        if (results) results.inert = true;
        try {
            const response = await fetch(url, {signal});
            if (!response.ok) throw new Error();
            const data = await response.json();
            if (signal.aborted) return;
            page = data.page;
            query = text;
            if (updateOptions) {
                updateOptions(data.options);
            } else {
                results.innerHTML = data.html;
                url.searchParams.set("page", page);
                history.replaceState(null, "", location.pathname + url.search);
            }
            position.textContent = page + " из " + data.pages;
            status.textContent = "Записей — " + data.total;
            if (summary) summary.textContent = "· " + position.textContent + " (" + data.total + ")";
            prev.disabled = page <= 1;
            next.disabled = page >= data.pages;
        } catch (error) {
            if (signal.aborted) return;
            status.textContent = "Ошибка загрузки. Нажмите «Найти» для повтора.";
            if (summary) summary.textContent = "· ошибка загрузки";
            position.textContent = "";
            if (results) results.replaceChildren();
        } finally {
            if (results && !signal.aborted) results.inert = false;
        }
    }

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
        localStorage.setItem("adminPageSize", size.value);
        load(1);
    };
    load(updateOptions ? 1 : params.get("page") || 1);
    return () => load(page);
}

const records = document.querySelector("#records");
if (records) setupPager(records);
