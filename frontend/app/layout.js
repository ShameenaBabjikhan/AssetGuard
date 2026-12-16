import "./globals.css";
import { AuthProvider } from "../hooks/useAuth";

export const metadata = {
  title: "AssetGuard AI | Predictive Maintenance Platform",
  description: "Intelligent Asset Health Monitoring and Predictive Maintenance System",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
