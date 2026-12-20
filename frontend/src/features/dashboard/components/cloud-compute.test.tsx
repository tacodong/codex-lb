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
