(() => {
    if (!window.fetch || !window.AbortController) return;

    const main = document.querySelector(".main");
    const connectionMessage = document.querySelector("#connection-message");
    const tabMenu = document.querySelector(".tabs");
    const tabs = tabMenu.querySelectorAll("[data-tab]");
    let activeRequest;
    let saving = false;
    let historyChangedDuringSave = false;

    function syncDepartmentField(focus = false) {
        const select = main.querySelector("#department-select");
        if (!select) return;

        const field = select.form.elements.new_department_name;
        const creating = select.value === "new";
        field.required = creating;
        if (creating && focus) {
            requestAnimationFrame(() => {
                if (select.isConnected && select.value === "new") field.focus();
            });
        }
    }

    async function navigate(url, { method = "GET", body, historyMode = "push", focusSelector = "h1" } = {}) {
        if (saving) return;
        activeRequest?.abort();
        const controller = new AbortController();
        activeRequest = controller;
        saving = method === "POST";
        main.setAttribute("aria-busy", "true");
        connectionMessage.hidden = true;

        try {
            const response = await fetch(url, {
                method,
                body,
                signal: controller.signal,
                headers: { "X-Requested-With": "XMLHttpRequest" }
            });
            if (!response.ok && response.status !== 422 && response.status !== 404) {
                throw new Error("Request failed");
            }

            const fragment = new DOMParser().parseFromString(await response.text(), "text/html");
            const workspace = fragment.querySelector("#workspace");
            if (!workspace) throw new Error("Missing workspace");
            if (controller.signal.aborted || historyChangedDuringSave) return;

            if (historyMode === "push" && (method === "GET" || response.redirected)) {
                if (response.url !== location.href) history.pushState(null, "", response.url);
            }

            main.querySelector("#workspace").replaceWith(workspace);
            document.title = workspace.dataset.title + " · " + document.documentElement.dataset.appName;
            for (const tab of tabs) {
                if (tab.dataset.tab === workspace.dataset.section) {
                    tab.setAttribute("aria-current", "true");
                } else {
                    tab.removeAttribute("aria-current");
                }
            }
            syncTabOutline(pointer?.target);
            syncDepartmentField();
            window.scrollTo(0, 0);
            const focusTarget = workspace.querySelector(
                response.status === 422 ? ".notice--error" : focusSelector
            );
            focusTarget?.focus({ preventScroll: true });
        } catch (error) {
            if (error.name === "AbortError") return;
            connectionMessage.textContent = saving
                ? "Ответ от сервера не получен. Проверьте список перед повторным сохранением."
                : "Не удалось загрузить данные. Попробуйте ещё раз.";
            connectionMessage.hidden = false;
        } finally {
            if (activeRequest === controller) {
                const restoreHistory = historyChangedDuringSave;
                historyChangedDuringSave = false;
                saving = false;
                activeRequest = undefined;
                main.removeAttribute("aria-busy");
                if (restoreHistory) navigate(location.href, { historyMode: "none" });
            }
        }
    }

    window.addEventListener("popstate", () => {
        if (saving) {
            historyChangedDuringSave = true;
        } else {
            navigate(location.href, { historyMode: "none" });
        }
    });

    document.addEventListener("click", event => {
        if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
            event.shiftKey || event.altKey) return;

        const link = event.target.closest("a[data-ajax]");
        if (!link || link.origin !== location.origin) return;
        event.preventDefault();
        navigate(link.href);
    });

    document.addEventListener("submit", event => {
        const form = event.target;
        if (!form.matches("form[data-ajax]") || event.defaultPrevented) return;
        event.preventDefault();
        if (saving || (form.dataset.confirm && !window.confirm(form.dataset.confirm))) return;

        const url = new URL(form.action);
        const data = new FormData(form);
        if (form.method === "get") {
            url.search = new URLSearchParams(data).toString();
            navigate(url, { focusSelector: ".search input" });
        } else {
            navigate(url, { method: "POST", body: data });
        }
    });

    document.addEventListener("change", event => {
        if (event.target.id === "department-select") syncDepartmentField(true);
    });

    syncDepartmentField();

    const glassHover = matchMedia("(any-hover: hover)");
    const glassMotion = matchMedia("(prefers-reduced-motion: no-preference)");
    const glassSurfaces = ".sidebar, .panel, .page-heading, .tabs a, .button, .back-link, .pill, tbody tr";
    let illuminatedHeading;
    let outlinedTab;
    let pointer;
    let reflectionFrame = 0;

    function syncTabOutline(target) {
        if (!glassHover.matches) {
            tabMenu.removeAttribute("data-sliding-outline");
            outlinedTab = undefined;
            return;
        }

        const hoveredTab = target?.closest(".tabs a");
        const insideMenu = target && tabMenu.contains(target);
        const tab = hoveredTab || (insideMenu && outlinedTab) || tabMenu.querySelector("[aria-current]");
        if (tab === outlinedTab) return;
        const previousTab = outlinedTab;
        outlinedTab = tab;
        if (!tab) {
            tabMenu.removeAttribute("data-sliding-outline");
            return;
        }

        if (previousTab) {
            const dx = tab.offsetLeft - previousTab.offsetLeft;
            const dy = tab.offsetTop - previousTab.offsetTop;
            tabMenu.dataset.outlineDirection = Math.abs(dx) > Math.abs(dy)
                ? (dx > 0 ? "right" : "left")
                : (dy > 0 ? "down" : "up");
        } else {
            tabMenu.removeAttribute("data-outline-direction");
        }

        const bounds = tab.getBoundingClientRect();
        const menuBounds = tabMenu.getBoundingClientRect();
        const left = bounds.left - menuBounds.left - tabMenu.clientLeft;
        const top = bounds.top - menuBounds.top - tabMenu.clientTop;
        tabMenu.style.setProperty("--outline-left", `${left}px`);
        tabMenu.style.setProperty("--outline-top", `${top}px`);
        tabMenu.style.setProperty("--outline-right", `${left + bounds.width}px`);
        tabMenu.style.setProperty("--outline-bottom", `${top + bounds.height}px`);
        if (!tabMenu.hasAttribute("data-sliding-outline")) tabMenu.setAttribute("data-sliding-outline", "");
    }

    function paintReflections() {
        reflectionFrame = 0;
        let heading;
        const positions = [];
        for (let surface = pointer?.target.closest(glassSurfaces); surface;
            surface = surface.parentElement?.closest(glassSurfaces)) {
            const bounds = surface.getBoundingClientRect();
            positions.push({ surface, x: pointer.clientX - bounds.left, y: pointer.clientY - bounds.top, bounds });
        }

        syncTabOutline(pointer?.target);
        for (const { surface, x, y, bounds } of positions) {
            surface.style.setProperty("--glass-x", `${x}px`);
            surface.style.setProperty("--glass-y", `${y}px`);
            if (glassMotion.matches && surface.matches(".page-heading")) {
                heading = surface;
                surface.style.setProperty("--lens-x", `${(x / bounds.width - .5) * 28}px`);
                surface.style.setProperty("--lens-y", `${(y / bounds.height - .5) * 18}px`);
            }
        }
        if (illuminatedHeading && illuminatedHeading !== heading) {
            illuminatedHeading.style.removeProperty("--lens-x");
            illuminatedHeading.style.removeProperty("--lens-y");
        }
        illuminatedHeading = heading;
    }

    function clearReflections() {
        pointer = undefined;
        if (reflectionFrame) cancelAnimationFrame(reflectionFrame);
        paintReflections();
    }

    document.addEventListener("pointermove", event => {
        if (!glassHover.matches || event.pointerType === "touch" || !(event.target instanceof Element)) return;
        pointer = event;
        if (!reflectionFrame) reflectionFrame = requestAnimationFrame(paintReflections);
    }, { passive: true });

    document.addEventListener("pointerout", event => {
        if (event.relatedTarget === null) clearReflections();
    });
    glassHover.addEventListener("change", clearReflections);
    glassMotion.addEventListener("change", clearReflections);
    window.addEventListener("blur", clearReflections);
    window.addEventListener("resize", () => {
        outlinedTab = undefined;
        syncTabOutline(pointer?.target);
    });
    syncTabOutline();
})();
