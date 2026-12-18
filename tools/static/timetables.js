document.addEventListener('pageready', () => {
  const form = document.getElementById('timetable-form');
  if (!form) return;

  const parameters = new URLSearchParams(location.search);
  const busInputs = [...form.querySelectorAll('input[name="bus[]"]')];
  const routeSelect = form.elements.route;
  const routeValues = [...routeSelect.options].map(option => option.value);

  const type = parameters.get('type') === '2' ? '2' : '1';
  const route = routeValues.includes(parameters.get('route')) ? parameters.get('route') : '0';
  const requestedBuses = [...parameters.getAll('bus[]'), ...parameters.getAll('bus').flatMap(value => value.split(','))];
  const selectedBuses = busInputs.map(input => input.value).filter(value => requestedBuses.includes(value));
  const buses = selectedBuses.length ? selectedBuses : busInputs.map(input => input.value);

  routeSelect.value = route;
  busInputs.forEach(input => { input.checked = buses.includes(input.value); });
  form.querySelectorAll('input[name="type"]').forEach(input => { input.checked = input.value === type; });

  const rows = [...document.querySelectorAll('tr[data-type]')];
  rows.forEach(row => {
    row.hidden = row.dataset.type !== type
        || (route !== '0' && row.dataset.route !== route)
        || !buses.includes(row.dataset.bus);
  });

  const hasResult = rows.some(row => !row.hidden);
  document.getElementById('timetable-results').hidden = !hasResult;
  document.getElementById('timetable-no-result').hidden = hasResult;

  function toUrl(changes) {
    const query = new URLSearchParams({ type, route, bus: selectedBuses.join(','), lang: document.documentElement.lang, ...changes });
    return `timetables.php/?${query}`;
  }

  document.querySelectorAll('[data-tab-type]').forEach(tab => {
    tab.classList.toggle('uk-active', tab.dataset.tabType === type);
    tab.querySelector('a').href = toUrl({ type: tab.dataset.tabType });
  });
  document.querySelectorAll('[data-language-link]').forEach(link => {
    link.href = toUrl({ lang: link.dataset.languageLink });
  });
});
