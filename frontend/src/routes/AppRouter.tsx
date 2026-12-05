import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { OverviewPage } from "@/pages/dashboard/OverviewPage";
import { InventoryPage } from "@/pages/inventory/InventoryPage";
import { MedicinesPage } from "@/pages/medicines/MedicinesPage";
import { PurchasesPage, SuppliersPage } from "@/pages/inventory/SuppliersPurchasesPage";
import { OrdersPage } from "@/pages/orders/OrdersPage";
import { PrescriptionsPage } from "@/pages/prescriptions/PrescriptionsPage";
import { CustomersPage } from "@/pages/customers/CustomersPage";
import { BookingsPage } from "@/pages/bookings/BookingsPage";
import { BillingPage, PaymentsPage } from "@/pages/billing/BillingPaymentsPage";
import { DeliveryPage } from "@/pages/delivery/DeliveryPage";
import { WhatsAppPage } from "@/pages/whatsapp/WhatsAppPage";
import { AIAssistantPage } from "@/pages/analytics/AIAssistantPage";
import { AnalyticsPage } from "@/pages/analytics/AnalyticsPage";
import { SettingsPage, StaffPage } from "@/pages/settings/StaffSettingsPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream text-sm text-stone-600">
        Loading Village One...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<OverviewPage />} />
        <Route path="inventory" element={<InventoryPage defaultTab="inventory" />} />
        <Route path="medicines" element={<MedicinesPage />} />
        <Route path="batches" element={<InventoryPage defaultTab="batches" />} />
        <Route path="stock" element={<InventoryPage defaultTab="stock" />} />
        <Route path="purchases" element={<PurchasesPage />} />
        <Route path="suppliers" element={<SuppliersPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="prescriptions" element={<PrescriptionsPage />} />
        <Route path="customers" element={<CustomersPage />} />
        <Route path="bookings" element={<BookingsPage />} />
        <Route path="billing" element={<BillingPage />} />
        <Route path="payments" element={<PaymentsPage />} />
        <Route path="delivery" element={<DeliveryPage />} />
        <Route path="whatsapp" element={<WhatsAppPage />} />
        <Route path="ai-assistant" element={<AIAssistantPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="staff" element={<StaffPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
