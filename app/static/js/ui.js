const preferences = {
    read(key, fallback) {
        try {
            return localStorage.getItem(key) ?? fallback;
        } catch {
            return fallback;
        }
    },
    save(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch {
            // Browsing without persistent storage should still allow interaction.
        }
    },
    list(key) {
        try {
            const value = JSON.parse(this.read(key, "[]"));
            if (Array.isArray(value)) return value;
        } catch {}
        return [];
    }
};

function makeSkeleton(layout) {
    const block = document.createElement("div");
    block.className = "skeleton skeleton-" + layout;
    block.setAttribute("aria-hidden", "true");
    const line = "<i></i>";
    const row = cells => "<div>" + line.repeat(cells) + "</div>";
    const fields = '<div class="skeleton-fields">' + row(2).repeat(6) + "</div>";
    const heading = '<div class="skeleton-heading">' + line.repeat(2) + "</div>";
    switch (layout) {
        case "table":
            block.innerHTML = row(5).repeat(18);
            break;
        case "tree":
        case "more":
            block.innerHTML = row(3).repeat(layout === "more" ? 3 : 16);
            break;
        case "choices":
            block.innerHTML = line.repeat(6);
            break;
        case "enterprise":
        case "house":
            block.innerHTML = '<div class="info-block">' + heading +
                '<div class="skeleton-values">' + row(2).repeat(5) + "</div></div>";
            if (layout === "house") {
                block.insertAdjacentHTML("beforeend", '<div class="info-block">' + heading + fields + "</div>");
            }
            break;
        case "editor":
            block.innerHTML = heading + fields + '<div class="skeleton-actions">' + line.repeat(2) + "</div>";
            break;
    }
    return block;
}

// Keep fast responses flicker-free. An abort must clean up before the next request starts.
async function fetchWithSkeleton(url, {target, layout, signal, format = "text"}) {
    signal?.throwIfAborted();
    target.setAttribute("aria-busy", "true");
    let skeleton;
    const timer = setTimeout(() => {
        skeleton = makeSkeleton(layout);
        target.append(skeleton);
    }, 120);
    function finish() {
        clearTimeout(timer);
        skeleton?.remove();
        target.removeAttribute("aria-busy");
        signal?.removeEventListener("abort", finish);
    }
    signal?.addEventListener("abort", finish);
    try {
        const response = await fetch(url, {signal});
        if (!response.ok) throw new Error();
        return format === "json" ? await response.json() : await response.text();
    } finally {
        if (!signal?.aborted) finish();
    }
}

const systemTheme = matchMedia("(prefers-color-scheme: dark)");
const modes = document.querySelectorAll("[data-mode]");
function reflectTheme() {
    const current = document.documentElement.dataset.theme || (systemTheme.matches ? "dark" : "light");
    modes.forEach(button => button.setAttribute("aria-pressed", button.dataset.mode === current));
}
modes.forEach(button => button.addEventListener("click", () => {
    document.documentElement.dataset.theme = button.dataset.mode;
    preferences.save("pto.theme", button.dataset.mode);
    reflectTheme();
}));
systemTheme.addEventListener("change", reflectTheme);
reflectTheme();

const openedTable = document.querySelector("#records")?.dataset.table;
if (openedTable) {
    const recent = preferences.list("pto.recent").filter(name => name !== openedTable);
    preferences.save("pto.recent", JSON.stringify([openedTable, ...recent].slice(0, 10)));
}

// DOM rectangles and pointer coordinates are in viewport pixels, unlike CSS positions.
const uiScale = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
const pointerEffects = matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");

// Keep one lens per control. Only its final size needs a displacement map.
function installNavigationGlass(group) {
    const items = [...group.children];
    const lens = document.createElement("span");
    lens.className = "indicator lens";
    lens.setAttribute("aria-hidden", "true");
    group.append(lens);
    let current;
    let movement;

    function place(animate = true) {
        const selected = group.querySelector('[aria-current="page"], [aria-pressed="true"]');
        const hovered = pointerEffects.matches && group.querySelector("a:hover, [data-view]:hover");
        const item = group.querySelector(":focus-visible") || hovered || selected;
        if (!item || (item === current && animate)) return;
        const previous = lens.getBoundingClientRect();
        movement?.cancel();
        const width = item.offsetWidth;
        lens.style.left = item.offsetLeft + "px";
        lens.style.top = item.offsetTop + "px";
        lens.style.width = width + "px";
        lens.style.height = item.offsetHeight + "px";
        lens.style.borderRadius = getComputedStyle(item).borderRadius;
        lens.style.removeProperty("--x");
        lens.style.removeProperty("--y");
        if (animate && current && width && !reduceMotion.matches) {
            // Animate the difference from the previous visual bounds, even mid-flight.
            const next = lens.getBoundingClientRect();
            const dx = previous.left - next.left + (previous.width - next.width) / 2;
            movement = lens.animate([
                {transform: `translateX(${dx / uiScale}px) scaleX(${previous.width / next.width})`},
                {transform: "translateX(0) scaleX(1)"}
            ], {duration: 390, easing: "cubic-bezier(.22, .88, .3, 1.12)"});
        }
        current = item;
    }

    group.classList.add("liquid");
    const resize = new ResizeObserver(() => place(false));
    resize.observe(group);
    items.forEach(item => {
        resize.observe(item);
        item.addEventListener("pointerenter", () => place());
    });
    group.addEventListener("pointerleave", () => place());
    group.addEventListener("focusin", () => place());
    group.addEventListener("focusout", () => queueMicrotask(() => place()));
    new MutationObserver(() => place()).observe(group, {
        subtree: true, attributes: true, attributeFilter: ["aria-pressed"]
    });
    reduceMotion.addEventListener("change", () => place(false));
    place(false);
}
if (window.ResizeObserver) document.querySelectorAll(".shell nav, .segmented").forEach(installNavigationGlass);

let frame;
document.addEventListener("pointermove", event => {
    if (!pointerEffects.matches) return;
    const target = event.target.closest(".glass");
    const indicator = event.target.closest(".liquid")?.querySelector(".indicator");
    if (!target && !indicator) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
        for (const surface of [target, indicator]) {
            if (!surface) continue;
            const rect = surface.getBoundingClientRect();
            surface.style.setProperty("--x", (event.clientX - rect.left) / uiScale + "px");
            surface.style.setProperty("--y", (event.clientY - rect.top) / uiScale + "px");
        }
    });
});

// Sample the backdrop along the inward normal of each rounded edge.
// Only the bevel bends light. Text and icons are painted above the filter.
function installLenses() {
    if (!CSS.supports("backdrop-filter", "url(#lens)") || !window.ResizeObserver) return;
    const svg = document.querySelector(".symbols");
    const filters = new Map();

    function makeLens(width, height, radius) {
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const context = canvas.getContext("2d");
        const map = context.createImageData(width, height);
        const bevel = Math.min(12, radius);
        for (let y = 0; y < height; y++) {
            for (let x = 0; x < width; x++) {
                const dx = Math.max(radius - x, 0) - Math.max(radius - (width - 1 - x), 0);
                const dy = Math.max(radius - y, 0) - Math.max(radius - (height - 1 - y), 0);
                const distance = Math.sqrt(dx * dx + dy * dy);
                const edge = Math.max(0, 1 - Math.abs(radius - distance) / bevel);
                const strength = 127 * edge * edge / (distance || 1);
                const pixel = (y * width + x) * 4;
                map.data[pixel] = 128 + dx * strength;
                map.data[pixel + 1] = 128 + dy * strength;
                map.data[pixel + 3] = 255;
            }
        }
        context.putImageData(map, 0, 0);
        return canvas.toDataURL();
    }

    const observer = new ResizeObserver(entries => {
        const images = new Map();
        for (const {target, borderBoxSize} of entries) {
            const box = borderBoxSize?.[0];
            if (!box) continue;
            const w = Math.round(box.inlineSize);
            const h = Math.round(box.blockSize);
            if (!w || !h) continue;
            const r = Math.min(Math.floor(h / 2), parseFloat(getComputedStyle(target).borderRadius));
            let filter = filters.get(target);
            if (!filter) {
                filter = document.createElementNS(svg.namespaceURI, "filter");
                filter.id = "lens-" + filters.size;
                filter.setAttribute("color-interpolation-filters", "sRGB");
                filter.innerHTML = '<feImage x="0" y="0" result="map" preserveAspectRatio="none"/>' +
                    '<feDisplacementMap in="SourceGraphic" in2="map" xChannelSelector="R" yChannelSelector="G"/>';
                filter.lastElementChild.setAttribute("scale", target.classList.contains("indicator") ? 16 : 34);
                svg.append(filter);
                filters.set(target, filter);
            }
            const key = [w, h, r].join("-");
            if (!images.has(key)) images.set(key, makeLens(w, h, r));
            const map = filter.firstElementChild;
            map.setAttribute("width", w);
            map.setAttribute("height", h);
            map.setAttribute("href", images.get(key));
            target.style.setProperty("--lens", "url(#" + filter.id + ")");
        }
    });
    document.querySelectorAll(".lens").forEach(element => observer.observe(element));
}
installLenses();

// Paint the themed controls once before allowing transitions from their initial colors.
requestAnimationFrame(() => {
    requestAnimationFrame(() => document.documentElement.classList.add("transitions-ready"));
});
