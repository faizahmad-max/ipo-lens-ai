"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function ReturnDistributionChart({
  bins,
}: {
  bins: Array<{ label: string; probability_pct: number }>;
}) {
  const option: echarts.EChartsOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: unknown) => {
        const arr = params as Array<{ name: string; value: number }>;
        if (!arr?.length) return "";
        return `${arr[0].name}<br/>Probability: <b>${arr[0].value}%</b>`;
      },
    },
    grid: { left: 40, right: 16, top: 20, bottom: 56 },
    xAxis: {
      type: "category",
      data: bins.map((b) => b.label),
      axisLabel: { color: "#94A3B8", fontSize: 10, rotate: 28 },
      axisLine: { lineStyle: { color: "rgba(148,163,184,0.2)" } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94A3B8", fontSize: 10, formatter: "{value}%" },
      splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 32,
        data: bins.map((b) => ({
          value: b.probability_pct,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: b.label.startsWith("Loss")
              ? "#FF5263"
              : b.label.startsWith("Flat")
              ? "#FFB547"
              : "#00E5A0",
          },
        })),
      },
    ],
  };

  return <EChartWrapper option={option} height={260} />;
}
