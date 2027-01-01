import { expect, type Browser, type Page } from "@playwright/test";

export const DEMO_PASSWORD = "EnsureVault-Demo";

/** A one-page PDF with real text, like the ones in the demo data. */
export function pdf(...lines: string[]): Buffer {
  const body = `BT /F1 13 Tf 60 780 Td 22 TL ${lines.map((l) => `(${l}) Tj T*`).join(" ")} ET`;
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${body.length} >>\nstream\n${body}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let out = "%PDF-1.4\n";
  const offsets = objects.map((o, i) => {
    const at = out.length;
    out += `${i + 1} 0 obj\n${o}\nendobj\n`;
    return at;
  });
  const xref = out.length;
  out += `xref\n0 6\n0000000000 65535 f \n${offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("")}`;
  return Buffer.from(`${out}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
}

/** Opens a separate browser session and fails the test if any page breaks. */
export async function open(browser: Browser, size?: { width: number; height: number }): Promise<Page> {
  const page = await (await browser.newContext(size && { viewport: size })).newPage();
  page.on("pageerror", (e) => expect.soft(e.message, "page error").toBe(""));
  page.on("response", (r) => expect.soft(r.status(), r.url()).toBeLessThan(500));
  return page;
}

export async function signIn(page: Page, email: string, password = DEMO_PASSWORD) {
  await page.goto("/auth/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL((u) => !u.pathname.startsWith("/auth"));
}
