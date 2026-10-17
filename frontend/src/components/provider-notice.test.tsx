import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ProviderNotice } from "@/components/provider-notice";
import { mockApi } from "@/test/utils";

const status = (kind: string, is_mock: boolean) => ({
  kind,
  requested: is_mock ? "mock" : "real",
  active: is_mock ? `mock-${kind}` : kind,
  is_mock,
  fallback_reason: null,
});

describe("ProviderNotice", () => {
  it("names every service running on placeholder data", async () => {
    mockApi([
      {
        path: "/api/providers/status",
        body: [status("llm", true), status("video_search", true), status("questions", false)],
      },
    ]);
    render(<ProviderNotice />);
    const notice = await screen.findByRole("status");
    expect(notice).toHaveTextContent("AI explanations, Video search are using placeholder data");
    expect(notice).not.toHaveTextContent("Question generation");
  });

  it("renders nothing when all providers are real", async () => {
    const { fetchMock } = mockApi([
      { path: "/api/providers/status", body: [status("llm", false), status("video_search", false)] },
    ]);
    const { container } = render(<ProviderNotice />);
    await expect.poll(() => fetchMock.mock.calls.length).toBe(1);
    expect(container).toBeEmptyDOMElement();
  });
});
