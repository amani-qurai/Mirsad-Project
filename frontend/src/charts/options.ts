// The one place a chart's direction is decided (M-019, i18n-rtl.md "Charts"): no charting
// library mirrors itself, so every direction-dependent setting is made here, once, and no
// chart sets one of its own. Pure: values in, an ECharts option object out, so it is tested
// without a browser.

export type Dir = "rtl" | "ltr";

export type Point = {
  /** The category as shown: a branch name, or a week already formatted. */
  label: string;
  /** A decimal string, or null where there is no figure (drawn as a gap, never as zero). */
  value: string | null;
  /** Something about this point a reader must not miss: drawn on the chart, not under it. */
  flag?: "unfair" | "incomplete" | null;
  /** Words for the tooltip, already translated. */
  note?: string;
};

export type ChartSpec = {
  kind: "bar" | "line";
  dir: Dir;
  points: Point[];
  /** Formats a value for a tooltip, in full (Intl, NN-4). */
  format: (value: number | string) => string;
  /** Formats an axis tick, short: ₪250K, not ₪250,000.00 (Intl compact notation). */
  formatAxis: (value: number) => string;
  /** The series' name, already translated. */
  name: string;
  /** Colours by meaning: counted, a flagged point, an incomplete one. */
  colours: { counted: string; unfair: string; incomplete: string; ink: string; muted: string; line: string };
  fontFamily: string;
};

const GAP = 16;
// Arabic labels run longer and sit higher than Latin ones: more room on the label side.
const LABEL_ROOM = { rtl: 96, ltr: 84 } as const;

export function chartOptions(spec: ChartSpec): Record<string, unknown> {
  const rtl = spec.dir === "rtl";
  const [start, end] = rtl ? ["right", "left"] : ["left", "right"];
  const { colours } = spec;
  const colourOf = (p: Point) =>
    p.flag === "incomplete" ? colours.incomplete : p.flag === "unfair" ? colours.unfair : colours.counted;
  const data = spec.points.map((p) => ({
    value: p.value === null ? null : Number(p.value),
    itemStyle: { color: colourOf(p), ...(p.flag === "incomplete" ? { opacity: spec.kind === "bar" ? 0.45 : 1 } : {}) },
    // A flagged point on a line is drawn hollow and larger, so it is seen without hovering.
    ...(spec.kind === "line" && p.flag ? { symbol: "emptyCircle", symbolSize: 11 } : {}),
  }));

  return {
    textStyle: { fontFamily: spec.fontFamily, color: colours.ink },
    animation: false,
    // The value axis sits on the reading start: the right in Arabic, the left in English.
    // ECharts names physical sides; which one is the start is decided here and nowhere else.
    grid: {
      top: GAP * 2,
      bottom: spec.points.length > 8 ? GAP * 5 : GAP * 3,
      [start]: LABEL_ROOM[spec.dir],
      [end]: GAP,
      containLabel: false,
    },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: spec.kind === "bar" ? "shadow" : "line" },
      // The tooltip reads in the page's direction, and opens away from the reading start.
      textStyle: { fontFamily: spec.fontFamily, align: rtl ? "right" : "left" },
      extraCssText: `direction:${spec.dir};text-align:${rtl ? "right" : "left"};`,
      position: (point: number[], _params: unknown, _dom: unknown, _rect: unknown, size: { contentSize: number[]; viewSize: number[] }) => {
        const [x, y] = point;
        const [width] = size.contentSize;
        const [viewWidth] = size.viewSize;
        const left = rtl ? Math.max(0, x - width - 12) : Math.min(viewWidth - width, x + 12);
        return [left, Math.max(0, y - 40)];
      },
      formatter: (params: { dataIndex: number }[]) => {
        const p = spec.points[params[0]?.dataIndex ?? 0];
        if (!p) return "";
        const value = p.value === null ? "—" : spec.format(p.value);
        return [escape(p.label), `<strong>${escape(value)}</strong>`, p.note ? escape(p.note) : ""].filter(Boolean).join("<br/>");
      },
    },
    // The category axis runs from the reading start: right to left in Arabic, so the first
    // week (or the first-ranked branch) is where the eye begins.
    xAxis: {
      type: "category",
      inverse: rtl,
      data: spec.points.map((p) => p.label),
      axisLabel: { color: colours.muted, interval: 0, hideOverlap: true, rotate: spec.points.length > 8 ? (rtl ? -35 : 35) : 0 },
      axisLine: { lineStyle: { color: colours.line } },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      position: rtl ? "right" : "left",
      axisLabel: { color: colours.muted, formatter: (v: number) => spec.formatAxis(v) },
      splitLine: { lineStyle: { color: colours.line } },
    },
    series: [
      {
        name: spec.name,
        type: spec.kind,
        data,
        connectNulls: false,
        barMaxWidth: 36,
        lineStyle: { color: colours.counted, width: 2 },
        // Solid by default: on these charts a hollow point means "look at this one".
        symbol: "circle",
        symbolSize: 7,
      },
    ],
  };
}

function escape(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] ?? c);
}
