"use client";

import { useLocale } from "next-intl";
import { useEffect, useRef } from "react";
import { chartOptions, type Dir, type Point } from "../charts/options";
import { formatCompactCurrency, formatCurrency } from "../format";
import { dirFor, localeOf } from "../locale";

type Props = {
  kind: "bar" | "line";
  points: Point[];
  /** The series' name and the chart's accessible name, already translated. */
  name: string;
  /** A sentence saying what the chart shows, for a reader who cannot see it. */
  summary: string;
  height?: number;
};

/** Every chart goes through here (M-019, i18n-rtl.md): direction comes from the locale, and
 * every direction-dependent setting from chartOptions, so no chart mirrors itself by hand.
 * ECharts is loaded in the browser only, and drawn as SVG so text stays sharp. */
export function Chart({ kind, points, name, summary, height = 280 }: Props) {
  const locale = localeOf(useLocale());
  const dir: Dir = dirFor(locale);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    let disposed = false;
    let chart: { setOption: (o: object, replace?: boolean) => void; resize: () => void; dispose: () => void } | null = null;
    let observer: ResizeObserver | null = null;

    (async () => {
      const [core, charts, components, renderers] = await Promise.all([
        import("echarts/core"), import("echarts/charts"), import("echarts/components"), import("echarts/renderers"),
      ]);
      if (disposed) return;
      core.use([charts.BarChart, charts.LineChart, components.GridComponent, components.TooltipComponent,
        renderers.SVGRenderer]);
      const css = getComputedStyle(document.documentElement);
      const colour = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
      chart = core.init(element, undefined, { renderer: "svg" });
      chart.setOption(chartOptions({
        kind, dir, points, name,
        format: (value) => formatCurrency(locale, value),
        formatAxis: (value) => formatCompactCurrency(locale, value),
        colours: {
          counted: colour("--counted", "#15803d"),
          unfair: "#1d4ed8", // the fairness blue (M-022)
          incomplete: colour("--held", "#b45309"),
          ink: colour("--ink", "#14211d"),
          muted: colour("--muted", "#5b6b66"),
          line: colour("--line", "#e2e8e5"),
        },
        fontFamily: getComputedStyle(document.body).fontFamily,
      }), true);
      observer = new ResizeObserver(() => chart?.resize());
      observer.observe(element);
    })();

    return () => {
      disposed = true;
      observer?.disconnect();
      chart?.dispose();
    };
  }, [kind, dir, points, name, locale]);

  return (
    <figure className="chart">
      {/* Drawn left to right whatever the page's direction: ECharts lays text out as if
          it were, and the mirroring is done in chartOptions. Inheriting rtl here would flip
          every label a second time. */}
      <div ref={box} dir="ltr" role="img" aria-label={summary} style={{ blockSize: `${height}px` }} />
    </figure>
  );
}
