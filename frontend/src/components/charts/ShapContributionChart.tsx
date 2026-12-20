"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function ShapContributionChart({
  contributions,
}: {
  contributions: Array<{ display_name: string; contribution: number; direction: string }>;
}) {
  const sorted = [...contributions].reverse();
  const option: echarts.EChartsOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: unknown) => {
        const arr = params as Array<{ name: string; value: number }>;
        if (!arr?.length) return "";
        const v = arr[0].value;
        return `${arr[0].name}<br/>Model Shift: <b>${v > 0 ? "+" : ""}${v.toFixed(2)} pts</b>`;
      },
    },
    grid: { left: 165, right: 24, top: 12, bottom: 28 },
    xAxis: {
      type: "value",
      axisLabel: { color: "#94A3B8", fontSize: 10 },
      splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
    },
    yAxis: {
      type: "category",
      data: sorted.map((c) => c.display_name),
      axisLabel: { color: "#E2E8F0", fontSize: 11 },
      axisLine: { lineStyle: { color: "rgba(148,163,184,0.2)" } },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 18,
        data: sorted.map((c) => ({
          value: c.contribution,
          itemStyle: {
            color: c.contribution >= 0 ? "#00E5A0" : "#FF5263",
            borderRadius: c.contribution >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4],
          },
        })),
      },
    ],
  };

  return <EChartWrapper option={option} height={Math.max(200, contributions.length * 32)} />;
}
