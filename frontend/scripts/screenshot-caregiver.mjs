import puppeteer from "puppeteer-core";

const BASE = "http://127.0.0.1:8000";
const OUT = "/downloads";

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
  defaultViewport: { width: 1440, height: 900, deviceScaleFactor: 2 },
});
const page = await browser.newPage();
await page.goto(`${BASE}/login`, { waitUntil: "networkidle2" });
await page.type("#email", "caregiver@demo.frostcare.app");
await page.type("#password", "FrostCare-Demo-2027");
await Promise.all([page.click("button[type=submit]"), page.waitForFunction(() => location.pathname !== "/login", { timeout: 15000 })]);
await page.goto(`${BASE}/caregiver`, { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1500));
await page.screenshot({ path: `${OUT}/frostcare-caregiver-portal-en.png` });
console.log("caregiver ok");
await browser.close();
