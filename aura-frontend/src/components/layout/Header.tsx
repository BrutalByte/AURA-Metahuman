import React from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { ThemeToggle } from './ThemeToggle';
import { Menu, PanelLeftClose, PanelLeftOpen } from 'lucide-react';

interface HeaderProps {
  onMenuClick: () => void;
  onToggleCollapse?: () => void;
  sidebarCollapsed?: boolean;
  className?: string;
}

export const Header: React.FC<HeaderProps> = ({ 
  onMenuClick, 
  onToggleCollapse, 
  sidebarCollapsed = false, 
  className 
}) => {
  return (
    <header className={cn(
      "flex h-16 items-center justify-between border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 px-4 lg:px-6",
      className
    )}>
      {/* Left side controls */}
      <div className="flex items-center space-x-2">
        {/* Mobile menu button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onMenuClick}
          className="md:hidden"
          aria-label="Open sidebar"
        >
          <Menu className="h-5 w-5" />
        </Button>

        {/* Tablet collapse toggle */}
        {onToggleCollapse && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleCollapse}
            className="hidden md:flex xl:hidden"
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {sidebarCollapsed ? (
              <PanelLeftOpen className="h-5 w-5" />
            ) : (
              <PanelLeftClose className="h-5 w-5" />
            )}
          </Button>
        )}

        {/* Page title - hidden on mobile, shown on tablet and desktop */}
        <div className="hidden md:flex md:items-center">
          <h1 className="text-lg font-semibold">
            AURA Assistant
          </h1>
        </div>
      </div>

      {/* Right side actions */}
      <div className="flex items-center space-x-2">
        <ThemeToggle />
      </div>
    </header>
  );
};