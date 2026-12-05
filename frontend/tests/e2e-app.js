const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const APP_URL = (process.env.APP_URL || 'http://127.0.0.1:4173').replace(/\/$/, '');
const API_URL = (process.env.API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const VIEWPORT = { width: 1440, height: 1000 };
const stamp = Date.now();

const api = async (path, options = {}) => {
  const response = await fetch(`${API_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const text = await response.text();
  const body = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new Error(`${options.method || 'GET'} ${path} -> ${response.status}: ${text}`);
  }
  return body;
};

const dateInputValue = (days) => {
  const date = new Date();
  date.setDate(date.getDate() + days);
  date.setHours(19, 0, 0, 0);
  const pad = (value) => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
};

const sessionOf = async (page) =>
  page.evaluate(() => JSON.parse(localStorage.getItem('easyreserves.session.v1') || 'null'));

(async () => {
  const health = await api('/health');
  assert.equal(health.status, 'ok', 'La API debe estar disponible');

  const browser = await chromium.launch();
  const errors = [];
  const companyContext = await browser.newContext({ viewport: VIEWPORT });
  const companyPage = await companyContext.newPage();
  companyPage.on('pageerror', (error) => errors.push(`empresa: ${error.message}`));
  companyPage.setDefaultTimeout(12000);

  const clientContext = await browser.newContext({ viewport: VIEWPORT });
  const clientPage = await clientContext.newPage();
  clientPage.on('pageerror', (error) => errors.push(`cliente: ${error.message}`));
  clientPage.setDefaultTimeout(12000);

  console.log('1. Registro de empresa por la interfaz');
  await companyPage.goto(`${APP_URL}/ingresar?modo=registro&rol=COMPANY`);
  await companyPage.fill('#register-name', 'Teatro La Grieta');
  await companyPage.fill('#register-email', `empresa.${stamp}@example.com`);
  await companyPage.fill('#register-department', 'Valle del Cauca');
  await companyPage.fill('#register-city', 'Cali');
  await companyPage.fill('#register-zone', 'San Antonio');
  await companyPage.fill('#register-owner', 'Elena Cárdenas');
  await companyPage.fill('#register-tax', '901.222.333-4');
  await companyPage.locator('form button[type="submit"]').click();
  await companyPage.waitForURL('**/empresa');
  await companyPage.getByRole('heading', { name: 'Resumen de operación' }).waitFor();
  const company = await sessionOf(companyPage);
  assert.ok(company?.id, 'La sesión de empresa debe existir');

  console.log('2. Publicación de evento');
  await companyPage.getByRole('link', { name: /Crear evento/ }).first().click();
  await companyPage.waitForURL('**/empresa/eventos/nuevo');
  const eventTitle = `Función de prueba ${stamp}`;
  await companyPage.fill('#event-title', eventTitle);
  await companyPage.selectOption('#event-category', 'Cultura');
  await companyPage.fill('#event-date', dateInputValue(14));
  await companyPage.fill('#event-price', '50000');
  await companyPage.fill('#event-capacity', '50');
  await companyPage.fill(
    '#event-description',
    'Una función de prueba creada desde la interfaz para validar el flujo completo.',
  );
  await companyPage.getByRole('button', { name: 'Publicar evento' }).click();
  await companyPage.waitForURL(/\/empresa\/eventos\/[0-9a-f-]+$/);
  const eventId = companyPage.url().split('/').pop();
  await companyPage.getByRole('heading', { name: eventTitle }).waitFor();
  await companyPage.getByText('Cupo total').first().waitFor();

  console.log('3. Registro de cliente');
  await clientPage.goto(`${APP_URL}/ingresar?modo=registro`);
  await clientPage.evaluate(() => localStorage.clear());
  await clientPage.reload();
  await clientPage.fill('#register-name', 'Camila Restrepo');
  await clientPage.fill('#register-email', `cliente.${stamp}@example.com`);
  await clientPage.fill('#register-department', 'Valle del Cauca');
  await clientPage.fill('#register-city', 'Cali');
  await clientPage.locator('form button[type="submit"]').click();
  await clientPage.waitForURL('**/panel');
  await clientPage.getByRole('heading', { name: 'Hola, Camila.' }).waitFor();
  const client = await sessionOf(clientPage);
  assert.ok(client?.id, 'La sesión de cliente debe existir');

  console.log('4. Búsqueda y reserva desde el detalle del evento');
  await clientPage.goto(`${APP_URL}/eventos`);
  await clientPage.getByLabel('Buscar eventos').fill(eventTitle);
  await clientPage.getByText(eventTitle).first().waitFor();
  await clientPage.getByText(eventTitle).first().click();
  await clientPage.locator('input[name="booking-kind"][value="FAMILIAR"]').check();
  await clientPage.getByRole('button', { name: 'Revisar reserva' }).click();
  await clientPage.getByRole('dialog').waitFor();
  await clientPage.getByRole('button', { name: 'Confirmar y generar tiquete' }).click();
  await clientPage.waitForURL(/\/tiquete\/[0-9a-f-]+$/);
  await clientPage.locator('.ticket').waitFor();
  const ticketText = await clientPage.locator('.ticket').innerText();
  assert.match(ticketText, /ER-[A-F0-9]+/, 'El tiquete debe mostrar un código de reserva');
  assert.match(ticketText, /Camila Restrepo/, 'El tiquete debe mostrar el titular');

  console.log('5. Panel del cliente y cancelación');
  await clientPage.goto(`${APP_URL}/panel`);
  await clientPage.getByText('Confirmada', { exact: true }).waitFor();
  await clientPage.getByRole('button', { name: 'Cancelar' }).click();
  await clientPage.getByRole('dialog').waitFor();
  await clientPage.getByRole('button', { name: 'Sí, cancelar reserva' }).click();
  await clientPage.getByText('Cancelada', { exact: true }).waitFor();

  console.log('6. Favoritos y perfil');
  await clientPage.goto(`${APP_URL}/eventos/${eventId}`);
  await clientPage.getByRole('button', { name: 'Guardar en favoritos' }).click();
  await clientPage.getByText('Evento guardado en favoritos').waitFor();
  await clientPage.goto(`${APP_URL}/panel`);
  await clientPage.getByRole('heading', { name: 'Eventos guardados' }).waitFor();
  await clientPage.getByText(eventTitle).first().waitFor();

  await clientPage.goto(`${APP_URL}/perfil`);
  await clientPage.fill('#profile-bio', 'Me gustan el teatro y las historias que se cuentan después.');
  await clientPage.getByRole('button', { name: 'Guardar cambios' }).click();
  await clientPage.getByText('Perfil actualizado').waitFor();

  console.log('7. Segunda reserva y asistencia desde la empresa');
  const secondBooking = await api(`/events/${eventId}/bookings`, {
    method: 'POST',
    body: JSON.stringify({ customer_id: client.id, quantity: 1, kind: 'INDIVIDUAL' }),
  });

  await companyPage.goto(`${APP_URL}/empresa/reservas`);
  await companyPage.getByText(secondBooking.ticket_code).waitFor();
  await companyPage.getByRole('button', { name: 'Marcar asistencia' }).first().click();
  await companyPage.getByRole('dialog').waitFor();
  await companyPage.getByRole('button', { name: 'Marcar como asistida' }).click();
  await companyPage.getByText('Asistencia confirmada').waitFor();
  await companyPage.getByText('Asistida', { exact: true }).waitFor();

  console.log('8. Reseña del cliente');
  await clientPage.goto(`${APP_URL}/eventos/${eventId}`);
  await clientPage.reload();
  await clientPage.getByRole('heading', { name: 'Cuéntanos cómo fue' }).waitFor();
  await clientPage.getByRole('button', { name: '5 estrellas' }).click();
  await clientPage.locator('textarea[id^="review-comment"]').fill('Una noche muy bien producida.');
  await clientPage.getByRole('button', { name: 'Publicar reseña' }).click();
  await clientPage.getByText('Reseña publicada').waitFor();
  await clientPage.getByText('Una noche muy bien producida.').waitFor();

  console.log('9. Gasto y finanzas de la empresa');
  await companyPage.goto(`${APP_URL}/empresa/finanzas`);
  await companyPage.selectOption('#expense-event', eventId);
  await companyPage.fill('#expense-description', 'Sonido y luces');
  await companyPage.fill('#expense-amount', '25000');
  await companyPage.getByRole('button', { name: 'Registrar gasto' }).click();
  await companyPage.getByText('Gasto registrado').waitFor();
  await companyPage.getByText('Sonido y luces').waitFor();

  await companyPage.goto(`${APP_URL}/empresa/eventos/${eventId}`);
  await companyPage.getByRole('tab', { name: 'Finanzas' }).click();
  await companyPage.getByText('Finanzas del evento').waitFor();
  await companyPage.getByText('Movimientos').waitFor();

  console.log('10. Página inexistente y responsive');
  await clientPage.goto(`${APP_URL}/eventos/no-existe`);
  await clientPage.getByText('No encontramos este evento').waitFor();

  const mobileContext = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const mobilePage = await mobileContext.newPage();
  mobilePage.on('pageerror', (error) => errors.push(`móvil: ${error.message}`));
  await mobilePage.goto(`${APP_URL}/`);
  await mobilePage.getByRole('button', { name: 'Abrir menú' }).click();
  await mobilePage.getByRole('navigation', { name: 'Navegación móvil' }).waitFor();
  const overflow = await mobilePage.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  assert.ok(overflow <= 1, `La portada móvil no debe desbordar horizontalmente (${overflow}px)`);

  await mobilePage.goto(`${APP_URL}/eventos`);
  await mobilePage.getByRole('heading', { name: 'Cartelera' }).waitFor();
  const eventsOverflow = await mobilePage.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  assert.ok(eventsOverflow <= 1, `La cartelera móvil no debe desbordar (${eventsOverflow}px)`);

  assert.deepEqual(errors, [], `Errores de página: ${errors.join(' | ')}`);

  await companyContext.close();
  await clientContext.close();
  await mobileContext.close();
  await browser.close();
  console.log('OK: 10 flujos verificados contra la API real.');
})().catch(async (error) => {
  console.error('FALLO:', error);
  process.exit(1);
});
