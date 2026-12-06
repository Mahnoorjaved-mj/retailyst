import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BarChart } from "./BarChart";
import { LineChart } from "./LineChart";
import { niceTicks } from "./scale";

describe("charts", () => {
  it("makes round axis ticks", () => {
    expect(niceTicks(62)).toEqual([0, 20, 40, 60, 80]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });

  it("draws one labelled bar per category and shows the value on focus", () => {
    render(
      <BarChart
        title="Confidence per branch"
        valueName="Confidence"
        data={[
          { key: "a", label: "Karachi", value: 62 },
          { key: "b", label: "Lahore", value: 40 },
        ]}
        formatValue={(v) => `${v}%`}
      />,
    );

    const chart = screen.getByRole("group", { name: "Confidence per branch" });
    const bar = within(chart).getByRole("img", { name: "Karachi: 62%" });
    expect(within(chart).getByRole("img", { name: "Lahore: 40%" })).toBeInTheDocument();
    fireEvent.focus(bar);
    expect(screen.getByText("Confidence · Karachi")).toBeInTheDocument();
  });

  it("shows a legend and reads every series for a month from the keyboard", () => {
    render(
      <LineChart
        title="Support by month"
        xLabels={["2026-09", "2026-10"]}
        series={[
          { key: "1", name: "Tea + Sugar", values: [2, 3] },
          { key: "2", name: "Bread + Butter", values: [1, null] },
        ]}
        formatValue={(v) => `${v}%`}
      />,
    );

    const legend = screen.getByRole("list", { name: "Legend" });
    expect(within(legend).getByText("Tea + Sugar")).toBeInTheDocument();
    expect(within(legend).getByText("Bread + Butter")).toBeInTheDocument();
    const plot = screen.getByRole("img", { name: /Support by month/ });
    fireEvent.focus(plot);
    fireEvent.keyDown(plot, { key: "End" });
    expect(
      screen.getByText(/2026-10: Tea \+ Sugar 3%, Bread \+ Butter no data/),
    ).toBeInTheDocument();
  });
});
