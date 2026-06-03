"use client";

import { useEffect, useState } from "react";
import { api, StockSignal } from "../lib/api";
import { Card, Spinner } from "./ui";
import { ArrowUpCircle, ArrowDownCircle, MinusCircle, Gauge, Clock, CalendarClock } from "lucide-react";

const STYLE: Record<
  StockSignal["action"],
  { ring: string; text: string; bg: string; label: string; Icon: typeof ArrowUpCircle }
> = {
  BUY: {
    ring: "border-emerald-500/40",
    text: "text-emerald-400",
    bg: "bg-emerald-500/10",
    label: "Good time to BUY",
    Icon: ArrowUpCircle,
  },
  SELL: {
    ring: "border-rose-500/40",
    text: "text-rose-400",
    bg: "bg-rose-500/10",
    label: "Better to SELL / avoid",
    Icon: ArrowDownCircle,
  },
  HOLD: {
    ring: "border-amber-500/40",
    text: "text-amber-300",
    bg: "bg-amber-500/10",
    label: "HOLD / wait",
    Icon: MinusCircle,
  },
};

const DOT: Record<string, string> = {
  positive: "text-emerald-400",
  negative: "text-rose-400",
  neutral: "text-slate-500",
};

export default function TradeSignal({ symbol }: { symbol: string }) {
  const [data, setData] = useState<StockSignal | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    setData(null);
    api.signal(symbol).then(setData).catch((e) => setErr(e.message));
  }, [symbol]);

  if (err) return null;
  if (!data) return <Card><Spinner label="Analysing signal..." /></Card>;

  const s = STYLE[data.action];
  const { Icon } = s;

  return (
    <Card className={`${s.ring}`}>
      <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-slate-400">
        <Gauge size={14} /> Trading Signal
      </div>

      <div className={`mt-3 flex items-center gap-4 rounded-xl ${s.bg} px-4 py-3`}>
        <Icon size={36} className={s.text} />
        <div>
          <p className={`text-xl font-bold ${s.text}`}>{s.label}</p>
          <p className="text-sm text-slate-300">{data.summary}</p>
        </div>
        <div className="ml-auto text-right">
          <p className="text-xs uppercase text-slate-500">Confidence</p>
          <p className={`text-lg font-semibold ${s.text}`}>{data.confidence}</p>
        </div>
      </div>

      {(data.timing || data.horizon) && (
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {data.timing && (
            <div className={`flex items-start gap-2 rounded-lg bg-slate-900/50 px-3 py-2 ${s.text}`}>
              <Clock size={15} className="mt-0.5 shrink-0" />
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">When to act</p>
                <p className="text-sm">{data.timing}</p>
              </div>
            </div>
          )}
          {data.horizon && (
            <div className="flex items-start gap-2 rounded-lg bg-slate-900/50 px-3 py-2 text-slate-300">
              <CalendarClock size={15} className="mt-0.5 shrink-0 text-slate-400" />
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">Holding horizon</p>
                <p className="text-sm">{data.horizon}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {data.reasons.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-slate-300">
          {data.reasons.map((r, i) => (
            <li key={i} className="flex gap-2">
              <span className={s.text}>•</span>
              {r}
            </li>
          ))}
        </ul>
      )}

      {data.factors.length > 0 && (
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {data.factors.map((f) => (
            <div key={f.label} className="rounded-lg bg-slate-900/50 px-3 py-2">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">{f.label}</p>
              <p className={`text-sm font-semibold ${DOT[f.sentiment]}`}>{f.value}</p>
            </div>
          ))}
        </div>
      )}

      <p className="mt-3 text-[11px] text-slate-500">
        Algorithmic signal from price trend, momentum, valuation &amp; dividends — not financial advice.
      </p>
    </Card>
  );
}
