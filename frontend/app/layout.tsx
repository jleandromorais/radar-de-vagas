import type { Metadata } from "next";
import { Bebas_Neue, Nunito } from "next/font/google";
import { Atmosphere, SplashScreen } from "@/components/Chrome";
import { Nav } from "@/components/Nav";
import { ToastProvider } from "@/components/Toast";
import "./globals.css";

const bebas = Bebas_Neue({
  variable: "--font-bebas",
  weight: "400",
  subsets: ["latin", "latin-ext"],
});

const nunito = Nunito({
  variable: "--font-nunito",
  weight: ["200", "300", "400", "500", "600"],
  subsets: ["latin", "latin-ext"],
});

export const metadata: Metadata = {
  title: "Automação Currículo",
  description: "Compare seus currículos com vagas, saiba qual enviar e acompanhe suas candidaturas.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="pt-BR" className={`dark ${bebas.variable} ${nunito.variable} h-full antialiased`}>
      <body className="min-h-full bg-main font-sans text-on-main">
        <Atmosphere />
        <SplashScreen />
        <ToastProvider>
          <Nav />
          <main className="mx-auto w-full max-w-6xl px-4 pb-24 pt-32 sm:px-6 lg:px-8">{children}</main>
        </ToastProvider>
      </body>
    </html>
  );
}
