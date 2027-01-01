import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Home from "@/app/page";
import Navbar from "@/components/Navbar";
import PaymentDialog from "@/components/PaymentDialog";
import ReviewPanel from "@/components/ReviewPanel";
import RoleGuard from "@/components/RoleGuard";
import { useAuth, type AuthUser } from "@/context/AuthContext";
import type { ClaimReview, Policy } from "@/lib/types";

const replace = vi.fn();
const router = { push: vi.fn(), replace };
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/customer/claims" }));
vi.mock("@/context/AuthContext", async (original) => ({ ...(await original<object>()), useAuth: vi.fn() }));

const person = (changes: Partial<AuthUser> = {}): AuthUser => ({
  user_id: 1, name: "Amit Patel", email: "amit@email.com", role: "customer", customer_id: 1, agent_id: null, must_change_password: false, ...changes,
});
const signedInAs = (user: AuthUser | null, loading = false) =>
  vi.mocked(useAuth).mockReturnValue({ user, loading, login: vi.fn(), logout: vi.fn(), refresh: vi.fn() });

beforeEach(() => vi.clearAllMocks());

describe("Navbar", () => {
  it("offers sign in to visitors", () => {
    signedInAs(null);
    render(<Navbar />);
    expect(screen.getByRole("link", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("shows customers their own links and marks the current page", () => {
    signedInAs(person());
    render(<Navbar />);
    expect(screen.getByRole("link", { name: "Claims" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("link", { name: "Activity" })).toBeNull();
  });
});

describe("RoleGuard", () => {
  const page = () => <RoleGuard roles={["admin"]}>secret</RoleGuard>;

  it.each([
    ["visitors to sign in", null, "/auth/login"],
    ["agents to their own dashboard", person({ role: "agent" }), "/agent/dashboard"],
    ["people with a temporary password to change it", person({ role: "admin", must_change_password: true }), "/account/password"],
  ])("sends %s", (_, user, to) => {
    signedInAs(user);
    render(page());
    expect(screen.queryByText("secret")).toBeNull();
    expect(replace).toHaveBeenCalledWith(to);
  });

  it("lets the right role in, and waits while it's unsure", () => {
    signedInAs(null, true);
    const { rerender } = render(page());
    expect(replace).not.toHaveBeenCalled();
    signedInAs(person({ role: "admin" }));
    rerender(page());
    expect(screen.getByText("secret")).toBeInTheDocument();
  });
});

it("sends signed-in people from the home page to their dashboard", () => {
  signedInAs(person({ role: "claims_manager" }));
  render(<Home />);
  expect(screen.getByRole("link", { name: /dashboard/i })).toHaveAttribute("href", "/manager/dashboard");
});

it("explains a claim review and says a person decides", () => {
  const review: ClaimReview = {
    risk_score: 50, risk_level: "HIGH", summary: "Look closer.", ai_status: "not_configured", created_at: "",
    signals: [{ code: "reused_document", label: "Document used before", detail: "Sent with claim #1.", points: 50 }],
    readings: [{ name: "a.png", doc_type: "Medical Bill", read_by: "nobody", amounts: [], dates: [], names_customer: false }],
  };
  render(<ReviewPanel review={review} />);
  expect(screen.getByText("High risk")).toBeInTheDocument();
  expect(screen.getByText("Document used before")).toBeInTheDocument();
  expect(screen.getByText(/The decision is yours/)).toBeInTheDocument();
});

describe("PaymentDialog", () => {
  const policy = { policy_id: 3, type_name: "Home", premium_amount: 8280 } as Policy;
  const reply = (status: number, body: object) => new Response(JSON.stringify(body), { status });
  const keys = (fetchMock: ReturnType<typeof vi.fn>) => fetchMock.mock.calls.map((c) => JSON.parse(c[1].body).idempotency_key);

  beforeEach(() => {
    HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
  });

  it("reuses the payment key after a lost answer, and changes it after a decline", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("offline"))
      .mockResolvedValueOnce(reply(402, { detail: "The card was declined." }))
      .mockResolvedValueOnce(reply(200, { data: {} }));
    vi.stubGlobal("fetch", fetchMock);
    const onPaid = vi.fn();
    render(<PaymentDialog policy={policy} onClose={vi.fn()} onPaid={onPaid} />);
    const pay = () => userEvent.click(screen.getByRole("button", { name: /^Pay/ }));

    await pay();
    expect(await screen.findByText(/Can't reach the server/)).toBeInTheDocument();
    await pay();
    expect(await screen.findByText("The card was declined.")).toBeInTheDocument();
    expect(onPaid).not.toHaveBeenCalled();
    await pay();
    await vi.waitFor(() => expect(onPaid).toHaveBeenCalledOnce());
    const [first, second, third] = keys(fetchMock);
    expect(first).toBe(second);
    expect(third).not.toBe(second);
  });
});
