import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { MessageCircle, Network, Activity, Settings } from 'lucide-react';


export default function Home() {
  return (
    <div className="h-full p-6">
      <div className="max-w-4xl mx-auto">
        <section className="text-center mb-12">
          <h1 className="text-4xl font-bold tracking-tight mb-4">
            Welcome to AURA
          </h1>
          <p className="text-xl text-muted-foreground mb-8 max-w-2xl mx-auto">
            Advanced Unified Responsive Assistant - Your privacy-first AI companion
            that runs entirely on your local machine.
          </p>
          <div className="flex gap-4 justify-center">
            <Button size="lg" asChild>
              <Link href="/chat">
                Start Chatting
              </Link>
            </Button>
            <Button variant="outline" size="lg" asChild>
              <Link href="/system">
                System Status
              </Link>
            </Button>
          </div>
        </section>

        <section className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-12">
          <Link href="/chat">
            <Card className="hover:shadow-md transition-shadow cursor-pointer">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <MessageCircle className="h-5 w-5" />
                  Chat Interface
                </CardTitle>
                <CardDescription>
                  Natural conversation with AI using text, voice, and file uploads
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">
                  Multi-modal interaction with real-time streaming responses and rich content support.
                </p>
              </CardContent>
            </Card>
          </Link>

          <Link href="/knowledge">
            <Card className="hover:shadow-md transition-shadow cursor-pointer">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Network className="h-5 w-5" />
                  Knowledge Graph
                </CardTitle>
                <CardDescription>
                  Interactive visualization of your knowledge and connections
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">
                  Explore relationships and entities in an interactive 3D graph powered by Neo4j.
                </p>
              </CardContent>
            </Card>
          </Link>

          <Link href="/system">
            <Card className="hover:shadow-md transition-shadow cursor-pointer">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Activity className="h-5 w-5" />
                  System Monitor
                </CardTitle>
                <CardDescription>
                  Real-time health monitoring and performance metrics
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">
                  Keep track of all AURA services with live dashboards and alerts.
                </p>
              </CardContent>
            </Card>
          </Link>

          <Link href="/settings">
            <Card className="hover:shadow-md transition-shadow cursor-pointer">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Settings className="h-5 w-5" />
                  Settings
                </CardTitle>
                <CardDescription>
                  Configure your AURA preferences and system settings
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">
                  Customize appearance, chat preferences, and system configuration.
                </p>
              </CardContent>
            </Card>
          </Link>
        </section>

        <section className="text-center">
          <h2 className="text-2xl font-semibold mb-4">
            Built with Modern Technologies
          </h2>
          <div className="flex flex-wrap justify-center gap-4 text-sm text-muted-foreground">
            <span className="px-3 py-1 bg-muted rounded-full">Next.js 14+</span>
            <span className="px-3 py-1 bg-muted rounded-full">React 18+</span>
            <span className="px-3 py-1 bg-muted rounded-full">TypeScript</span>
            <span className="px-3 py-1 bg-muted rounded-full">Tailwind CSS</span>
            <span className="px-3 py-1 bg-muted rounded-full">shadcn/ui</span>
            <span className="px-3 py-1 bg-muted rounded-full">Socket.io</span>
            <span className="px-3 py-1 bg-muted rounded-full">D3.js</span>
          </div>
        </section>


      </div>
    </div>
  );
}
