import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { day, money } from "@/lib/format";
import { claimFormSchema, fileProblem } from "@/lib/validators";

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  const answer = (status: number, body: string) => vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body, { status })));

  it("returns the data", async () => {
    answer(200, '{"data":[1]}');
    expect(await api("/x")).toEqual([1]);
  });

  it("shows the server's message, or a plain one when there isn't any", async () => {
    answer(409, '{"detail":"Already paid."}');
    await expect(api("/x")).rejects.toThrow("Already paid.");
    answer(502, "<html>");
    await expect(api("/x")).rejects.toThrow("Something went wrong");
  });
});

it("formats rupees and calendar days", () => {
  expect(money(125000)).toBe("₹1,25,000");
  expect(money(8280.5)).toBe("₹8,280.5");
  expect(day("2026-06-10")).toBe("10 Jun 2026");
});

describe("claim form", () => {
  const good = { policy_id: "1", incident_date: "2020-01-01", claim_amount: "250.50", description: "Fell off a ladder." };
  it("accepts a complete claim", () => expect(claimFormSchema.safeParse(good).success).toBe(true));
  it.each([{ claim_amount: "0" }, { claim_amount: "1e9" }, { claim_amount: "5.555" }, { incident_date: "2999-01-01" }, { description: "Fell" }, { policy_id: "" }])(
    "refuses %o",
    (bad) => expect(claimFormSchema.safeParse({ ...good, ...bad }).success).toBe(false),
  );
});

it("checks files before uploading", () => {
  expect(fileProblem(new File(["x"], "bill.PDF"))).toBe("");
  expect(fileProblem(new File(["x"], "bill.exe"))).toMatch(/isn't a PDF/);
  expect(fileProblem(new File([], "bill.pdf"))).toMatch(/empty/);
  expect(fileProblem(new File([new Uint8Array(5 * 1024 * 1024 + 1)], "bill.pdf"))).toMatch(/larger/);
});
