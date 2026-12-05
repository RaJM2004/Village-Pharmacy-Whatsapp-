import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { operationsService } from "@/services/operations.service";
import { formatCurrency, formatDateTime } from "@/utils/format";

export function AnalyticsPage() {
  const { data: overview } = useQuery({
    queryKey: ["overview"],
    queryFn: operationsService.getOverview,
  });
  const { data: auditLogs = [] } = useQuery({
    queryKey: ["audit-logs"],
    queryFn: operationsService.listAuditLogs,
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-ink">Analytics & Compliance Audit</h2>
        <p className="text-sm text-stone-500">
          Order velocity, revenue trends, and immutable pharmacist/system audit trail.
        </p>
      </div>

      {overview && (
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">
            Daily Order Count & Revenue ({formatCurrency(overview.total_revenue)} total)
          </h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={overview.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="sales" stroke="#43644D" strokeWidth={2} />
                <Line type="monotone" dataKey="orders" stroke="#9C865D" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="card-surface overflow-x-auto">
        <div className="p-4 border-b border-stone-200 text-sm font-semibold">Audit Logs</div>
        <table className="w-full text-left text-xs">
          <thead className="bg-khaki-50 border-b border-stone-200 text-stone-600">
            <tr>
              <th className="px-4 py-2.5">Timestamp</th>
              <th className="px-4 py-2.5">Action</th>
              <th className="px-4 py-2.5">Resource</th>
              <th className="px-4 py-2.5">Resource ID</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {auditLogs.map((log) => (
              <tr key={log.id}>
                <td className="px-4 py-2.5 text-stone-500">{formatDateTime(log.created_at)}</td>
                <td className="px-4 py-2.5 font-mono">{log.action}</td>
                <td className="px-4 py-2.5">{log.resource_type}</td>
                <td className="px-4 py-2.5 font-mono text-stone-500">{log.resource_id || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
