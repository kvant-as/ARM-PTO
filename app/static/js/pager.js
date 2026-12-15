function setupPager(root) {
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
        prev.disabled = next.disabled = true;
        results.inert = true;
        try {
            const response = await fetch(url, {signal});
            if (!response.ok) throw new Error();
            const data = await response.json();
            if (signal.aborted) return;
            page = data.page;
            query = text;
            results.innerHTML = data.html;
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
            if (!signal.aborted) results.inert = false;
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
        preferences.save("adminPageSize", size.value);
        load(1);
    };
    load(params.get("page") || 1);
}

const records = document.querySelector("#records");
if (records) setupPager(records);
