import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { NoTeamNotice } from "./no-team-notice";

describe("NoTeamNotice", () => {
  afterEach(cleanup);

  it("tells a member they must be added to a team", () => {
    render(<NoTeamNotice />);
    expect(screen.getByText("You are not in a team yet")).toBeInTheDocument();
    expect(screen.getByText(/add you to a team/)).toBeInTheDocument();
  });
});
