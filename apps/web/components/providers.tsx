"use client";

import * as React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { isApiError, onUnauthorized } from "@/lib/api";
import { ThemeProvider } from "@/lib/theme";
import { TooltipProvider } from "@/components/ui/tooltip";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: (count, err) => {
              if (isApiError(err) && err.status >= 400 && err.status < 500) return false;
              return count < 2;
            },
          },
          mutations: { retry: false },
        },
      }),
  );
  return (
    <ThemeProvider>
      <QueryClientProvider client={client}>
        <TooltipProvider>
          <UnauthorizedRedirect />
          {children}
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

function UnauthorizedRedirect() {
  const router = useRouter();
  const pathname = usePathname();
  React.useEffect(() => {
    onUnauthorized(() => {
      if (pathname.startsWith("/login") || pathname.startsWith("/register")) return;
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    });
    return () => onUnauthorized(null);
  }, [router, pathname]);
  return null;
}
