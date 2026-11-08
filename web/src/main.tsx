import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { ApiError } from "./api/client";
import "./index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Retrieval is deterministic and the corpus is read-only, so refetching
      // on window focus would spend CPU re-answering an identical question.
      refetchOnWindowFocus: false,
      staleTime: 60_000,
      retry: (attempt, error) => {
        // Retry only what retrying can fix. A 422 or 404 will fail the same
        // way forever; a 429 or 503 is the server asking us to wait.
        if (error instanceof ApiError) return error.isTransient && attempt < 2;
        return attempt < 1;
      },
      retryDelay: (attempt, error) => {
        const suggested =
          error instanceof ApiError && error.retryAfterSeconds
            ? error.retryAfterSeconds * 1000
            : 0;
        return Math.max(suggested, 500 * 2 ** attempt);
      },
    },
    mutations: { retry: false },
  },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
