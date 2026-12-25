import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";
import { CloudCompute } from "./cloud-compute";

describe("Cloud compute", () => {
  it("shows stale assignments and links to the original thread", async () => {
    const thread = "01234567-1234-4234-8234-012345678901";
    server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
      status: "stale", checked: "2026-12-01T00:00:00Z",
      accounts: [{ alias: "worker", workspace: "group", plan: "team", slots: 2, busy: 1,
        state: "limited", workloads: ["build"], windows: [] }],
      jobs: [{ id: "run-1", workload: "build", revision: "a".repeat(40), seat: "worker",
        state: "unknown", created: "2026-12-01T00:00:00Z", receipt: null, thread }],
    })));
    renderWithProviders(<CloudCompute />);
    (await screen.findByText("Last known status")).click();
    expect(screen.getByText("Needs reconciliation")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "run-1" })).toHaveAttribute("href", `https://chatgpt.com/local/${thread}`);
  });
  it("reports an initial status request failure without cached data", async () => {
    server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.error()));
    renderWithProviders(<CloudCompute />);
    expect(await screen.findByText("Status unavailable")).toBeInTheDocument();
  });
  it("shows a configured but unavailable source", async () => {
    server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
      status: "unavailable", checked: null, accounts: [], jobs: [],
    })));
    renderWithProviders(<CloudCompute />);
    expect(await screen.findByText("Status unavailable")).toBeInTheDocument();
  });
});

it("cancels a pending approval and clears the private prompt", async () => {
  const { userEvent } = await import("@testing-library/user-event");
  const user = userEvent.setup();
  const actions: string[] = [];
  server.use(
    http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
      status: "current", checked: null, jobs: [],
      accounts: [{ alias: "signin-lb-test", workspace: "team", plan: "team", slots: 2, busy: 0,
        state: "unavailable", enrollment: "connect", qualified: false, workloads: [], windows: [] }],
    })),
    http.post("/api/dashboard/cloud-compute/enrollment", async ({ request }) => {
      const body = await request.json() as { action: string };
      actions.push(body.action);
      if (actions.length === 2) return HttpResponse.json({ state: "unavailable" });
      return HttpResponse.json(body.action === "connect" ?
        { state: "pending", handle: "a".repeat(64), code: "TEST-ONLY" } : { state: "cancelled" });
    }),
  );
  renderWithProviders(<CloudCompute />);
  await user.click(await screen.findByRole("button", { name: "Connect" }));
  await user.click(await screen.findByRole("button", { name: "Get sign-in code" }));
  expect(await screen.findByText("TEST-ONLY")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Cancel sign-in" }));
  expect(await screen.findByText(/Retrying the same sign-in/)).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Cancel sign-in" }));
  await screen.findByRole("button", { name: "Connect" });
  expect(actions).toEqual(["connect", "cancel", "cancel"]);
  expect(screen.queryByText("TEST-ONLY")).toBeNull();
});

it("shows usable slots independently of the template catalog", async () => {
  server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
    status: "current", checked: null, jobs: [],
    accounts: [[], ["repo-specific-test"]].map((workloads, index) => ({
      alias: "seat-" + index, workspace: "team", plan: "team", slots: 2, busy: index,
      state: "ready", qualified: true, workloads, windows: [],
    })),
  })));
  renderWithProviders(<CloudCompute />);
  expect(await screen.findByText(/3 available slots/)).toBeVisible();
  expect(screen.queryByText(/repo-specific-test|Eligible for/)).toBeNull();
});

it("links only re-auth accounts and suppresses outdated Connect actions", async () => {
  const seat = { workspace: "team", plan: "team", slots: 2, busy: 0, state: "ready",
    enrollment: "connect", qualified: false, windows: [], lbStatus: "reauth_required" };
  server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
    status: "current", checked: null, jobs: [], accounts: [
      { ...seat, alias: "one", accountLabel: "Example", reauthAccountId: "one+two&three" },
      { ...seat, alias: "two", workspace: "other", accountLabel: "Example", reauthAccountId: "second" },
      { ...seat, alias: "three", enrollment: "held", lbStatus: "rate_limited" },
    ],
  })));
  renderWithProviders(<CloudCompute />);
  const banner = await screen.findByRole("alert");
  expect(banner.querySelectorAll("a")).toHaveLength(2);
  expect(screen.getByRole("link", { name: "Example · team" })).toHaveAttribute("href", "/accounts?selected=one%2Btwo%26three");
  expect(screen.getByRole("link", { name: "Example · other" })).toHaveAttribute("href", "/accounts?selected=second");
  expect(screen.getAllByText("Re-auth required")).toHaveLength(2);
  expect(screen.getByText(/Rate limited/)).toBeVisible();
  expect(screen.queryByRole("button", {name: "Connect"})).toBeNull();
});

it("does not suggest re-authentication for quota or policy holds", async () => {
  server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
    status: "current", checked: null, jobs: [],
    accounts: ["rate_limited", "quota_exceeded", "paused", null].map((lbStatus, i) => ({
      alias: "seat-" + i, workspace: "team", plan: "team", slots: 2, busy: 0, state: "limited",
      enrollment: "held", windows: [], lbStatus,
    })),
  })));
  renderWithProviders(<CloudCompute />);
  expect(await screen.findByText(/Quota exhausted/)).toBeVisible();
  expect(screen.getByText(/Paused in Accounts/)).toBeVisible();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText("Re-auth required")).toBeNull();
});

it("shows companion accounts and runner jobs without missing details", async () => {
  const created = "2026-12-01T00:00:00Z";
  const job = { revision: null, thread: null, created, started: null, finished: null, receipt: null };
  server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
    status: "current", checked: created,
    accounts: [{ alias: "builder", workspace: null, plan: null, slots: 2, busy: 1, state: "ready",
      enrollment: null, qualified: null, accountLabel: null, workspaceLabel: null, lbStatus: null,
      reauthAccountId: null, workloads: [], windows: [{ minutes: 10080, remaining: 61, reset: null }] }],
    jobs: [
      { ...job, id: "runner-1", workload: "github-runner", seat: "builder", state: "running" },
      { ...job, id: "task-1", workload: "agent-task", seat: null, state: "queued" },
    ],
  })));
  renderWithProviders(<CloudCompute />);
  expect(await screen.findByText("1 available slots · 1 running · 1 queued")).toBeVisible();
  const card = screen.getByText("builder", { selector: "strong" }).closest(".bg-card")!;
  expect([...card.querySelectorAll("p")].map((line) => line.textContent)).toEqual([
    "ready · 1/2 slots reserved", "Weekly · 61% left",
  ]);
  const cells = (id: string) => [...screen.getByText(id).closest("tr")!.cells].map((cell) => cell.textContent);
  expect(cells("runner-1").slice(1, 4)).toEqual(["GitHub runner", "builder", "—"]);
  expect(cells("task-1").slice(1, 4)).toEqual(["Agent task", "Unassigned", "—"]);
  expect(screen.queryByRole("button")).toBeNull();
  expect(document.body).not.toHaveTextContent(/null|undefined/);
});

it("shows whether each task passed or failed", async () => {
  const created = "2026-12-01T00:00:00Z";
  const job = { workload: "agent-task", revision: null, seat: "builder", thread: null, created, state: "reported" };
  const receipt = { exit: 0, seconds: 134.1, tests: 417, skipped: 0, failed: 0 };
  server.use(http.get("/api/dashboard/cloud-compute", () => HttpResponse.json({
    status: "current", checked: created, accounts: [],
    jobs: [
      { ...job, id: "good", receipt },
      { ...job, id: "bad-test", receipt: { ...receipt, exit: 1, failed: 2 } },
      { ...job, id: "bad-exit", receipt: { ...receipt, exit: 2 } },
      { ...job, id: "no-counts", receipt: null },
    ],
  })));
  renderWithProviders(<CloudCompute />);
  const result = async (id: string) => [...(await screen.findByText(id)).closest("tr")!.cells].at(-1)!.textContent;
  expect(await result("good")).toBe("Passed · 134.1s · exit 0 · 417 tests · 0 failed · 0 skipped");
  expect(await result("bad-test")).toMatch(/^Failed · /);
  expect(await result("bad-exit")).toMatch(/^Failed · /);
  expect(await result("no-counts")).toBe("—");
});
