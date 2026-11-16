import { useQuery } from "@tanstack/react-query";
import { api, type ExplainRequest } from "../api/client";

/**
 * One expansion. The query key is the request itself, so the browser also
 * de-duplicates: asking for the same section at the same depth twice does not
 * call the server twice. The server has its own cache beyond that.
 */
export function useExplain(request: ExplainRequest | null) {
  return useQuery({
    queryKey: ["explain", request],
    queryFn: async () => (await api.postExplain(request!)).data,
    enabled: request !== null,
    retry: false,
    staleTime: Infinity,
    gcTime: 30 * 60 * 1000,
  });
}
