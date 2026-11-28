import type { Metadata, Viewport } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const spaceGrotesk = Space_Grotesk({
  variable: "--font-space",
  subsets: ["latin"],
  weight: ["600", "700"],
});

export const metadata: Metadata = {
  title: "Voxara",
  applicationName: "Voxara",
  description:
    "Voxara — Intelligence behind voice. Record customer conversations, transcribe Tamil-English speech, extract structured insights, and generate professional consultation reports.",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/voxara-logo.png", type: "image/png" },
    ],
    apple: [
      { url: "/voxara-logo.png", type: "image/png" },
    ],
    shortcut: ["/voxara-logo.png"],
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F4F8FD" },
    { media: "(prefers-color-scheme: dark)", color: "#09111D" },
  ],
};

// Runs before React hydrates: honour the saved choice (migrating the legacy key),
// otherwise follow the system preference. Prevents a theme flash.
const THEME_INIT_SCRIPT = `(function(){try{var s=localStorage.getItem('voxara_theme')||localStorage.getItem('insurevoice_theme');var d=s?s==='dark':window.matchMedia('(prefers-color-scheme: dark)').matches;var r=document.documentElement;r.classList.toggle('dark',d);r.setAttribute('data-theme',d?'dark':'light');}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body suppressHydrationWarning className={`${inter.variable} ${spaceGrotesk.variable} antialiased`}>
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}
