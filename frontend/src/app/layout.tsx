import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Elden Ring Lore Archaeologist",
  description: "GraphRAG-powered lore engine for the Lands Between",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
