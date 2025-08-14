import React from 'react';
import styles from './LoadingSpinner.module.css';

interface LoadingSpinnerProps {
  message?: string;
  size?: 'small' | 'medium' | 'large';
  className?: string;
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({
  message = 'Loading...',
  size = 'medium',
  className = ''
}) => {
  return (
    <div className={`${styles.container} ${styles[size]} ${className}`}>
      <div className={styles.content}>
        <div className={styles.spinner}>🔄</div>
        <div className={styles.message}>{message}</div>
      </div>
    </div>
  );
};

export default LoadingSpinner;