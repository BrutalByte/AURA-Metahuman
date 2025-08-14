import React, { useMemo } from 'react';
import { FixedSizeGrid as Grid } from 'react-window';
import { ServiceInfo } from '../types';
import ServiceCard from '../ServiceCard';

interface VirtualizedServiceGridProps {
  services: ServiceInfo[];
  selectedService: string | null;
  onSelect: (serviceName: string) => void;
  onAction: (serviceName: string, action: string) => Promise<void>;
  actionLoading: string | null;
  onShowLogs: (serviceName: string) => void;
  containerWidth: number;
  containerHeight: number;
}

const CARD_WIDTH = 420; // Including gap
const CARD_HEIGHT = 300;

const VirtualizedServiceGrid: React.FC<VirtualizedServiceGridProps> = ({
  services,
  selectedService,
  onSelect,
  onAction,
  actionLoading,
  onShowLogs,
  containerWidth,
  containerHeight,
}) => {
  const { columnCount, rowCount } = useMemo(() => {
    const cols = Math.floor(containerWidth / CARD_WIDTH) || 1;
    const rows = Math.ceil(services.length / cols);
    return { columnCount: cols, rowCount: rows };
  }, [containerWidth, services.length]);

  const Cell = ({ columnIndex, rowIndex, style }: any) => {
    const serviceIndex = rowIndex * columnCount + columnIndex;
    const service = services[serviceIndex];

    if (!service) {
      return <div style={style} />;
    }

    return (
      <div style={{ ...style, padding: '0.75rem' }}>
        <ServiceCard
          service={service}
          isSelected={selectedService === service.name}
          onSelect={onSelect}
          onAction={onAction}
          actionLoading={actionLoading}
          onShowLogs={onShowLogs}
        />
      </div>
    );
  };

  // Only use virtualization for large lists
  if (services.length < 20) {
    return (
      <div className="services-grid">
        {services.map((service) => (
          <ServiceCard
            key={service.name}
            service={service}
            isSelected={selectedService === service.name}
            onSelect={onSelect}
            onAction={onAction}
            actionLoading={actionLoading}
            onShowLogs={onShowLogs}
          />
        ))}
      </div>
    );
  }

  return (
    <Grid
      columnCount={columnCount}
      columnWidth={CARD_WIDTH}
      height={containerHeight}
      rowCount={rowCount}
      rowHeight={CARD_HEIGHT}
      width={containerWidth}
    >
      {Cell}
    </Grid>
  );
};

export default VirtualizedServiceGrid;