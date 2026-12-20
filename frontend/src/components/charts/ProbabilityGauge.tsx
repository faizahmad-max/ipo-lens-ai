"use client";

import React from "react";
import type * as echarts from "echarts";
import { EChartWrapper } from "./EChartWrapper";

export function ProbabilityGauge({
  probPositive,
  probNegative,
  probFlat,
  expectedReturnPct,
}: {
  probPositive: number;
  probNegative: number;
  probFlat: number;
  expectedReturnPct: number | null;
}) {
  const option: echarts.EChartsOption = {
    tooltip: { trigger: "item", formatter: "{b}: {c}%" },
    series: [
      {
        type: "gauge",
        startAngle: 210,
        endAngle: -30,
        min: 0,
        max: 100,
        radius: "92%",
        progress: {
          show: true,
          width: 14,
          itemStyle: {
            color: probPositive >= 60 ? "#00E5A0" : probPositive >= 45 ? "#FFB547" : "#FF5263",
          },
        },
        axisLine: {
          lineStyle: { width: 14, color: [[1, "rgba(148,163,184,0.14)"]] },
        },
        axisTick: { show: false },
        splitLine: { length: 8, lineStyle: { width: 1.5, color: "#64748B" } },
        axisLabel: { distance: 18, color: "#94A3B8", fontSize: 10 },
        pointer: { show: false },
        title: {
          offsetCenter: [0, "24%"],
          fontSize: 11,
          color: "#94A3B8",
        },
        detail: {
          valueAnimation: true,
          offsetCenter: [0, "-6%"],
          fontSize: 30,
          fontWeight: 700,
          fontFamily: "JetBrains Mono, monospace",
          formatter: "{value}%",
          color: "#F8FAFC",
        },
        data: [{ value: Number(probPositive.toFixed(1)), name: "Positive Listing Prob." }],
      },
    ],
  };

  return (
    <div>
      <EChartWrapper option={option} height={225} />
      <div className="grid grid-cols-3 gap-2 text-center text-xs mt-1">
        <div className="rounded-md bg-[#00E5A0]/10 border border-[#00E5A0]/25 p-2">
          <div className="text-[10px] text-[var(--text-secondary)]">Positive</div>
          <div className="font-mono-num font-bold text-[#00E5A0]">{probPositive.toFixed(1)}%</div>
        </div>
        <div className="rounded-md bg-[#FFB547]/10 border border-[#FFB547]/25 p-2">
          <div className="text-[10px] text-[var(--text-secondary)]">Flat</div>
          <div className="font-mono-num font-bold text-[#FFB547]">{probFlat.toFixed(1)}%</div>
        </div>
        <div className="rounded-md bg-[#FF5263]/10 border border-[#FF5263]/25 p-2">
          <div className="text-[10px] text-[var(--text-secondary)]">Negative</div>
          <div className="font-mono-num font-bold text-[#FF5263]">{probNegative.toFixed(1)}%</div>
        </div>
      </div>
      {expectedReturnPct !== null && (
        <div className="mt-2 text-center text-xs text-[var(--text-secondary)]">
          Median Expected Return:{" "}
          <span className={`font-mono-num font-semibold ${expectedReturnPct >= 0 ? "text-[#00E5A0]" : "text-[#FF5263]"}`}>
            {expectedReturnPct >= 0 ? "+" : ""}
            {expectedReturnPct.toFixed(1)}%
          </span>
        </div>
      )}
    </div>
  );
}
