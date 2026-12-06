const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const APP_URL = (process.env.APP_URL || 'http://127.0.0.1:5173').replace(/\/$/, '');
const API_URL = (process.env.API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const LOCAL_TOKEN_KEY = 'easyreserves.auth.local.v1';

const tokenOf = async (page) =>
  page.evaluate((key) => sessionStorage.getItem(key), LOCAL_TOKEN_KEY);

(async () => {
  const health = await fetch(`${API_URL}/health`);
  assert.equal(health.status, 200, 'La API debe estar disponible');

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(12000);

  console.log('1. El selector local muestra los tres roles');
  await page.goto(`${APP_URL}/ingresar`);
  await page.getByRole('heading', { name: /Elige una identidad/i }).waitFor();
  for (const role of ['Cliente', 'Empresa', 'Administración']) {
    await page.getByRole('button', { name: new RegExp(role, 'i') }).waitFor();
  }

  console.log('2. El cliente inicia sesión y usa el token local');
  await page.getByRole('button', { name: /Cliente/i }).click();
  await page.waitForURL('**/panel');
  const clientToken = await tokenOf(page);
  assert.ok(clientToken, 'El token local debe guardarse en sessionStorage');
  const client = await page.evaluate(
    async ({ apiUrl, token }) => {
      const response = await fetch(`${apiUrl}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      return { status: response.status, body: await response.json() };
    },
    { apiUrl: API_URL, token: clientToken },
  );
  assert.equal(client.status, 200);
  assert.equal(client.body.role, 'CLIENT');

  console.log('3. El cliente no entra a la mesa de empresa');
  await page.goto(`${APP_URL}/empresa`);
  await page.getByRole('heading', { name: /mesa de trabajo es para empresas/i }).waitFor();

  console.log('4. La empresa inicia sesión con su propia identidad');
  await page.evaluate((key) => sessionStorage.removeItem(key), LOCAL_TOKEN_KEY);
  await page.goto(`${APP_URL}/ingresar`);
  await page.getByRole('button', { name: /Empresa/i }).click();
  await page.waitForURL('**/empresa');
  const companyToken = await tokenOf(page);
  assert.ok(companyToken, 'La empresa debe tener un token local');
  const company = await page.evaluate(
    async ({ apiUrl, token }) => {
      const response = await fetch(`${apiUrl}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      return { status: response.status, body: await response.json() };
    },
    { apiUrl: API_URL, token: companyToken },
  );
  assert.equal(company.body.role, 'COMPANY');

  console.log('5. La administración también puede iniciar sesión');
  await page.evaluate((key) => sessionStorage.removeItem(key), LOCAL_TOKEN_KEY);
  await page.goto(`${APP_URL}/ingresar`);
  await page.getByRole('button', { name: /Administración/i }).click();
  await page.waitForURL('**/perfil');
  const admin = await page.evaluate(
    async ({ apiUrl, token }) => {
      const response = await fetch(`${apiUrl}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      return { status: response.status, body: await response.json() };
    },
    { apiUrl: API_URL, token: await tokenOf(page) },
  );
  assert.equal(admin.body.role, 'ADMIN');

  console.log('6. Una ruta protegida sin sesión redirige al acceso');
  const anonymous = await browser.newContext();
  const anonymousPage = await anonymous.newPage();
  await anonymousPage.goto(`${APP_URL}/panel`);
  await anonymousPage.waitForURL(/\/ingresar/);
  await anonymous.close();

  await browser.close();
  console.log('Flujo de autenticación local completado.');
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
