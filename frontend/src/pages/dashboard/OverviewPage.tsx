import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileWarning,
  IndianRupee,
  PackageCheck,
  ShoppingCart,
  Stethoscope,
  Truck,
  Warehouse,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatCard } from "@/components/common/StatCard";
import { StatusBadge } from "@/components/common/StatusBadge";
import { operationsService } from "@/services/operations.service";
import { formatCurrency, formatDateTime } from "@/utils/format";

export function OverviewPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["overview"],
    queryFn: operationsService.getOverview,
  });

  if (isLoading || !data) {
    return <div className="text-sm text-stone-500">Loading pharmacy dashboard...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h2 className="text-xl font-semibold text-ink">Pharmacy Overview</h2>
          <p className="text-sm text-stone-500">
            Real-time operational snapshot across orders, prescriptions, FEFO stock, and deliveries.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          title="Today's Sales"
          value={formatCurrency(data.todays_sales)}
          icon={<IndianRupee className="h-5 w-5" />}
          tone="sage"
        />
        <StatCard
          title="Total Revenue"
          value={formatCurrency(data.total_revenue)}
          icon={<PackageCheck className="h-5 w-5" />}
          tone="sage"
        />
        <StatCard
          title="Total Orders"
          value={data.total_orders}
          icon={<ShoppingCart className="h-5 w-5" />}
          tone="khaki"
        />
        <StatCard
          title="Pending Orders"
          value={data.pending_orders}
          icon={<Clock className="h-5 w-5" />}
          tone="khaki"
        />
        <StatCard
          title="Awaiting Pharmacist"
          value={data.orders_awaiting_pharmacist}
          icon={<Stethoscope className="h-5 w-5" />}
          tone="amber"
        />
        <StatCard
          title="Completed Orders"
          value={data.completed_orders}
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="sage"
        />
        <StatCard
          title="Pending Deliveries"
          value={data.pending_deliveries}
          icon={<Truck className="h-5 w-5" />}
          tone="khaki"
        />
        <StatCard
          title="Low-Stock Medicines"
          value={data.low_stock_medicines}
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="rose"
        />
        <StatCard
          title="Expiring (60d)"
          value={data.expiring_medicines}
          icon={<FileWarning className="h-5 w-5" />}
          tone="amber"
        />
        <StatCard
          title="Inventory Valuation"
          value={formatCurrency(data.total_inventory_valuation)}
          icon={<Warehouse className="h-5 w-5" />}
          tone="sage"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-ink mb-4">7-Day Sales Trend (INR)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#57534E" }} />
                <YAxis tick={{ fontSize: 11, fill: "#57534E" }} />
                <Tooltip />
                <Bar dataKey="sales" fill="#587F63" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-ink mb-3">Recent Transactions</h3>
          {data.recent_transactions.length === 0 ? (
            <p className="text-xs text-stone-500">No payment transactions recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data.recent_transactions.map((tx) => (
                <div
                  key={tx.id}
                  className="flex items-center justify-between border-b border-stone-100 pb-2.5 last:border-0"
                >
                  <div>
                    <div className="text-xs font-medium text-ink uppercase">
                      {tx.payment_method}
                    </div>
                    <div className="text-[11px] text-stone-500">{formatDateTime(tx.created_at)}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs font-semibold text-ink">{formatCurrency(tx.amount)}</div>
                    <StatusBadge status={tx.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
