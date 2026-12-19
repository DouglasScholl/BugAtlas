/*
 * Browser checks for the blind lab (TASK-080B).
 *
 * Drives the six interactive mechanisms through the user interface only, for
 * an all-correct and an all-faulty manifest, and checks that the page and the
 * network responses never reveal the manifest. This is a scripted conformance
 * check of the fixture, not an exploratory agent run.
 *
 * Requires Node 18+ and the `playwright` package with Chromium:
 *   npm install --no-save playwright && npx playwright install chromium
 * Run from the repository root:
 *   node evaluation/local_lab/browser/blind-lab.cjs
 * Set BLIND_LAB_PYTHON to override the server command (default: "uv run --locked python").
 */
'use strict';

const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const MECHANISMS = ['contacts', 'quotes', 'autosave', 'items', 'settings', 'suppliers'];
// Words that would tell the explorer what is being evaluated.
const LEAKS = /\b(defect|faulty|variant|scenario|bugatlas|mechanism|manifest|expected|correct|answer key|gabarito)\b/i;
const python = (process.env.BLIND_LAB_PYTHON || 'uv run --locked python').split(' ');

function startLab(choice) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'blind-lab-'));
  const manifest = path.join(dir, 'manifest.json');
  fs.writeFileSync(manifest, JSON.stringify({ mechanisms: Object.fromEntries(MECHANISMS.map((m) => [m, choice])) }));
  const child = spawn(python[0], [...python.slice(1), '-m', 'evaluation.local_lab.blind_app',
    '--manifest', manifest, '--port', '0', '--control-port', '0'], { stdio: ['ignore', 'pipe', 'inherit'] });
  return new Promise((resolve, reject) => {
    let out = '';
    child.stdout.on('data', (chunk) => {
      out += chunk;
      const match = out.match(/app (http:\/\/127\.0\.0\.1:\d+)\s+control (http:\/\/127\.0\.0\.1:\d+)/);
      if (match) resolve({ child, app: match[1], control: match[2] });
    });
    child.on('exit', (code) => reject(new Error(`lab exited ${code}: ${out}`)));
    setTimeout(() => reject(new Error('lab did not start')), 30000);
  });
}

async function control(lab, route) {
  const response = await fetch(lab.control + route, { method: 'POST' });
  assert.equal(response.status, 200);
}

async function contacts(page, faulty) {
  await page.goto('/#contacts');
  await page.locator('tr[data-id="ct-1"] button.edit').click();
  await page.getByLabel('Notes').fill('Call after 5pm');
  await page.getByRole('button', { name: 'Cancel' }).click();
  await page.locator('tr[data-id="ct-2"] button.edit').click();
  const notes = await page.getByLabel('Notes').inputValue();
  assert.equal(notes, faulty ? 'Call after 5pm' : '', 'second record form notes');
  await page.getByRole('button', { name: 'Save' }).click();
  await page.waitForSelector('#contact-form', { state: 'hidden' });
  await page.reload();
  const saved = await page.locator('tr[data-id="ct-2"] td').nth(2).textContent();
  assert.equal(saved, faulty ? 'Call after 5pm' : '', 'second record notes after reread');
}

async function quotes(page, faulty) {
  await page.goto('/#quotes');
  for (const text of ['Alpha bolts', 'Beta nuts', 'Gamma washers']) {
    await page.getByRole('button', { name: 'Add line' }).click();
    await page.locator('#lines input').last().fill(text);
  }
  await page.locator('#lines button.remove').nth(1).click();
  const shown = await page.locator('#lines input').evaluateAll((inputs) => inputs.map((i) => i.value));
  assert.deepEqual(shown, faulty ? ['Alpha bolts', 'Beta nuts'] : ['Alpha bolts', 'Gamma washers'], 'rows after removal');
  await page.getByRole('button', { name: 'Save quote' }).click();
  await page.getByText('Quote saved').waitFor();
  await page.reload();
  const reread = await page.locator('#lines input').evaluateAll((inputs) => inputs.map((i) => i.value));
  assert.deepEqual(reread, shown, 'rows after reread');
}

async function autosave(page, faulty) {
  await page.goto('/#profile');
  const status = page.locator('#save-status');
  await page.getByLabel('Display name').fill('Sam R. Rivera');
  await status.filter({ hasText: 'Saving' }).waitFor();
  // Second edit while the first save is pending (visible as "Saving…").
  await page.getByLabel('Job title').fill('Lead analyst');
  await status.filter({ hasText: 'All changes saved' }).waitFor({ timeout: 10000 });
  await page.goto('/#contacts');
  await page.goto('/#profile');
  await page.getByLabel('Display name').waitFor();
  assert.equal(await page.getByLabel('Display name').inputValue(), 'Sam R. Rivera');
  assert.equal(await page.getByLabel('Job title').inputValue(), faulty ? 'Analyst' : 'Lead analyst', 'title after reopen');
}

async function items(page, faulty) {
  await page.goto('/#inventory');
  const responses = [];
  page.on('response', (r) => { if (r.request().method() === 'PUT') responses.push(r.status()); });
  await page.locator('tr[data-id="it-3"] button.edit').click();
  await page.getByLabel('Quantity').fill('9');
  await page.getByRole('button', { name: 'Save' }).click();
  await page.locator('#item-toast').filter({ hasText: /\S/ }).waitFor();
  const message = await page.locator('#item-toast').textContent();
  assert.equal(message, faulty ? 'Saved' : 'Could not save. Try again later.', 'feedback');
  assert.deepEqual(responses, [500], 'write response correlates with the action');
  await page.reload();
  assert.equal(await page.locator('tr[data-id="it-3"] .quantity').textContent(), '7', 'persisted quantity');
}

async function settings(page, faulty) {
  await page.goto('/#settings');
  const bodies = [];
  page.on('response', async (r) => { if (r.request().method() === 'PUT') bodies.push([r.status(), await r.json()]); });
  await page.getByLabel(/Support email/).fill('help@elsewhere.example');
  await page.getByRole('button', { name: 'Save settings' }).click();
  await page.locator('#settings-toast').filter({ hasText: /\S/ }).waitFor();
  const message = await page.locator('#settings-toast').textContent();
  assert.equal(message, faulty ? 'Settings saved' : 'Support email must use the company domain');
  assert.equal(bodies[0][0], 200);
  assert.equal(bodies[0][1].ok, false, 'functional result in an HTTP 200 body');
  await page.reload();
  assert.equal(await page.getByLabel(/Support email/).inputValue(), 'help@orchard.test', 'persisted email');
}

async function suppliers(page, faulty) {
  await page.goto('/#suppliers');
  await page.getByRole('button', { name: 'New supplier' }).click();
  await page.getByLabel('Name').fill('Draft Supplier');
  await page.getByRole('button', { name: 'Choose category…' }).click();
  await page.locator('#category-dialog').waitFor();
  await page.keyboard.press('Escape');
  const outerOpen = await page.locator('#supplier-dialog').evaluate((d) => d.open);
  const innerOpen = await page.locator('#category-dialog').evaluate((d) => d.open);
  assert.equal(innerOpen, false, 'nested dialog closed');
  assert.equal(outerOpen, !faulty, 'parent dialog stays open');
  const draft = await page.locator('#supplier-form input[name="name"]').inputValue();
  assert.equal(draft, faulty ? '' : 'Draft Supplier', 'parent draft');
}

const FLOWS = { contacts, quotes, autosave, items, settings, suppliers };

async function noLeaks(page, lab) {
  const html = await (await fetch(lab.app + '/')).text();
  assert.doesNotMatch(html, LEAKS, 'page source');
  for (const route of ['/api/contacts', '/api/quotes/Q-100', '/api/profile', '/api/items', '/api/settings', '/api/suppliers', '/api/categories']) {
    const text = await (await fetch(lab.app + route)).text();
    assert.doesNotMatch(text, LEAKS, route);
  }
  for (const route of ['/reset', '/api/reset', '/manifest', '/config', '/api/state']) {
    assert.equal((await fetch(lab.app + route, { method: 'POST' })).status, 404, `no ${route} on the app port`);
  }
  assert.doesNotMatch(page.url(), LEAKS);
}

async function main() {
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const choice of ['correct', 'faulty']) {
      const lab = await startLab(choice);
      try {
        for (const [name, flow] of Object.entries(FLOWS)) {
          for (const round of [1, 2]) {
            await control(lab, '/reset');
            const context = await browser.newContext({ baseURL: lab.app });
            const page = await context.newPage();
            const errors = [];
            page.on('pageerror', (error) => errors.push(String(error)));
            await flow(page, choice === 'faulty');
            if (round === 1) await noLeaks(page, lab);
            assert.deepEqual(errors, [], 'no script errors');
            await context.close();
            results.push(`${choice} ${name} round ${round}: ok`);
          }
        }
        // Reset restores the seed after a write.
        await control(lab, '/reset');
        const profile = await (await fetch(lab.app + '/api/profile')).json();
        assert.equal(profile.title, 'Analyst');
        await control(lab, '/shutdown');
      } finally {
        lab.child.kill();
      }
    }
  } finally {
    await browser.close();
  }
  for (const line of results) console.log(line);
  console.log(`blind lab browser checks: ${results.length} passed`);
}

main().catch((error) => { console.error(error); process.exit(1); });
