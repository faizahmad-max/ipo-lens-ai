"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function SubscriptionMomentumChart({
  snapshots,
}: {
  snapshots: Array<{ day_number: number; qib_x: number; nii_x: number; retail_x: number; total_x: number }>;
}) {
  const days = snapshots.map((s) => `Day ${s.day_number}`);
  const option: echarts.EChartsOption = {
    tooltip: { trigger: "axis" },
    legend: {
      data: ["QIB", "NII", "Retail", "Total"],
      textStyle: { color: "#94A3B8", fontSize: 11 },
      top: 0,
    },
    grid: { left: 44, right: 20, top: 36, bottom: 28 },
    xAxis: {
      type: "category",
      data: days,
      axisLabel: { color: "#94A3B8", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94A3B8", fontSize: 10, formatter: "{value}x" },
      splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
    },
    series: [
      { name: "QIB", type: "line", smooth: true, data: snapshots.map((s) => s.qib_x), itemStyle: { color: "#00E5A0" } },
      { name: "NII", type: "line", smooth: true, data: snapshots.map((s) => s.nii_x), itemStyle: { color: "#4F8CFF" } },
      { name: "Retail", type: "line", smooth: true, data: snapshots.map((s) => s.retail_x), itemStyle: { color: "#FFB547" } },
      { name: "Total", type: "line", smooth: true, lineStyle: { width: 2.5, type: "dashed" }, data: snapshots.map((s) => s.total_x), itemStyle: { color: "#F8FAFC" } },
    ],
  };

  return <EChartWrapper option={option} height={260} />;
}
