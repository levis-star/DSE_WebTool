import Link from "next/link";
import { Stock } from "../lib/api";
import { fmtPrice, fmtPct, pctColor, fmtCompact } from "../lib/format";

export default function StockTable({ stocks }: { stocks: Stock[] }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-800">
      <table className="w-full text-sm">
        <thead className="bg-slate-900 text-left text-xs uppercase tracking-wider text-slate-400">
          <tr>
            <th className="px-4 py-3">Symbol</th>
            <th className="px-4 py-3">Company</th>
            <th className="px-4 py-3 text-right">Price</th>
            <th className="px-4 py-3 text-right">Change</th>
            <th className="hidden px-4 py-3 text-right sm:table-cell">Volume</th>
            <th className="hidden px-4 py-3 text-right md:table-cell">Mkt Cap</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/70">
          {stocks.map((s) => (
            <tr key={s.symbol} className="bg-slate-900/40 transition hover:bg-slate-800/50">
              <td className="px-4 py-3">
                <Link href={`/stocks/${s.symbol}`} className="font-bold text-cyan-300 hover:underline">
                  {s.symbol}
                </Link>
              </td>
              <td className="px-4 py-3">
                <Link href={`/stocks/${s.symbol}`} className="text-slate-200 hover:underline">
                  {s.name}
                </Link>
                <div className="text-xs text-slate-500">{s.sector}</div>
              </td>
              <td className="px-4 py-3 text-right font-medium text-slate-100">{fmtPrice(s.price)}</td>
              <td className={`px-4 py-3 text-right font-medium ${pctColor(s.day_change_pct)}`}>
                {fmtPct(s.day_change_pct)}
              </td>
              <td className="hidden px-4 py-3 text-right text-slate-300 sm:table-cell">{fmtCompact(s.volume)}</td>
              <td className="hidden px-4 py-3 text-right text-slate-300 md:table-cell">{fmtCompact(s.market_cap)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
