"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function CalibrationChart({
  bins,
}: {
  bins: Array<{ predicted_prob_mean: number; observed_positive_rate: number }>;
}) {
  const option: echarts.EChartsOption = {
    tooltip: { trigger: "axis" },
    legend: { data: ["Model Calibration", "Perfect Calibration"], textStyle: { color: "#94A3B8", fontSize: 11 } },
    grid: { left: 48, right: 20, top: 36, bottom: 36 },
    xAxis: {
      type: "value",
      min: 0,
      max: 1,
      name: "Predicted Probability",
      nameLocation: "middle",
      nameGap: 22,
      axisLabel: { color: "#94A3B8", fontSize: 10 },
      splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 1,
      axisLabel: { color: "#94A3B8", fontSize: 10 },
      splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } },
    },
    series: [
      {
        name: "Perfect Calibration",
        type: "line",
        data: [[0, 0], [1, 1]],
        lineStyle: { type: "dashed", color: "#64748B", width: 1.5 },
        symbol: "none",
      },
      {
        name: "Model Calibration",
        type: "line",
        smooth: false,
        symbolSize: 8,
        data: bins.map((b) => [b.predicted_prob_mean, b.observed_positive_rate]),
        itemStyle: { color: "#00E5A0" },
      },
    ],
  };

  return <EChartWrapper option={option} height={260} />;
}
