import { screen } from "@testing-library/react";
import { Suspense } from "react";
import { expect, it, vi } from "vitest";

import { ApiKeysSection } from "@/features/api-keys/components/api-keys-section";
import { renderWithProviders } from "@/test/utils";

// Dialog code that never finishes loading.
vi.mock("@/features/api-keys/components/api-key-create-dialog", () => new Promise(() => {}));
vi.mock("@/features/api-keys/components/api-key-edit-dialog", () => new Promise(() => {}));

it("shows the section while its dialogs are still loading", async () => {
  renderWithProviders(
    <Suspense fallback="Page loading">
      <ApiKeysSection
        apiKeyAuthEnabled
        hideUpstreamQuotaFromApiKeys={false}
        onApiKeyAuthEnabledChange={vi.fn()}
        onHideUpstreamQuotaFromApiKeysChange={vi.fn()}
      />
    </Suspense>,
  );

  expect(await screen.findByText("Default key")).toBeVisible();
  expect(screen.getByRole("button", { name: "Create key" })).toBeVisible();
  expect(screen.queryByText("Page loading")).not.toBeInTheDocument();
});
