import { expect, test } from "@playwright/test";
import { open, pdf, signIn } from "./helpers";

const stamp = Date.now();

test("a wrong password is refused and private pages send visitors to sign in", async ({ browser }) => {
  const page = await open(browser);
  await page.goto("/admin/dashboard");
  await page.waitForURL("**/auth/login");
  await page.getByLabel("Email").fill("admin@ensurevault.com");
  await page.getByLabel("Password").fill("anything");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("Wrong email or password.")).toBeVisible();
});

test("a new customer signs up, gets verified, buys a policy, pays and claims", async ({ browser }) => {
  test.setTimeout(60_000);
  const admin = await open(browser);
  await signIn(admin, "admin@ensurevault.com");
  await admin.goto("/admin/agents/create");
  const agentEmail = `agent${stamp}@ensurevault.com`;
  await admin.getByLabel("Full name").fill("Tara Bose");
  await admin.getByLabel("Email").fill(agentEmail);
  await admin.getByLabel("Region").fill("Goa");
  await admin.getByLabel("Commission rate (%)").fill("10");
  await admin.getByRole("button", { name: "Create account" }).click();
  const temporary = await admin.getByTestId("temporary-password").innerText();

  // The new agent has the fewest customers, so the next sign-up goes to them.
  const agent = await open(browser);
  await signIn(agent, agentEmail, temporary);
  await agent.waitForURL("**/account/password");
  await agent.getByLabel("Temporary password").fill(temporary);
  await agent.getByLabel("New password").fill("taras-password");
  await agent.getByRole("button", { name: "Save password" }).click();
  await agent.waitForURL("**/agent/dashboard");

  const customer = await open(browser);
  await customer.goto("/auth/register");
  await customer.getByLabel("Full name").fill("Asha Rao");
  await customer.getByLabel("Email").fill(`asha${stamp}@email.com`);
  await customer.getByLabel("Password", { exact: true }).fill("ashas-password");
  await customer.getByLabel("Password again").fill("ashas-password");
  await customer.getByRole("button", { name: "Create account" }).click();
  await customer.getByRole("link", { name: "Upload an identity document" }).click();
  await customer.getByLabel("File").setInputFiles({ name: "pan.pdf", mimeType: "application/pdf", buffer: pdf("Name: Asha Rao") });
  await customer.getByRole("button", { name: "Send for checking" }).click();
  await expect(customer.getByText("Being checked", { exact: true })).toBeVisible();

  await agent.reload();
  await agent.getByRole("button", { name: "Verify" }).click();
  await expect(agent.getByText("Asha Rao is verified.")).toBeVisible();

  await customer.goto("/customer/policies/request");
  await customer.getByText("Health", { exact: true }).click();
  await expect(customer.getByText("₹5,000 a year")).toBeVisible();
  await customer.getByRole("button", { name: "Send request" }).click();
  await customer.waitForURL("**/customer/policies");

  await agent.reload();
  await agent.getByRole("button", { name: "Approve" }).click();
  await expect(agent.getByText("Approved. Cover starts once they pay.")).toBeVisible();

  await customer.goto("/customer/dashboard");
  await customer.getByRole("button", { name: "Pay health premium" }).click();
  await customer.getByLabel("Test card").selectOption({ index: 1 });
  await customer.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(customer.getByText("The card was declined.")).toBeVisible();
  await customer.getByLabel("Test card").selectOption({ index: 0 });
  await customer.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(customer.getByText("Nothing to pay. You're up to date.")).toBeVisible();

  await customer.getByRole("link", { name: "Make a claim" }).click();
  await customer.getByLabel("Policy", { exact: true }).selectOption({ index: 1 });
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
  await customer.getByLabel("When it happened").fill(today);
  await customer.getByLabel("What happened").fill("Slipped on the stairs and hurt my ankle.");
  await customer.getByLabel("Amount you're claiming (₹)").fill("600000");
  await customer.getByRole("button", { name: "Send claim" }).click();
  await expect(customer.getByText("Add at least one document or photo.")).toBeVisible();
  const scan = (n: number) => ({ name: `scan${n}.pdf`, mimeType: "application/pdf", buffer: Buffer.concat([pdf(`Scan ${n}`), Buffer.alloc(4_900_000, n)]) });
  await customer.getByLabel("Evidence files").setInputFiles([
    { name: "bill.pdf", mimeType: "application/pdf", buffer: pdf("Patient: Asha Rao", "Total: Rs. 4,000") },
    ...[1, 2, 3, 4].map(scan), // the largest claim we accept
  ]);
  await customer.getByRole("button", { name: "Send claim" }).click();
  await expect(customer.getByText("This policy has ₹5,00,000 of cover left.")).toBeVisible();
  await customer.getByLabel("Amount you're claiming (₹)").fill("4000");
  await customer.getByRole("button", { name: "Send claim" }).click();
  await customer.waitForURL("**/customer/claims");
  await expect(customer.getByText("Slipped on the stairs")).toBeVisible();
});

test("the claims manager reviews a clean claim and a suspicious one", async ({ browser }) => {
  const page = await open(browser);
  await signIn(page, "manager@ensurevault.com");

  await page.getByRole("button", { name: /Amit Patel/ }).click();
  const opened = page.waitForEvent("popup");
  await page.getByRole("link", { name: /Repair Estimate/ }).click();
  await (await opened).close();
  await page.getByRole("button", { name: "Review this claim" }).click();
  await expect(page.getByText("Every check passed")).toBeVisible();
  await page.getByRole("button", { name: "Approve and pay" }).click();
  await expect(page.getByText(/Claim #\d+ approved/)).toBeVisible();

  await page.getByRole("button", { name: /Vikram Joshi/ }).click();
  await page.getByRole("button", { name: "Review this claim" }).click();
  await expect(page.getByText("High risk", { exact: true })).toBeVisible();
  await expect(page.getByText("Document used before", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve and pay" })).toBeDisabled();
  await page.getByLabel(/Reason or note/).fill("This bill was already used for another claim.");
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByText(/Claim #\d+ rejected/)).toBeVisible();

  const admin = await open(browser);
  await signIn(admin, "admin@ensurevault.com");
  await admin.getByRole("link", { name: "Activity" }).click();
  await expect(admin.getByText(/rejected claim #\d+/).first()).toBeVisible();

  const customer = await open(browser);
  await signIn(customer, "vikram.joshi@email.com");
  await customer.goto("/customer/claims");
  await expect(customer.getByText("This bill was already used for another claim.")).toBeVisible();
});

const PAGES: Record<string, string[]> = {
  "amit.patel@email.com": ["/customer/dashboard", "/customer/policies", "/customer/policies/1", "/customer/policies/request", "/customer/claims", "/customer/claims/new", "/customer/beneficiaries", "/customer/profile", "/premium-calculator"],
  "rajesh.sharma@ensurevault.com": ["/agent/dashboard", "/premium-calculator"],
  "manager@ensurevault.com": ["/manager/dashboard"],
  "admin@ensurevault.com": ["/admin/dashboard", "/admin/policies/active", "/admin/policies/create", "/admin/agents/create", "/admin/claims-managers/create", "/admin/audit"],
};

test("every page loads and fits a phone", async ({ browser }) => {
  test.setTimeout(60_000);
  for (const [email, paths] of Object.entries(PAGES)) {
    const page = await open(browser, { width: 390, height: 844 });
    await signIn(page, email);
    for (const path of paths) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 }), path).toBeVisible();
      expect.soft(new URL(page.url()).pathname, path).toBe(path);
      const extra = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect.soft(extra, `${path} is wider than the screen`).toBeLessThanOrEqual(0);
    }
    await page.context().close();
  }
});
