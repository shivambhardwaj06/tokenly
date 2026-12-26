import React, { useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';

const LINES = ['Turn images into', 'pure tokens.'];
const DIGITS = '0123456789';

const ReactiveHeadline = React.forwardRef(function ReactiveHeadline(_props, ref) {
  const charRefs = useRef(new Map());
  const timersRef = useRef(new Map());
  const [activeMap, setActiveMap] = useState({});
  const reducedMotionRef = useRef(false);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    reducedMotionRef.current = mq.matches;
    const handler = (e) => {
      reducedMotionRef.current = e.matches;
    };
    mq.addEventListener?.('change', handler);
    return () => {
      mq.removeEventListener?.('change', handler);
      timersRef.current.forEach((t) => clearTimeout(t));
    };
  }, []);

  const triggerChar = useCallback((key) => {
    if (reducedMotionRef.current) return;
    if (timersRef.current.has(key)) return; // avoid flicker while already swapped

    const jitterX = (Math.random() - 0.5) * 4;
    const jitterRot = (Math.random() - 0.5) * 14;
    const randomDigit = DIGITS[Math.floor(Math.random() * DIGITS.length)];
    setActiveMap((prev) => ({
      ...prev,
      [key]: { x: jitterX, rot: jitterRot, glyph: randomDigit },
    }));

    const t1 = setTimeout(() => {
      setActiveMap((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
      timersRef.current.delete(key);
    }, 185);
    timersRef.current.set(key, t1);
  }, []);

  // Expose particle-splash proximity trigger to ParticleField
  useImperativeHandle(
    ref,
    () => ({
      checkSplashPoints(points) {
        if (reducedMotionRef.current || !points?.length) return;
        charRefs.current.forEach((el, key) => {
          if (!el || timersRef.current.has(key)) return;
          const rect = el.getBoundingClientRect();
          for (let i = 0; i < points.length; i++) {
            const pt = points[i];
            if (
              pt.x >= rect.left - 16 &&
              pt.x <= rect.right + 16 &&
              pt.y >= rect.top - 16 &&
              pt.y <= rect.bottom + 16
            ) {
              triggerChar(key);
              break;
            }
          }
        });
      },
    }),
    [triggerChar]
  );

  return (
    <h1
      aria-label="Turn images into pure tokens."
      className="select-none text-center font-extrabold text-white tracking-hero leading-[0.98]"
      style={{ fontSize: 'clamp(2.65rem, 8.2vw, 7.25rem)' }}
    >
      {LINES.map((line, lineIdx) => (
        <span key={lineIdx} className="block whitespace-nowrap" aria-hidden="true">
          {Array.from(line).map((char, charIdx) => {
            const key = `${lineIdx}-${charIdx}`;
            if (char === ' ') {
              return (
                <span key={key} className="inline-block w-[0.26em]">
                  &nbsp;
                </span>
              );
            }
            const state = activeMap[key];
            const isActive = Boolean(state);
            return (
              <span
                key={key}
                ref={(el) => {
                  if (el) charRefs.current.set(key, el);
                  else charRefs.current.delete(key);
                }}
                onPointerEnter={() => triggerChar(key)}
                className={`hero-char ${isActive ? 'hero-char-active' : ''}`}
                style={
                  isActive
                    ? {
                        transform: `translate3d(${state.x}px, -0.14em, 0) rotate(${state.rot}deg) scale(1.06)`,
                      }
                    : undefined
                }
              >
                {state?.glyph ?? char}
              </span>
            );
          })}
        </span>
      ))}
    </h1>
  );
});

export default ReactiveHeadline;
