import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

import { clearQueryCache } from "@/lib/query-cache";

// jsdom doesn't implement scrolling.
Element.prototype.scrollIntoView ??= () => {};

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  // Each test starts with an empty API cache.
  clearQueryCache();
});
