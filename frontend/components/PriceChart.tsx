"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  BarChart,
  Bar,
} from "recharts";
import { PricePoint } from "../lib/api";

function fmtAxisDate(d: string) {
  return new Date(d).toLocaleDateString("en-GB", { month: "short", year: "2-digit" });
}

export function PriceArea({ data }: { data: PricePoint[] }) {
  const up = data.length > 1 && data[data.length - 1].close >= data[0].close;
  const color = up ? "#34d399" : "#fb7185";
  return (
    <ResponsiveContainer width="100%" height={320}>
      <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.35} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
        <XAxis
          dataKey="date"
          tickFormatter={fmtAxisDate}
          tick={{ fill: "#64748b", fontSize: 11 }}
          minTickGap={40}
          stroke="#334155"
        />
        <YAxis
          domain={["auto", "auto"]}
          tick={{ fill: "#64748b", fontSize: 11 }}
          width={55}
          stroke="#334155"
          tickFormatter={(v) => v.toLocaleString()}
        />
        <Tooltip
          contentStyle={{ background: "#0f172a", border: "1px solid #1e293b", borderRadius: 8, color: "#e2e8f0" }}
          labelFormatter={(l) => new Date(l).toLocaleDateString("en-GB")}
          formatter={(v: number) => [v.toLocaleString(), "Close"]}
        />
        <Area type="monotone" dataKey="close" stroke={color} strokeWidth={2} fill="url(#priceFill)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function VolumeBar({ data }: { data: PricePoint[] }) {
  return (
    <ResponsiveContainer width="100%" height={120}>
      <BarChart data={data} margin={{ top: 0, right: 10, left: 0, bottom: 0 }}>
        <XAxis dataKey="date" tickFormatter={fmtAxisDate} tick={{ fill: "#64748b", fontSize: 11 }} minTickGap={40} stroke="#334155" />
        <YAxis tick={{ fill: "#64748b", fontSize: 11 }} width={55} stroke="#334155" tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} />
        <Tooltip
          contentStyle={{ background: "#0f172a", border: "1px solid #1e293b", borderRadius: 8, color: "#e2e8f0" }}
          labelFormatter={(l) => new Date(l).toLocaleDateString("en-GB")}
          formatter={(v: number) => [v.toLocaleString(), "Volume"]}
        />
        <Bar dataKey="volume" fill="#0e7490" />
      </BarChart>
    </ResponsiveContainer>
  );
}
