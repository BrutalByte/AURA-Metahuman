'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Separator } from '@/components/ui/separator';
import { 
  MessageCircle, 
  Network, 
  Activity, 
  Settings, 
  X,
  Bot
} from 'lucide-react';

interface SidebarProps {
  onClose?: () => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}

const navigationItems = [
  {
    name: 'Chat',
    href: '/chat',
    icon: MessageCircle,
    description: 'Conversation with AURA'
  },
  {
    name: 'Knowledge',
    href: '/knowledge',
    icon: Network,
    description: 'Knowledge graph visualization'
  },
  {
    name: 'System',
    href: '/system',
    icon: Activity,
    description: 'Health monitoring dashboard'
  },
  {
    name: 'Settings',
    href: '/settings',
    icon: Settings,
    description: 'Application preferences'
  }
];

export const Sidebar: React.FC<SidebarProps> = ({ onClose, collapsed = false, onToggleCollapse }) => {
  const pathname = usePathname();

  return (
    <div className={cn(
      "flex h-full flex-col bg-background border-r transition-all duration-300",
      collapsed ? "w-16" : "w-full"
    )}>
      {/* Header */}
      <div className={cn(
        "flex h-16 items-center",
        collapsed ? "justify-center px-2" : "justify-between px-6"
      )}>
        <Link 
          href="/" 
          className={cn(
            "flex items-center font-semibold text-lg",
            collapsed ? "space-x-0" : "space-x-2"
          )}
        >
          <Bot className="h-6 w-6 text-primary" />
          {!collapsed && <span>AURA</span>}
        </Link>
        
        {/* Close button for mobile */}
        {onClose && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="md:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </Button>
        )}
      </div>

      <Separator />

      {/* Navigation */}
      <nav className={cn(
        "flex-1 space-y-1",
        collapsed ? "p-2" : "p-4"
      )} role="navigation" aria-label="Sidebar navigation">
        {navigationItems.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                "flex items-center rounded-lg text-sm font-medium transition-colors",
                "hover:bg-accent hover:text-accent-foreground",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                collapsed 
                  ? "justify-center p-3" 
                  : "space-x-3 px-3 py-2",
                isActive 
                  ? "bg-accent text-accent-foreground" 
                  : "text-muted-foreground"
              )}
              aria-current={isActive ? 'page' : undefined}
              title={collapsed ? item.name : undefined}
            >
              <Icon className="h-5 w-5 flex-shrink-0" />
              {!collapsed && (
                <div className="flex flex-col">
                  <span>{item.name}</span>
                  <span className="text-xs text-muted-foreground">
                    {item.description}
                  </span>
                </div>
              )}
            </Link>
          );
        })}
      </nav>

      <Separator />

      {/* Footer */}
      <div className={cn(collapsed ? "p-2" : "p-4")}>
        <div className={cn(
          "rounded-lg bg-muted",
          collapsed ? "p-2 flex justify-center" : "p-3"
        )}>
          {collapsed ? (
            <div 
              className="h-2 w-2 rounded-full bg-green-500" 
              title="System Online - All services running normally"
            />
          ) : (
            <>
              <div className="flex items-center space-x-2">
                <div className="h-2 w-2 rounded-full bg-green-500" />
                <span className="text-sm font-medium">System Online</span>
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                All services running normally
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
};