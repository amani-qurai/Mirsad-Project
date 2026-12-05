import { describe, expect, it } from "vitest";
import { chartOptions, type ChartSpec } from "./options";

const COLOURS = { counted: "green", unfair: "blue", incomplete: "amber", ink: "ink", muted: "muted", line: "line" };

function spec(over: Partial<ChartSpec> = {}): ChartSpec {
  return {
    kind: "bar",
    dir: "rtl",
    name: "المبيعات",
    points: [
      { label: "الخليل", value: "221644.75" },
      { label: "رام الله", value: "192056.04", flag: "unfair", note: "ساعات أقل" },
      { label: "قلقيلية", value: null, flag: "incomplete" },
    ],
    format: (v) => `₪${v}`,
    formatAxis: (v) => `₪${v / 1000}K`,
    colours: COLOURS,
    fontFamily: "Plex",
    ...over,
  };
}

type O = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

describe("a chart's direction is decided once, in the wrapper (AC-8)", () => {
  it("in Arabic runs from the right: category axis inverted, values on the right, room on the right", () => {
    const o = chartOptions(spec()) as O;
    expect(o.xAxis.inverse).toBe(true);
    expect(o.yAxis.position).toBe("right");
    expect(o.grid.right).toBeGreaterThan(o.grid.left);
    expect(o.tooltip.extraCssText).toContain("direction:rtl");
  });

  it("in English runs from the left, and nothing else changes", () => {
    const rtl = chartOptions(spec()) as O;
    const ltr = chartOptions(spec({ dir: "ltr" })) as O;
    expect(ltr.xAxis.inverse).toBe(false);
    expect(ltr.yAxis.position).toBe("left");
    expect(ltr.grid.left).toBeGreaterThan(ltr.grid.right);
    expect(ltr.xAxis.data).toEqual(rtl.xAxis.data);
    expect(ltr.series[0].data).toEqual(rtl.series[0].data);
  });

  it("opens the tooltip away from the reading start", () => {
    const size = { contentSize: [100, 40], viewSize: [600, 300] };
    const rtl = (chartOptions(spec()) as O).tooltip.position([300, 100], null, null, null, size);
    const ltr = (chartOptions(spec({ dir: "ltr" })) as O).tooltip.position([300, 100], null, null, null, size);
    expect(rtl[0]).toBeLessThan(300);
    expect(ltr[0]).toBeGreaterThan(300);
  });
});

describe("what a point carries is drawn on the chart, not under it", () => {
  it("colours a flagged point by what it means, and leaves a missing figure a gap, never zero", () => {
    const data = (chartOptions(spec()) as O).series[0].data;
    expect(data.map((d: O) => d.itemStyle.color)).toEqual(["green", "blue", "amber"]);
    expect(data[2].value).toBeNull();
  });

  it("draws a flagged point on a line hollow and larger", () => {
    const data = (chartOptions(spec({ kind: "line" })) as O).series[0].data;
    expect(data[0].symbol).toBeUndefined(); // the series' own: solid
    expect((chartOptions(spec({ kind: "line" })) as O).series[0].symbol).toBe("circle");
    expect(data[1]).toMatchObject({ symbol: "emptyCircle", symbolSize: 11 });
  });

  it("says in the tooltip what the point is, its value through Intl, and its note, escaped", () => {
    const o = chartOptions(spec({ points: [{ label: "<b>x</b>", value: "5", note: "a & b" }] })) as O;
    expect(o.tooltip.formatter([{ dataIndex: 0 }])).toBe("&lt;b&gt;x&lt;/b&gt;<br/><strong>₪5</strong><br/>a &amp; b");
  });
});

describe("axis ticks", () => {
  it("are short, through the compact formatter", () => {
    expect((chartOptions(spec()) as O).yAxis.axisLabel.formatter(250000)).toBe("₪250K");
  });
});
