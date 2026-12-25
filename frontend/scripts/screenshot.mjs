import puppeteer from "puppeteer-core";

const BASE = "http://127.0.0.1:8000";
const OUT = "/downloads";

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=2"],
  defaultViewport: { width: 1440, height: 900, deviceScaleFactor: 2 },
});

const page = await browser.newPage();
page.on("console", (msg) => { if (msg.type() === "error") console.log("console-error:", msg.text()); });

await page.goto(`${BASE}/login`, { waitUntil: "networkidle2" });
await page.type("#email", "patient@demo.frostcare.app");
await page.type("#password", "FrostCare-Demo-2027");
await Promise.all([page.click("button[type=submit]"), page.waitForFunction(() => location.pathname === "/", { timeout: 15000 })]);
await page.waitForSelector("main h1", { timeout: 15000 });
await new Promise((r) => setTimeout(r, 1200));
await page.screenshot({ path: `${OUT}/frostcare-patient-dashboard-en.png` });
console.log("dashboard-en ok");

await page.goto(`${BASE}/instructions`, { waitUntil: "networkidle2" });
await page.waitForSelector("button", { timeout: 15000 });
for (const chip of await page.$$("button")) {
  const text = await page.evaluate((el) => el.textContent?.trim(), chip);
  if (text === "Chemotherapy cycle 3 instructions") { await chip.click(); await new Promise((r) => setTimeout(r, 700)); break; }
}
const buttons = await page.$$("button");
for (const button of buttons) {
  const text = await page.evaluate((el) => el.textContent?.trim(), button);
  if (text && text.startsWith("Explain this simply")) { await button.click(); break; }
}
await page.waitForFunction(() => document.body.innerText.includes("AI-generated"), { timeout: 20000 }).catch(() => console.log("explain wait timed out"));
await new Promise((r) => setTimeout(r, 1500));
await page.screenshot({ path: `${OUT}/frostcare-ai-explainer-en.png` });
console.log("explainer-en ok");

const langButton = await page.$('button[aria-label="Switch to Arabic"]');
if (langButton) {
  await langButton.click();
  await new Promise((r) => setTimeout(r, 800));
  await page.goto(`${BASE}/`, { waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 1500));
  await page.screenshot({ path: `${OUT}/frostcare-patient-dashboard-ar.png` });
  console.log("dashboard-ar ok");
}

// back to English for the remaining captures
for (const b of await page.$$("button")) {
  const text = await page.evaluate((el) => el.textContent?.trim(), b);
  if (text === "English") { await b.click(); await new Promise((r) => setTimeout(r, 800)); break; }
}

await page.goto(`${BASE}/appointments`, { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
await page.screenshot({ path: `${OUT}/frostcare-appointments-en.png` });
console.log("appointments ok");

await page.goto(`${BASE}/symptoms`, { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
await page.screenshot({ path: `${OUT}/frostcare-symptoms-en.png` });
console.log("symptoms ok");

await page.goto(`${BASE}/readiness`, { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
await page.screenshot({ path: `${OUT}/frostcare-readiness-en.png` });
console.log("readiness ok");

await page.goto(`${BASE}/tasks`, { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
await page.screenshot({ path: `${OUT}/frostcare-tasks-en.png` });
console.log("tasks ok");

await browser.close();
