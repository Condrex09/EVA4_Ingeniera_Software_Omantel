// JavaScript propio (sin frameworks) para gráficos, filtros en vivo, modales y escape seguro de HTML.

function escapeText(str) {
  return String(str == null ? '' : str);
}

function toggleModal(modalId, open) {
  const el = document.getElementById(modalId);
  if (!el) return;
  if (open) {
    el.classList.add('open');
  } else {
    el.classList.remove('open');
  }
}

document.addEventListener('DOMContentLoaded', () => {
  // Campana de notificaciones
  const notifBtn = document.getElementById('notifBtn');
  const notifMenu = document.getElementById('notifDropdown');
  if (notifBtn && notifMenu) {
    notifBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      notifMenu.classList.toggle('open');
    });
    document.addEventListener('click', () => notifMenu.classList.remove('open'));
  }

  // Filtro en vivo para tabla de áreas (Pantalla 1) o módulos (Pantalla 2)
  document.querySelectorAll('[data-filter-table]').forEach((input) => {
    const tableId = input.getAttribute('data-filter-table');
    const table = document.getElementById(tableId);
    if (!table) return;
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      table.querySelectorAll('tbody tr').forEach((row) => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(q) ? '' : 'none';
      });
    });
  });

  // Selección múltiple en Asignación de Empleados
  const selectAll = document.getElementById('selectAllEmployees');
  if (selectAll) {
    selectAll.addEventListener('change', () => {
      document.querySelectorAll('.emp-checkbox').forEach((cb) => {
        cb.checked = selectAll.checked;
      });
    });
  }

  // Renderizado de gráfico de línea SVG ("Evolución del avance")
  const lineContainer = document.getElementById('lineChartSvgWrap');
  const labelsEl = document.getElementById('chartLabelsData');
  const valuesEl = document.getElementById('chartValuesData');
  if (lineContainer && labelsEl && valuesEl) {
    const labels = JSON.parse(labelsEl.textContent || '[]');
    const values = JSON.parse(valuesEl.textContent || '[]');
    renderLineChart(lineContainer, labels, values);
  }
});

function renderLineChart(container, labels, values) {
  if (!labels.length || !values.length) return;
  const width = 620;
  const height = 230;
  const padLeft = 42;
  const padRight = 22;
  const padTop = 18;
  const padBottom = 32;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.style.width = '100%';
  svg.style.height = '230px';

  // Defs para gradiente azul
  const defs = document.createElementNS(svgNS, 'defs');
  const grad = document.createElementNS(svgNS, 'linearGradient');
  grad.setAttribute('id', 'blueAreaGrad');
  grad.setAttribute('x1', '0');
  grad.setAttribute('y1', '0');
  grad.setAttribute('x2', '0');
  grad.setAttribute('y2', '1');
  const stop1 = document.createElementNS(svgNS, 'stop');
  stop1.setAttribute('offset', '0%');
  stop1.setAttribute('stop-color', '#0B5ED7');
  stop1.setAttribute('stop-opacity', '0.22');
  const stop2 = document.createElementNS(svgNS, 'stop');
  stop2.setAttribute('offset', '100%');
  stop2.setAttribute('stop-color', '#0B5ED7');
  stop2.setAttribute('stop-opacity', '0.01');
  grad.appendChild(stop1);
  grad.appendChild(stop2);
  defs.appendChild(grad);
  svg.appendChild(defs);

  // Líneas guía horizontales (0, 25, 50, 75, 100)
  [0, 25, 50, 75, 100].forEach((tick) => {
    const y = padTop + plotH - (tick / 100) * plotH;
    const line = document.createElementNS(svgNS, 'line');
    line.setAttribute('x1', padLeft);
    line.setAttribute('x2', width - padRight);
    line.setAttribute('y1', y);
    line.setAttribute('y2', y);
    line.setAttribute('stroke', '#E2E8F0');
    line.setAttribute('stroke-dasharray', tick === 0 ? '0' : '4 4');
    svg.appendChild(line);

    const lbl = document.createElementNS(svgNS, 'text');
    lbl.setAttribute('x', padLeft - 8);
    lbl.setAttribute('y', y + 4);
    lbl.setAttribute('text-anchor', 'end');
    lbl.setAttribute('font-size', '11');
    lbl.setAttribute('fill', '#64748B');
    lbl.textContent = `${tick}%`;
    svg.appendChild(lbl);
  });

  const points = values.map((val, i) => {
    const x = padLeft + (labels.length === 1 ? plotW / 2 : (i / (labels.length - 1)) * plotW);
    const clamped = Math.max(0, Math.min(100, Number(val)));
    const y = padTop + plotH - (clamped / 100) * plotH;
    return { x, y, val: clamped, label: labels[i] };
  });

  // Área sombreada
  const areaPath = document.createElementNS(svgNS, 'path');
  let dArea = `M ${points[0].x} ${padTop + plotH} `;
  points.forEach((p) => { dArea += `L ${p.x} ${p.y} `; });
  dArea += `L ${points[points.length - 1].x} ${padTop + plotH} Z`;
  areaPath.setAttribute('d', dArea);
  areaPath.setAttribute('fill', 'url(#blueAreaGrad)');
  svg.appendChild(areaPath);

  // Línea azul
  const linePath = document.createElementNS(svgNS, 'path');
  let dLine = `M ${points[0].x} ${points[0].y} `;
  points.slice(1).forEach((p) => { dLine += `L ${p.x} ${p.y} `; });
  linePath.setAttribute('d', dLine);
  linePath.setAttribute('fill', 'none');
  linePath.setAttribute('stroke', '#0B5ED7');
  linePath.setAttribute('stroke-width', '2.5');
  svg.appendChild(linePath);

  // Puntos y etiquetas X
  points.forEach((p) => {
    const circle = document.createElementNS(svgNS, 'circle');
    circle.setAttribute('cx', p.x);
    circle.setAttribute('cy', p.y);
    circle.setAttribute('r', '4.5');
    circle.setAttribute('fill', '#0B5ED7');
    circle.setAttribute('stroke', '#FFFFFF');
    circle.setAttribute('stroke-width', '2');
    const title = document.createElementNS(svgNS, 'title');
    title.textContent = `${p.label}: ${p.val}%`;
    circle.appendChild(title);
    svg.appendChild(circle);

    const xLbl = document.createElementNS(svgNS, 'text');
    xLbl.setAttribute('x', p.x);
    xLbl.setAttribute('y', height - 8);
    xLbl.setAttribute('text-anchor', 'middle');
    xLbl.setAttribute('font-size', '11.5');
    xLbl.setAttribute('fill', '#64748B');
    xLbl.textContent = p.label;
    svg.appendChild(xLbl);
  });

  container.textContent = '';
  container.appendChild(svg);
}

// Modal de detalle por área (construido con textContent para evitar XSS)
async function openAreaDetail(areaId) {
  const modalBody = document.getElementById('areaDetailBody');
  const modalTitle = document.getElementById('areaDetailTitle');
  if (!modalBody || !modalTitle) return;
  modalTitle.textContent = '...';
  modalBody.textContent = 'Cargando...';
  toggleModal('areaDetailModal', true);

  try {
    const resp = await fetch(`/areas/${areaId}/?format=json`, {
      headers: { Accept: 'application/json' },
    });
    const data = await resp.json();
    modalTitle.textContent = `${escapeText(data.area.name)} (${data.area.ready}/${data.area.total})`;

    modalBody.textContent = '';
    const summary = document.createElement('p');
    summary.style.margin = '0 0 12px';
    summary.style.color = '#475569';
    summary.textContent = `Listos: ${data.area.ready} · En progreso: ${data.area.in_progress} · Sin iniciar: ${data.area.not_started}`;
    modalBody.appendChild(summary);

    const tbl = document.createElement('table');
    tbl.className = 'data-table';
    const thead = document.createElement('thead');
    const htr = document.createElement('tr');
    ['Código', 'Empleado', 'Rol ERP', 'Estado'].forEach((h) => {
      const th = document.createElement('th');
      th.textContent = h;
      htr.appendChild(th);
    });
    thead.appendChild(htr);
    tbl.appendChild(thead);

    const tbody = document.createElement('tbody');
    data.employees.slice(0, 30).forEach((emp) => {
      const tr = document.createElement('tr');
      [emp.code, emp.name, emp.erp_role, emp.status].forEach((val) => {
        const td = document.createElement('td');
        td.textContent = escapeText(val);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    modalBody.appendChild(tbl);
  } catch (err) {
    modalBody.textContent = 'Error cargando detalle del área.';
  }
}

function openEditModuleModal(btn) {
  document.getElementById('modIdInput').value = btn.dataset.id || '';
  document.getElementById('modCodeInput').value = btn.dataset.code || '';
  document.getElementById('modNameInput').value = btn.dataset.name || '';
  document.getElementById('modNameArInput').value = btn.dataset.nameAr || '';
  document.getElementById('modHoursInput').value = btn.dataset.hours || 4;
  document.getElementById('modStatusInput').value = btn.dataset.status || 'draft';
  document.getElementById('modAreaInput').value = btn.dataset.area || '';
  document.getElementById('modRoleInput').value = btn.dataset.role || 'FINANZAS_CONTABLE';
  document.getElementById('modDescInput').value = btn.dataset.desc || '';
  toggleModal('moduleModal', true);
}

function openCreateModuleModal() {
  document.getElementById('modIdInput').value = '';
  document.getElementById('modCodeInput').value = '';
  document.getElementById('modNameInput').value = '';
  document.getElementById('modNameArInput').value = '';
  document.getElementById('modHoursInput').value = 4;
  document.getElementById('modStatusInput').value = 'draft';
  document.getElementById('modDescInput').value = '';
  toggleModal('moduleModal', true);
}
