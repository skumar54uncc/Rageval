"use client";

import type { ReactNode } from "react";
import { ThemeProvider as NextThemesProvider } from "next-themes";

type Props = { children: ReactNode };

export function ThemeProviders({ children }: Props) {
  return (
    <NextThemesProvider
      attribute="class"
      defaultTheme="dark"
      enableSystem={false}
      themes={["light", "dark"]}
      storageKey="graphrag-eval-dashboard-theme"
      disableTransitionOnChange
    >
      {children}
    </NextThemesProvider>
  );
}
