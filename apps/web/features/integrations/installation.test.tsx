import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AccountAvatar, ConfigureLink, StatusBadge } from "./installation";

describe("AccountAvatar", () => {
  afterEach(cleanup);

  it("renders a decorative lazy image without a referrer", () => {
    const { container } = render(<AccountAvatar src="https://avatars.githubusercontent.com/u/1" />);
    const img = container.querySelector("img");

    expect(img).toHaveAttribute("alt", "");
    expect(img).toHaveAttribute("loading", "lazy");
    expect(img).toHaveAttribute("referrerpolicy", "no-referrer");
    expect(img).toHaveAttribute("width", "20");
    expect(screen.queryByTestId("avatar-fallback")).not.toBeInTheDocument();
  });

  it("falls back to the GitHub icon when there is no avatar", () => {
    const { container } = render(<AccountAvatar src={null} />);

    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByTestId("avatar-fallback")).toBeInTheDocument();
  });

  it("falls back to the GitHub icon when the avatar fails to load", () => {
    const { container } = render(<AccountAvatar src="https://avatars.githubusercontent.com/u/1" />);

    fireEvent.error(container.querySelector("img")!);

    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByTestId("avatar-fallback")).toBeInTheDocument();
  });
});

describe("StatusBadge", () => {
  afterEach(cleanup);

  it("names each status in text", () => {
    render(<><StatusBadge status="permissions_pending" /><StatusBadge status="suspended" /><StatusBadge status="installed_all" /></>);

    expect(screen.getByText("Permissions pending")).toBeInTheDocument();
    expect(screen.getByText("Suspended")).toBeInTheDocument();
    expect(screen.getByText("All repositories")).toBeInTheDocument();
  });
});

describe("ConfigureLink", () => {
  afterEach(cleanup);

  it("opens GitHub in a new tab", () => {
    render(<ConfigureLink href="https://github.com/settings/installations/1" />);
    const link = screen.getByRole("link", { name: "Configure (opens GitHub)" });

    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("renders nothing without a link", () => {
    const { container } = render(<ConfigureLink href={null} />);

    expect(container).toBeEmptyDOMElement();
  });
});
