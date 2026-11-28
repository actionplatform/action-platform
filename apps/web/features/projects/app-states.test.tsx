import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { NotInstalledBanner } from "./app-states";

describe("NotInstalledBanner", () => {
  afterEach(cleanup);

  it("links the install of this app for a project manager", () => {
    render(<NotInstalledBanner projectId="p1" appId="a1" canInstall />);
    expect(screen.getByText("Not installed")).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute("href", "/projects/p1/adoption?app=a1");
  });

  it("names the command when the viewer cannot install", () => {
    render(<NotInstalledBanner projectId="p1" appId="a1" canInstall={false} />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText("action-platform install")).toBeInTheDocument();
  });
});
