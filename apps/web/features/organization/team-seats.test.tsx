import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type Seats, TeamSeats } from "./team-seats";

const roles = [
  { id: "developer", label: "Developer", description: "Ships code" },
  { id: "viewer", label: "Viewer", description: "Reads" },
];
const teams = [{ id: "t1", name: "Platform" }, { id: "t2", name: "Web" }];

function Harness({ onSeats }: { onSeats: (s: Seats) => void }) {
  const [seats, setSeats] = useState<Seats>({});
  return <TeamSeats teams={teams} roles={roles} seats={seats} onChange={(s) => { setSeats(s); onSeats(s); }} />;
}

describe("TeamSeats", () => {
  afterEach(cleanup);

  it("picks a team with the default role and drops it again", () => {
    const onSeats = vi.fn();
    render(<Harness onSeats={onSeats} />);
    expect(screen.queryByRole("combobox", { name: /Team role of Platform/ })).toBeNull();
    fireEvent.click(screen.getByRole("checkbox", { name: "Platform" }));
    expect(onSeats).toHaveBeenLastCalledWith({ t1: "developer" });
    expect(screen.getByRole("combobox", { name: /Team role of Platform/ })).toHaveTextContent("Developer");
    fireEvent.click(screen.getByRole("checkbox", { name: "Platform" }));
    expect(onSeats).toHaveBeenLastCalledWith({});
  });

  it("explains that a team is needed when the organization has none", () => {
    render(<TeamSeats teams={[]} roles={roles} seats={{}} onChange={() => {}} />);
    expect(screen.getByText(/joins at least one team/)).toBeInTheDocument();
  });
});
