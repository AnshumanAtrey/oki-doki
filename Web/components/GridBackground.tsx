"use client";

import { useState, useEffect, useCallback, useRef } from "react";

interface GridBackgroundProps {
  className?: string;
}

interface LitCell {
  id: number;
  x: number;
  y: number;
  animationDuration: number;
}

export default function GridBackground({ className }: GridBackgroundProps) {
  const cellSize = 58;
  const getGridInfo = () => {
    if (typeof window === "undefined") {
      return { cols: 0, rows: 0 };
    }

    const cols = Math.ceil(window.innerWidth / cellSize) + 2;
    const rows = Math.ceil(document.documentElement.scrollHeight / cellSize) + 2;
    return { cols, rows };
  };

  const [offsetX, setOffsetX] = useState(0);
  const [litCells, setLitCells] = useState<LitCell[]>([]);

  const nextIdRef = useRef(100);
  const gridInfoRef = useRef({ cols: 0, rows: 0 });

  const createCell = useCallback((): LitCell => {
    const { cols, rows } = gridInfoRef.current;
    const safeCols = Math.max(cols, 1);
    const safeRows = Math.max(rows, 1);
    return {
      id: nextIdRef.current++,
      x: Math.floor(Math.random() * safeCols),
      y: Math.floor(Math.random() * safeRows),
      animationDuration: 2500 + Math.random() * 2000, // 2.5-4.5 seconds
    };
  }, []);

  const handleResize = useCallback(() => {
    if (typeof window === "undefined") return;

    gridInfoRef.current = getGridInfo();

    // Calculate horizontal offset to align with "center top" background position
    setOffsetX((window.innerWidth % cellSize) / 2);
  }, [cellSize]);

  useEffect(() => {
    if (typeof window === "undefined") return;

    const init = () => {
      handleResize();

      const { cols, rows } = gridInfoRef.current;
      const safeCols = Math.max(cols, 1);
      const safeRows = Math.max(rows, 1);

      const initialCount = 10 + Math.floor(Math.random() * 11);
      const initialCells: LitCell[] = [];
      for (let i = 0; i < initialCount; i++) {
        initialCells.push({
          id: i,
          x: Math.floor(Math.random() * safeCols),
          y: Math.floor(Math.random() * safeRows),
          animationDuration: 2500 + Math.random() * 2000,
        });
      }

      setLitCells(initialCells);
    };

    const rafId = window.requestAnimationFrame(init);
    window.addEventListener("resize", handleResize);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", handleResize);
    };
  }, [handleResize]);

  const handleAnimationEnd = useCallback((cellId: number) => {
    setLitCells(prev => {
      const filtered = prev.filter(c => c.id !== cellId);
      const targetCount = 10 + Math.floor(Math.random() * 11); // 10-20
      if (filtered.length < targetCount) {
        return [...filtered, createCell()];
      }
      return [...filtered, createCell()];
    });
  }, [createCell]);

  return (
    <div
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className || ""}`}
      style={{
        backgroundImage: `
          linear-gradient(to right, rgba(59, 107, 168, 0.15) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(59, 107, 168, 0.15) 1px, transparent 1px)
        `,
        backgroundSize: `${cellSize}px ${cellSize}px`,
        backgroundPosition: "center top",
      }}
    >
      {litCells.map(cell => (
        <div
          key={cell.id}
          className="absolute animate-cell-pulse"
          style={{
            left: offsetX + cell.x * cellSize + 1,
            top: cell.y * cellSize + 1,
            width: cellSize - 2,
            height: cellSize - 2,
            backgroundColor: "rgba(0, 60, 255, 0.09)",
            animationDuration: `${cell.animationDuration}ms`,
          }}
          onAnimationEnd={() => handleAnimationEnd(cell.id)}
        />
      ))}
    </div>
  );
}
