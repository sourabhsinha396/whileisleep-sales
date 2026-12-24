import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { toast } from "sonner";
import { afterEach, vi } from "vitest";

// jsdom doesn't have it, and toasts call it when pressed.
HTMLElement.prototype.setPointerCapture = () => {};

afterEach(() => {
  // Toasts live outside React, so they'd still be there in the next test.
  for (const { id } of toast.getToasts()) toast.dismiss(id);
  cleanup();
  vi.unstubAllGlobals();
});
