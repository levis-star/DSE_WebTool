"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Suggestion, Suggestions as SuggestionsData } from "../lib/api";
import { Card, Badge, Spinner, Empty } from "./ui";
import { fmtPrice } from "../lib/format";
import { ArrowUpCircle, ArrowDownCircle, MinusCircle, Lightbulb, Clock } from "lucide-react";

type Kind = "BUY" | "HOLD" | "SELL";

const META: Record<
  Kind,
  { title: string; text: string; badge: string; Icon: typeof ArrowUpCircle; empty: string }
> = {
  BUY: { title: "Best to Buy now", text: "text-emerald-400", badge: "green", Icon: ArrowUpCircle, empty: "No standout buys right now." },
  HOLD: { title: "Hold / Watch", text: "text-amber-300", badge: "amber", Icon: MinusCircle, empty: "Nothing sitting neutral right now." },
  SELL: { title: "Best to Sell now", text: "text-rose-400", badge: "red", Icon: ArrowDownCircle, empty: "Nothing to trim right now." },
};

function Bucket({ kind, items }: { kind: Kind; items: Suggestion[] }) {
  const m = META[kind];
  return (
    <Card>
      <h2 className={`mb-3 flex items-center gap-2 font-semibold ${m.text}`}>
        <m.Icon size={18} />
        {m.title}
      </h2>
      {items.length ? (
        <div className="space-y-2">
          {items.map((s) => (
            <Link
              key={s.symbol}
              href={`/stocks/${s.symbol}`}
              className="block rounded-lg bg-slate-900/40 px-3 py-2 transition hover:bg-slate-800/60"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-cyan-300">{s.symbol}</span>
                  <span className="text-xs text-slate-500">{fmtPrice(s.price)}</span>
                </div>
                <Badge color={m.badge}>{kind}</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-400">{s.reason}</p>
              <p className={`mt-1.5 flex items-center gap-1 text-xs ${m.text}`}>
                <Clock size={12} /> {s.timing}
              </p>
              {s.horizon && <p className="mt-0.5 text-[11px] text-slate-500">{s.horizon}</p>}
            </Link>
          ))}
        </div>
      ) : (
        <Empty>{m.empty}</Empty>
      )}
    </Card>
  );
}

export default function Suggestions() {
  const [data, setData] = useState<SuggestionsData | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.marketSignals().then(setData).catch((e) => setErr(e.message));
  }, []);

  if (err) return null;
  if (!data) return <Card><Spinner label="Reading the market..." /></Card>;

  return (
    <div>
      <div className="mb-3 flex items-center gap-2">
        <Lightbulb size={18} className="text-amber-300" />
        <h2 className="font-semibold">Buy / Hold / Sell Signals</h2>
        <span className="text-xs text-slate-500">
          what to act on, and by when — trading-algorithm signals, not financial advice
        </span>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Bucket kind="BUY" items={data.buys} />
        <Bucket kind="HOLD" items={data.holds} />
        <Bucket kind="SELL" items={data.sells} />
      </div>
    </div>
  );
}
