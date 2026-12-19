import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));

import { ServiceLoadError, ServiceNoAccess } from "./service-empty-state";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("service states", () => {
  it("offers a retry when the services cannot load", () => {
    render(<ServiceLoadError />);

    expect(screen.getByRole("alert")).toHaveTextContent("Could not load services");

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(nav.refresh).toHaveBeenCalled();
  });

  it("names the permission when access is missing", () => {
    render(<ServiceNoAccess text="Only someone with secrets.view can open Secrets." />);

    expect(screen.getByText("You do not have access")).toBeInTheDocument();
    expect(screen.getByText(/secrets\.view/)).toBeInTheDocument();
  });
});
