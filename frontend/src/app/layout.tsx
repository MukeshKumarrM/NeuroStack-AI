import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/layout/Providers";

export const metadata: Metadata = {
  title: "NeuroStack AI — Build. Train. Deploy. Monitor.",
  description:
    "Enterprise-grade AI development platform. Train ML models, deploy APIs, monitor performance — all in one place.",
  icons: { icon: "/favicon.ico" },
  openGraph: {
    title: "NeuroStack AI",
    description: "The enterprise AI platform for teams that ship.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
