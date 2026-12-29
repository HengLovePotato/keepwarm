import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import type { Ref } from "../api/types";
import { mockApi, renderApp } from "../test/utils";
import { ContactPicker } from "./pickers";

function Harness() {
  const [value, setValue] = useState<Ref | null>(null);
  return (
    <>
      <label htmlFor="contact">Contact</label>
      <ContactPicker id="contact" value={value} onChange={setValue} />
      <output>{value ? `picked ${value.id}` : "none"}</output>
    </>
  );
}

const page = {
  items: [
    { id: 5, full_name: "Farid Ismail", company: { id: 1, name: "Kopi Kita Cafe" } },
    { id: 6, full_name: "Faridah Noor", company: null },
  ],
  total: 2,
};

describe("ContactPicker", () => {
  it("searches as you type and picks with the keyboard", async () => {
    mockApi({ "GET /contacts": page });
    renderApp(<Harness />);
    const input = screen.getByRole("combobox", { name: "Contact" });
    await userEvent.type(input, "far");
    expect(
      await screen.findByRole("option", { name: "Farid Ismail · Kopi Kita Cafe" }),
    ).toBeInTheDocument();
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByText("picked 6")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Clear Faridah Noor" }));
    await waitFor(() => expect(screen.getByText("none")).toBeInTheDocument());
  });
});
