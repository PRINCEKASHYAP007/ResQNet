import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Multi-Hazard Disaster Response Platform",
  description: "Disaster response and rescue coordination platform",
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
