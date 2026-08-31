import { mkdir, readFile } from "node:fs/promises";
import path from "node:path";
import { chromium, type Browser, type BrowserContext, type ConsoleMessage, type Locator, type Page } from "playwright";
import { config } from "./config.js";
import { validateBrowserUrl } from "./security.js";

interface BrowserLogEntry {
  timestamp: string;
  type: string;
  text: string;
  location?: string;
}

interface NetworkErrorEntry {
  timestamp: string;
  type: "requestfailed" | "http" | "navigation";
  url: string;
  detail: string;
}

const MAX_BUFFER_ENTRIES = 500;

class BrowserManager {
  private browser: Browser | undefined;
  private context: BrowserContext | undefined;
  private page: Page | undefined;
  private readonly consoleEntries: BrowserLogEntry[] = [];
  private readonly networkErrors: NetworkErrorEntry[] = [];

  private pushConsole(entry: BrowserLogEntry): void {
    this.consoleEntries.push(entry);
    if (this.consoleEntries.length > MAX_BUFFER_ENTRIES) this.consoleEntries.shift();
  }

  private pushNetwork(entry: NetworkErrorEntry): void {
    this.networkErrors.push(entry);
    if (this.networkErrors.length > MAX_BUFFER_ENTRIES) this.networkErrors.shift();
  }

  private attachListeners(page: Page): void {
    page.on("console", (message: ConsoleMessage) => {
      if (!["log", "warning", "error"].includes(message.type())) return;
      const location = message.location();
      this.pushConsole({
        timestamp: new Date().toISOString(),
        type: message.type() === "warning" ? "warn" : message.type(),
        text: message.text(),
        location: location.url ? `${location.url}:${location.lineNumber}:${location.columnNumber}` : undefined,
      });
    });
    page.on("requestfailed", (request) => {
      this.pushNetwork({
        timestamp: new Date().toISOString(),
        type: "requestfailed",
        url: request.url(),
        detail: request.failure()?.errorText ?? "Fallo de red desconocido",
      });
    });
    page.on("response", (response) => {
      if (response.status() >= 400) {
        this.pushNetwork({
          timestamp: new Date().toISOString(),
          type: "http",
          url: response.url(),
          detail: `HTTP ${response.status()} ${response.statusText()}`,
        });
      }
    });
  }

  private async ensurePage(): Promise<Page> {
    if (this.page && !this.page.isClosed()) return this.page;
    this.browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
    this.context = await this.browser.newContext({ viewport: { width: 1440, height: 1000 } });
    this.page = await this.context.newPage();
    this.attachListeners(this.page);
    return this.page;
  }

  async open(rawUrl: string): Promise<{ url: string; title: string; status: number | null }> {
    const url = validateBrowserUrl(rawUrl);
    const page = await this.ensurePage();
    try {
      const response = await page.goto(url.toString(), { waitUntil: "domcontentloaded", timeout: 45_000 });
      validateBrowserUrl(page.url());
      return { url: page.url(), title: await page.title(), status: response?.status() ?? null };
    } catch (error) {
      this.pushNetwork({
        timestamp: new Date().toISOString(),
        type: "navigation",
        url: rawUrl,
        detail: error instanceof Error ? error.message : String(error),
      });
      throw error;
    }
  }

  async getPage(): Promise<{ url: string; title: string; visibleText: string; accessibility: string }> {
    const page = await this.ensurePage();
    const body = page.locator("body");
    const [title, visibleText, accessibility] = await Promise.all([
      page.title(),
      body.innerText({ timeout: 10_000 }),
      body.ariaSnapshot({ timeout: 10_000 }),
    ]);
    return {
      url: page.url(),
      title,
      visibleText: visibleText.slice(0, 50_000),
      accessibility: accessibility.slice(0, 50_000),
    };
  }

  private async firstVisible(candidates: Locator[]): Promise<Locator> {
    for (const candidate of candidates) {
      const first = candidate.first();
      if ((await first.count()) > 0 && (await first.isVisible())) return first;
    }
    throw new Error("No se encontró un elemento visible con los criterios indicados");
  }

  async click(input: { role?: string; name?: string; text?: string; label?: string; exact?: boolean }): Promise<void> {
    const page = await this.ensurePage();
    const candidates: Locator[] = [];
    if (input.role) {
      candidates.push(page.getByRole(input.role as Parameters<Page["getByRole"]>[0], { name: input.name, exact: input.exact }));
    }
    if (input.label) candidates.push(page.getByLabel(input.label, { exact: input.exact }));
    if (input.text) candidates.push(page.getByText(input.text, { exact: input.exact }));
    if (!input.role && input.name) candidates.push(page.getByText(input.name, { exact: input.exact }));
    if (candidates.length === 0) throw new Error("Indica role/name, label o text");
    await (await this.firstVisible(candidates)).click();
  }

  async fill(label: string, value: string): Promise<void> {
    const page = await this.ensurePage();
    await page.getByLabel(label, { exact: false }).first().fill(value);
  }

  async press(key: string): Promise<void> {
    const page = await this.ensurePage();
    await page.keyboard.press(key);
  }

  async wait(input: { text?: string; label?: string; role?: string; name?: string; url?: string; timeoutMs?: number }): Promise<void> {
    const page = await this.ensurePage();
    const timeout = input.timeoutMs ?? 30_000;
    if (input.url) {
      await page.waitForURL(input.url, { timeout });
      return;
    }
    if (input.role) {
      await page.getByRole(input.role as Parameters<Page["getByRole"]>[0], { name: input.name }).first().waitFor({ state: "visible", timeout });
      return;
    }
    if (input.label) {
      await page.getByLabel(input.label).first().waitFor({ state: "visible", timeout });
      return;
    }
    if (input.text) {
      await page.getByText(input.text).first().waitFor({ state: "visible", timeout });
      return;
    }
    await page.waitForTimeout(timeout);
  }

  async screenshot(): Promise<{ path: string; name: string; data: string }> {
    const page = await this.ensurePage();
    await mkdir(config.screenshotDirectory, { recursive: true });
    const name = `alchify-${new Date().toISOString().replace(/[:.]/g, "-")}.png`;
    const screenshotPath = path.join(config.screenshotDirectory, name);
    await page.screenshot({ path: screenshotPath, fullPage: true });
    const data = (await readFile(screenshotPath)).toString("base64");
    return { path: screenshotPath, name, data };
  }

  console(): BrowserLogEntry[] {
    return [...this.consoleEntries];
  }

  network(): NetworkErrorEntry[] {
    return [...this.networkErrors];
  }

  async close(): Promise<void> {
    await this.context?.close().catch(() => undefined);
    await this.browser?.close().catch(() => undefined);
    this.page = undefined;
    this.context = undefined;
    this.browser = undefined;
  }
}

export const browserManager = new BrowserManager();
