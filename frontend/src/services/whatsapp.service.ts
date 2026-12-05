import { apiRequest } from "./api";
import type { WhatsAppAccountStatus, WhatsAppConversation, WhatsAppMessage } from "@/types";

export const whatsappService = {
  getAccount: () => apiRequest<WhatsAppAccountStatus>("/whatsapp/account"),

  connectAccount: (payload: {
    phone_number_id: string;
    business_account_id: string;
    display_phone_number: string;
    access_token?: string;
    app_secret?: string;
    verify_token?: string;
    is_active: boolean;
  }) =>
    apiRequest<WhatsAppAccountStatus>("/whatsapp/account", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  testAccount: () =>
    apiRequest<{ ok: boolean; mode: string; message?: string; details?: Record<string, unknown> }>(
      "/whatsapp/account/test",
      { method: "POST" }
    ),

  listConversations: () => apiRequest<WhatsAppConversation[]>("/whatsapp/conversations"),

  listMessages: (conversationId: string) =>
    apiRequest<WhatsAppMessage[]>(`/whatsapp/conversations/${conversationId}/messages`),

  sendMessage: (payload: {
    customer_id: string;
    message_type: "text" | "template";
    content: string;
    template_name?: string;
  }) =>
    apiRequest<WhatsAppMessage>("/whatsapp/send", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listTemplates: () =>
    apiRequest<Array<{ id: string; name: string; category: string; body_text: string; approval_status: string }>>(
      "/whatsapp/templates"
    ),

  createTemplate: (payload: { name: string; category: string; body_text: string }) =>
    apiRequest("/whatsapp/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
