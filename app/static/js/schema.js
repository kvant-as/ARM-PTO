(() => {
    const diagram = document.querySelector('#diagram');
    const nodes = [...diagram.querySelectorAll('.node')];
    const edges = [...diagram.querySelectorAll('[data-from]')];
    const dialog = document.querySelector('#table-info');
    const picker = document.querySelector('#table-picker');
    const summary = picker.querySelector('summary');
    const search = picker.querySelector('input');
    const options = [...picker.querySelectorAll('[data-table]')];

    // Each column shares a vertical axis. Leave gaps for the fan of links around boiler houses.
    const layout = [
        ['agencies', 'territories', 'installation_locations', 'combustion_controller_models',
         'deaerator_models', 'economizer_models', 'fuel_oil_heater_models',
         'water_heater_models', 'water_treatment_system_models'],
        [null, 'enterprises', null, 'boiler_houses', null, 'boiler_models',
         'measurement_units', 'boiler_types', 'burner_models'],
        ['heat_network_segments', null, 'pumps', null, 'meters', null, 'boiler_units',
         null, 'energy_types'],
        ['installation_types', 'insulation_types', 'pump_models', 'pump_types',
         'meter_models', 'boiler_performance_tests', 'boiler_flushes', 'boiler_fuels',
         'energy_resource_types'],
        [null, null, null, null, 'meter_types', 'documents', 'organizations', 'reagents']
    ];
    const positions = new Map();
    layout.forEach((column, x) => column.forEach((key, y) => {
        if (key) positions.set(key, [x, y]);
    }));
    let rows = Math.max(...layout.map(column => column.length));
    for (const node of nodes) {
        // Keep newly registered tables visible until they have a dedicated position.
        if (!positions.has(node.id)) positions.set(node.id, [2, rows++]);
        const [x, y] = positions.get(node.id);
        node.style.gridColumn = x + 1;
        node.style.gridRow = y + 1;
    }

    // Order connections along each side so parallel keys have distinct arrowheads.
    const sides = new Map();
    for (const edge of edges) {
        const {from, to} = edge.dataset;
        for (const [key, other] of [[from, to], [to, from]]) {
            const [x, y] = positions.get(key);
            const [ox, oy] = positions.get(other);
            const side = x === ox ? (oy < y ? 'top' : 'bottom') : (ox < x ? 'left' : 'right');
            const id = key + ':' + side;
            if (!sides.has(id)) sides.set(id, []);
            sides.get(id).push({edge, key, order: x === ox ? ox : oy});
        }
    }
    const offsets = new Map(edges.map(edge => [edge, {}]));
    for (const group of sides.values()) {
        group.sort((a, b) => a.order - b.order);
        const step = Math.min(14, 40 / Math.max(1, group.length - 1));
        group.forEach(({edge, key}, index) => {
            offsets.get(edge)[key] = (index - (group.length - 1) / 2) * step;
        });
    }

    function connect() {
        for (const edge of edges) {
            const a = document.getElementById(edge.dataset.from);
            const b = document.getElementById(edge.dataset.to);
            const dx = Math.sign(b.offsetLeft - a.offsetLeft);
            const dy = dx ? 0 : Math.sign(b.offsetTop - a.offsetTop);
            const start = offsets.get(edge)[a.id];
            const end = offsets.get(edge)[b.id];
            const x = a.offsetLeft + a.offsetWidth * (1 + dx) / 2 + (dx ? 0 : start);
            const y = a.offsetTop + a.offsetHeight * (1 + dy) / 2 + (dx ? start : 0);
            const endX = b.offsetLeft + b.offsetWidth * (1 - dx) / 2 + (dx ? 0 : end);
            const endY = b.offsetTop + b.offsetHeight * (1 - dy) / 2 + (dx ? end : 0);
            const mid = (x + endX) / 2;
            edge.setAttribute('d', `M${x},${y} C${mid},${y} ${mid},${endY} ${endX},${endY}`);
        }
    }
    new ResizeObserver(connect).observe(diagram);

    function highlight(key) {
        const related = new Set([key]);
        for (const edge of edges) {
            const {from, to} = edge.dataset;
            const active = from === key || to === key;
            edge.classList.toggle('active', active);
            if (active) related.add(from).add(to);
        }
        for (const node of nodes) node.classList.toggle('dim', !!key && !related.has(node.id));
    }

    function inspect(key) {
        if (picker.open) {
            picker.open = false;
            summary.focus({preventScroll: true});
        }
        const template = document.getElementById('info-' + key);
        document.querySelector('#info-body').replaceChildren(template.content.cloneNode(true));
        summary.querySelector('span').textContent = document.getElementById('info-title').textContent;
        picker.querySelector('[aria-current]')?.removeAttribute('aria-current');
        options.find(option => option.dataset.table === key).setAttribute('aria-current', 'true');
        if (!dialog.open) dialog.showModal();
        dialog.querySelector('.dismiss').focus();
        dialog.scrollTop = 0;
    }
    for (const node of nodes) {
        node.addEventListener('mouseenter', () => highlight(node.id));
        node.addEventListener('mouseleave', () => highlight(null));
        node.addEventListener('focus', () => highlight(node.id));
        node.addEventListener('blur', () => highlight(null));
        node.addEventListener('click', () => inspect(node.id));
    }
    const normalize = text => text.toLowerCase().replaceAll('ё', 'е').replace(/[_\s]+/g, ' ').trim();
    function filterTables() {
        const query = normalize(search.value);
        for (const option of options) option.hidden = !normalize(option.textContent).includes(query);
        for (const group of picker.querySelectorAll('section')) {
            group.hidden = !group.querySelector('button:not([hidden])');
        }
        picker.querySelector('[role=status]').hidden = options.some(option => !option.hidden);
        picker.querySelector('.picker-list').scrollTop = 0;
    }
    search.addEventListener('input', filterTables);
    picker.addEventListener('toggle', () => {
        if (!picker.open) return;
        search.value = '';
        filterTables();
        search.focus();
    });
    picker.addEventListener('click', event => {
        const option = event.target.closest('[data-table]');
        if (option) inspect(option.dataset.table);
    });
    picker.addEventListener('keydown', event => {
        if (!picker.open) return;
        const visible = options.filter(option => !option.hidden);
        const index = visible.indexOf(event.target);
        if (event.key === 'Escape') {
            picker.open = false;
            summary.focus();
        } else if (event.key === 'Enter' && event.target === search) {
            visible[0]?.click();
        } else if (event.key === 'ArrowDown') {
            visible[index + 1]?.focus();
        } else if (event.key === 'ArrowUp') {
            (visible[index - 1] || search).focus();
        } else return;
        event.preventDefault();
    });
    for (const type of ['pointerdown', 'focusin']) {
        document.addEventListener(type, event => {
            if (!picker.contains(event.target)) picker.open = false;
        });
    }
    dialog.addEventListener('click', event => {
        const button = event.target.closest('[data-other]');
        if (button) inspect(button.dataset.other);
        if (event.target === dialog) {
            const box = dialog.getBoundingClientRect();
            if (event.clientX < box.left || event.clientX > box.right ||
                event.clientY < box.top || event.clientY > box.bottom) dialog.close();
        }
    });
})();
