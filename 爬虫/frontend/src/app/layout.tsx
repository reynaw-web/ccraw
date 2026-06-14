import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Review Crawler Debug Standalone",
  description: "Independent review crawler debug workbench",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
