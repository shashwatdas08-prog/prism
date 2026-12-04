"use client";

import { useEffect, useState, useRef } from "react";
import { formatINR, formatNumber } from "@/lib/format";

interface AnimatedNumberProps {
  value: number | string;
  isCurrency?: boolean;
  duration?: number; // ms, default 800
}

export function AnimatedNumber({ value, isCurrency = true, duration = 800, animationKey }: AnimatedNumberProps & { animationKey?: string | number }) {
  // If value is non-numeric or string like "Not run", render immediately
  if (typeof value !== "number" || isNaN(value)) {
    return <>{value}</>;
  }

  const [displayValue, setDisplayValue] = useState<number>(0);
  const startTimeRef = useRef<number | null>(null);
  const animationFrameRef = useRef<number | null>(null);

  useEffect(() => {
    // Reset displayValue to 0 whenever animationKey changes (e.g. new audit run completes)
    setDisplayValue(0);
    startTimeRef.current = null;

    const targetVal = value;
    if (targetVal === 0) return;

    const animate = (timestamp: number) => {
      if (!startTimeRef.current) {
        startTimeRef.current = timestamp;
      }
      const elapsed = timestamp - startTimeRef.current;
      const progress = Math.min(elapsed / duration, 1);
      
      // Ease-out curve: 1 - pow(1 - x, 3)
      const easeOutProgress = 1 - Math.pow(1 - progress, 3);
      
      const current = 0 + (targetVal - 0) * easeOutProgress;
      setDisplayValue(current);

      if (progress < 1) {
        animationFrameRef.current = requestAnimationFrame(animate);
      } else {
        setDisplayValue(targetVal);
      }
    };

    animationFrameRef.current = requestAnimationFrame(animate);

    return () => {
      if (animationFrameRef.current !== null) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [value, animationKey, duration]);

  const rounded = Math.round(displayValue);

  if (isCurrency) {
    return <>{formatINR(rounded)}</>;
  }

  return <>{formatNumber(rounded)}</>;
}
