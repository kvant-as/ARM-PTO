(() => {
    const diagram = document.querySelector('#diagram');
    const nodes = [...diagram.querySelectorAll('.node')];
    const edges = [...diagram.querySelectorAll('[data-from]')];
    const dialog = document.querySelector('#table-info');
    const picker = document.querySelector('#table-picker');

    // Each column shares a vertical axis. Leave gaps for the fan of links around boiler houses.
    const layout = [
        ['enterprises', 'installation_locations', 'combustion_controller_models',
         'deaerator_models', 'economizer_models', 'fuel_oil_heater_models',
         'water_heater_models', 'water_treatment_system_models'],
        [null, null, null, 'boiler_houses', null, null, 'boiler_models', 'boiler_types'],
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

    function connect() {
        for (const edge of edges) {
            const a = document.getElementById(edge.dataset.from);
            const b = document.getElementById(edge.dataset.to);
            const dx = Math.sign(b.offsetLeft - a.offsetLeft);
            const dy = dx ? 0 : Math.sign(b.offsetTop - a.offsetTop);
            const x = a.offsetLeft + a.offsetWidth * (1 + dx) / 2;
            const y = a.offsetTop + a.offsetHeight * (1 + dy) / 2;
            const endX = b.offsetLeft + b.offsetWidth * (1 - dx) / 2;
            const endY = b.offsetTop + b.offsetHeight * (1 - dy) / 2;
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
        const template = document.getElementById('info-' + key);
        document.querySelector('#info-body').replaceChildren(template.content.cloneNode(true));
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
    picker.addEventListener('change', () => {
        if (picker.value) inspect(picker.value);
        picker.value = '';
    });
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
