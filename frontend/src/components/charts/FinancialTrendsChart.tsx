"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function FinancialTrendsChart({
  statements,
}: {
  statements: Array<{ fiscal_year: string; revenue: number | null; ebitda: number | null; pat: number | null; ebitda_margin_pct: number | null }>;
}) {
  const option: echarts.EChartsOption = {
    tooltip: { trigger: "axis" },
    legend: {
      data: ["Revenue (₹ Cr)", "EBITDA (₹ Cr)", "PAT (₹ Cr)", "EBITDA Margin (%)"],
      textStyle: { color: "#94A3B8", fontSize: 11 },
      top: 0,
    },
    grid: { left: 52, right: 48, top: 38, bottom: 28 },
    xAxis: {
      type: "category",
      data: statements.map((s) => s.fiscal_year),
      axisLabel: { color: "#94A3B8", fontSize: 11 },
    },
    yAxis: [
      {
        type: "value",
        axisLabel: { color: "#94A3B8", fontSize: 10 },
        splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
      },
      {
        type: "value",
        axisLabel: { color: "#FFB547", fontSize: 10, formatter: "{value}%" },
        splitLine: { show: false },
      },
    ],
    series: [
      { name: "Revenue (₹ Cr)", type: "bar", barMaxWidth: 24, data: statements.map((s) => s.revenue ?? 0), itemStyle: { color: "#4F8CFF", borderRadius: [3, 3, 0, 0] } },
      { name: "EBITDA (₹ Cr)", type: "bar", barMaxWidth: 24, data: statements.map((s) => s.ebitda ?? 0), itemStyle: { color: "#00E5A0", borderRadius: [3, 3, 0, 0] } },
      { name: "PAT (₹ Cr)", type: "bar", barMaxWidth: 24, data: statements.map((s) => s.pat ?? 0), itemStyle: { color: "#94A3B8", borderRadius: [3, 3, 0, 0] } },
      { name: "EBITDA Margin (%)", type: "line", yAxisIndex: 1, smooth: true, data: statements.map((s) => s.ebitda_margin_pct ?? 0), itemStyle: { color: "#FFB547" } },
    ],
  };

  return <EChartWrapper option={option} height={280} />;
}
