import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  Bot,
  CalendarClock,
  CreditCard,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  Pill,
  Receipt,
  Settings,
  ShoppingBag,
  ShoppingCart,
  Truck,
  UserCog,
  Users,
  Warehouse,
  X,
} from "lucide-react";
import { clsx } from "clsx";
import { useAuth } from "@/context/AuthContext";
import { useRealtimeEvents } from "@/hooks/useRealtimeEvents";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/inventory", label: "Medicine Inventory", icon: Warehouse },
  { to: "/medicines", label: "Medicine Catalogue", icon: Pill },
  { to: "/batches", label: "Batch Management", icon: Layers },
  { to: "/stock", label: "Stock Management", icon: Package },
  { to: "/purchases", label: "Purchase Management", icon: ShoppingBag },
  { to: "/suppliers", label: "Suppliers", icon: Users },
  { to: "/orders", label: "Orders", icon: ShoppingCart },
  { to: "/prescriptions", label: "Prescriptions", icon: FileText },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/bookings", label: "Bookings", icon: CalendarClock },
  { to: "/billing", label: "Billing & Invoices", icon: Receipt },
  { to: "/payments", label: "Payments", icon: CreditCard },
  { to: "/delivery", label: "Delivery Management", icon: Truck },
  { to: "/whatsapp", label: "WhatsApp Integration", icon: MessageSquare },
  { to: "/ai-assistant", label: "AI Assistant", icon: Bot },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/staff", label: "Staff Management", icon: UserCog },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function DashboardLayout() {
  const { user, pharmacy, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { connected, lastEvent } = useRealtimeEvents(pharmacy?.id);

  return (
    <div className="min-h-screen flex bg-cream text-ink">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-40 w-64 bg-white border-r border-stone-200 flex flex-col transition-transform lg:static lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-stone-200">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-sage-600 text-white flex items-center justify-center font-bold">
              V1
            </div>
            <div>
              <div className="text-sm font-semibold text-ink leading-tight">Village One</div>
              <div className="text-[11px] text-sage-700 font-medium">AI Smart Pharmacy</div>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden p-1 text-stone-500"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  clsx(
                    "flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                    isActive
                      ? "bg-sage-100 text-sage-800"
                      : "text-stone-600 hover:bg-khaki-50 hover:text-ink"
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-stone-200 bg-khaki-50/50">
          <div className="text-xs font-medium text-ink truncate">{user?.full_name}</div>
          <div className="text-[11px] text-stone-500 truncate mb-2">
            {user?.roles.join(", ") || "staff"}
          </div>
          <button
            type="button"
            onClick={logout}
            className="w-full btn-secondary text-xs py-1.5"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-stone-200 px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-stone-200 text-stone-600"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-sm font-semibold text-ink truncate">
                {pharmacy?.name || "Village One Pharmacy"}
              </h1>
              <p className="text-xs text-stone-500 truncate">
                {pharmacy ? `${pharmacy.city}, ${pharmacy.state} • DL: ${pharmacy.drug_license_number}` : "Multi-tenant Workspace"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span
              className={clsx(
                "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium border",
                connected
                  ? "bg-sage-50 text-sage-700 border-sage-200"
                  : "bg-stone-100 text-stone-600 border-stone-200"
              )}
            >
              <span
                className={clsx(
                  "h-2 w-2 rounded-full",
                  connected ? "bg-sage-500" : "bg-stone-400"
                )}
              />
              {connected ? (lastEvent ? `Live: ${lastEvent}` : "Live Sync") : "API Ready"}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
