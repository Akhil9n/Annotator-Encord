import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  variable: "--font-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Video Annotation Dashboard",
  description: "Annotate and label video content efficiently",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} dark`}>
      <body>
        <div className="min-h-screen bg-zinc-950 text-zinc-100">
          {children}
        </div>
      </body>
    </html>
  );
}
