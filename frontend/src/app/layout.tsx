import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'ER Route Optimizer | AI Emergency Routing',
  description:
    'AI-powered emergency vehicle routing using traffic prediction, hospital load scoring, and dynamic A* pathfinding.',
  keywords: ['emergency routing', 'AI', 'ambulance', 'traffic prediction', 'A* algorithm'],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"
        />
      </head>
      <body className="bg-background text-text-primary antialiased">{children}</body>
    </html>
  );
}
