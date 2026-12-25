import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { type Column, ResizeHandle, useWidth } from "./Resize";

function Page({ column }: { column: Column }) {
  return (
    <>
      <p>{useWidth(column)}</p>
      <ResizeHandle column={column} />
    </>
  );
}

const column = (name: string): Column => ({
  name,
  label: "Width of the list",
  start: 288,
  min: 220,
  max: 480,
});

test("dragging changes the width, within its limits, and keeps it", () => {
  render(<Page column={column("drag")} />);
  const handle = screen.getByRole("separator");
  fireEvent.pointerDown(handle, { button: 0, clientX: 300 });
  fireEvent.pointerMove(handle, { clientX: 360 });
  expect(screen.getByText("348")).toBeInTheDocument();
  fireEvent.pointerMove(handle, { clientX: 2000 });
  fireEvent.pointerUp(handle);
  expect(screen.getByText("480")).toBeInTheDocument();
  expect(localStorage.getItem("width:drag")).toBe("480");
  fireEvent.pointerMove(handle, { clientX: 300 });
  expect(screen.getByText("480")).toBeInTheDocument();
});

test("arrow keys move it and a double click puts it back", async () => {
  render(<Page column={column("keys")} />);
  await userEvent.tab();
  await userEvent.keyboard("{ArrowLeft}");
  expect(screen.getByText("272")).toBeInTheDocument();
  await userEvent.dblClick(screen.getByRole("separator"));
  expect(screen.getByText("288")).toBeInTheDocument();
});

test("a width from last time is used, if it still fits", () => {
  localStorage.setItem("width:kept", "9999");
  render(<Page column={column("kept")} />);
  expect(screen.getByText("480")).toBeInTheDocument();
});
