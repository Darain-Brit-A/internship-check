import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Internship Check (experimental)",
  description: "Look for known scam signs in an internship offer before you pay or share anything.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
