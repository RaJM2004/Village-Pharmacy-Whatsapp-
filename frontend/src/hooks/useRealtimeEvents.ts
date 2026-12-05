import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getWsBaseUrl } from "@/services/api";

export function useRealtimeEvents(pharmacyId?: string | null) {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<string | null>(null);

  useEffect(() => {
    if (!pharmacyId) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(`${getWsBaseUrl()}/ws/${pharmacyId}`);
      ws.onopen = () => setConnected(true);
      ws.onclose = () => setConnected(false);
      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          setLastEvent(parsed.event || "update");
          queryClient.invalidateQueries({ queryKey: ["overview"] });
          queryClient.invalidateQueries({ queryKey: ["orders"] });
          queryClient.invalidateQueries({ queryKey: ["prescriptions"] });
          queryClient.invalidateQueries({ queryKey: ["notifications"] });
          queryClient.invalidateQueries({ queryKey: ["whatsapp-conversations"] });
        } catch {
          // ignore malformed event
        }
      };
    } catch {
      setConnected(false);
    }
    return () => {
      ws?.close();
    };
  }, [pharmacyId, queryClient]);

  return { connected, lastEvent };
}
