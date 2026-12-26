import React, { useEffect, useRef } from 'react';

const PILL_LABELS = ['OCR', 'JSON', 'Markdown', 'Vision AI', 'Prompt-Ready', 'Tokens'];

function randomBetween(min, max) {
  return min + Math.random() * (max - min);
}

function pickShape() {
  const r = Math.random();
  if (r < 0.72) return 'circle';
  if (r < 0.84) return 'square';
  if (r < 0.92) return 'triangle';
  return 'plus';
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
}

export default function ParticleField({
  onCanvasClick,
  onAirborneParticles,
  paused = false,
}) {
  const canvasRef = useRef(null);
  const pausedRef = useRef(paused);
  const onClickRef = useRef(onCanvasClick);
  const onSplashRef = useRef(onAirborneParticles);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);
  useEffect(() => {
    onClickRef.current = onCanvasClick;
  }, [onCanvasClick]);
  useEffect(() => {
    onSplashRef.current = onAirborneParticles;
  }, [onAirborneParticles]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext('2d');
    if (!ctx) return undefined;

    const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    let reducedMotion = motionQuery.matches;
    const onMotionChange = (e) => {
      reducedMotion = e.matches;
    };
    motionQuery.addEventListener?.('change', onMotionChange);

    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    let particles = [];
    let pills = [];
    let ripples = [];
    let rafId = 0;
    let lastTime = performance.now();
    let elapsed = 0;
    let lastSplashEmit = 0;

    const pointer = {
      x: -9999,
      y: -9999,
      px: -9999,
      py: -9999,
      vx: 0,
      vy: 0,
      active: false,
      lastMove: 0,
    };

    const getBedTop = () => height * 0.7;

    const initEntities = () => {
      const bedTop = getBedTop();
      const bedHeight = height - bedTop;
      const isMobile = width < 640;
      const count = isMobile ? 165 : Math.min(390, Math.max(240, Math.floor((width * bedHeight) / 920)));

      particles = [];
      for (let i = 0; i < count; i++) {
        // Dense near bottom, tapering slightly toward the wave crest
        const yBias = Math.pow(Math.random(), 0.72);
        const homeX = Math.random() * width;
        const crestOffset =
          Math.sin((homeX / width) * Math.PI * 2.2) * (isMobile ? 10 : 18);
        const homeY = bedTop + crestOffset + yBias * (bedHeight - 8);
        const size = randomBetween(2, isMobile ? 4.8 : 6);
        const shape = pickShape();

        particles.push({
          x: homeX,
          y: Math.min(height - size, Math.max(bedTop - 20, homeY)),
          vx: 0,
          vy: 0,
          homeX,
          homeY,
          size,
          shape,
          alpha: randomBetween(0.72, 1),
          angle: Math.random() * Math.PI * 2,
          vAngle: randomBetween(-0.04, 0.04),
          phase: Math.random() * Math.PI * 2,
          waveAmp: randomBetween(3.5, 9.5),
          restitution: randomBetween(0.32, 0.56),
          floating: false,
        });
      }

      // Build 6 crisp floating white pill badges embedded inside the wave
      const pillFontSize = isMobile ? 11.5 : 13.5;
      const pillHeight = isMobile ? 28 : 34;
      const padX = isMobile ? 12 : 16;
      ctx.font = `600 ${pillFontSize}px "Plus Jakarta Sans", Inter, system-ui, sans-serif`;

      pills = PILL_LABELS.map((label, idx) => {
        const textWidth = ctx.measureText(label).width;
        const w = textWidth + padX * 2;
        const cols = isMobile ? 3 : 6;
        const col = idx % cols;
        const row = Math.floor(idx / cols);
        const slotWidth = width / (cols + 0.5);
        const xCenter =
          isMobile
            ? slotWidth * (col + 0.75) + randomBetween(-8, 8)
            : width * (0.12 + (idx / (PILL_LABELS.length - 1)) * 0.76) + randomBetween(-14, 14);
        const yBase = isMobile
          ? bedTop + 26 + row * (pillHeight + 16)
          : bedTop + randomBetween(18, Math.max(36, bedHeight * 0.58));

        return {
          label,
          w,
          h: pillHeight,
          fontSize: pillFontSize,
          x: Math.max(w / 2 + 12, Math.min(width - w / 2 - 12, xCenter)),
          y: Math.min(height - pillHeight / 2 - 12, yBase),
          homeX: Math.max(w / 2 + 12, Math.min(width - w / 2 - 12, xCenter)),
          homeY: Math.min(height - pillHeight / 2 - 12, yBase),
          vx: 0,
          vy: 0,
          angle: randomBetween(-0.1, 0.1),
          vAngle: 0,
          homeAngle: randomBetween(-0.08, 0.08),
          phase: idx * 1.15 + Math.random() * 0.8,
        };
      });
    };

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      initEntities();
    };

    const triggerRipple = (cx, cy, strength = 1) => {
      ripples.push({ x: cx, y: cy, radius: 10, maxRadius: Math.min(width, height) * 0.42, alpha: 0.48 });

      if (reducedMotion) return;

      const blastRadius = Math.max(200, width * 0.22);
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        const dx = p.x - cx;
        const dy = p.y - cy;
        const dist = Math.hypot(dx, dy);
        if (dist < blastRadius) {
          const force = (1 - dist / blastRadius) * strength;
          const nx = dist > 0.01 ? dx / dist : randomBetween(-1, 1);
          const ny = dist > 0.01 ? dy / dist : -1;
          p.vx += nx * force * randomBetween(4, 10) + randomBetween(-2, 2);
          p.vy += (ny * force * 9 - force * randomBetween(7, 15));
          p.vAngle += randomBetween(-0.18, 0.18) * force;
          p.floating = true;
        }
      }

      for (let i = 0; i < pills.length; i++) {
        const pill = pills[i];
        const dx = pill.x - cx;
        const dy = pill.y - cy;
        const dist = Math.hypot(dx, dy);
        if (dist < blastRadius * 1.15) {
          const force = (1 - dist / (blastRadius * 1.15)) * strength;
          const nx = dist > 0.01 ? dx / dist : randomBetween(-1, 1);
          pill.vx += nx * force * 7 + randomBetween(-1.5, 1.5);
          pill.vy -= force * randomBetween(11, 17);
          pill.vAngle += randomBetween(-0.08, 0.08) * force;
        }
      }
    };

    const drawParticle = (p) => {
      ctx.globalAlpha = p.alpha;
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = '#FFFFFF';

      if (p.shape === 'circle') {
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size * 0.55, 0, Math.PI * 2);
        ctx.fill();
        return;
      }

      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.angle);
      const s = p.size * 1.15;

      if (p.shape === 'square') {
        ctx.fillRect(-s / 2, -s / 2, s, s);
      } else if (p.shape === 'triangle') {
        ctx.beginPath();
        ctx.moveTo(0, -s * 0.62);
        ctx.lineTo(s * 0.58, s * 0.48);
        ctx.lineTo(-s * 0.58, s * 0.48);
        ctx.closePath();
        ctx.fill();
      } else if (p.shape === 'plus') {
        const arm = Math.max(1.2, s * 0.24);
        ctx.fillRect(-s * 0.65, -arm / 2, s * 1.3, arm);
        ctx.fillRect(-arm / 2, -s * 0.65, arm, s * 1.3);
      }
      ctx.restore();
    };

    const drawPill = (pill) => {
      ctx.save();
      ctx.translate(pill.x, pill.y);
      ctx.rotate(pill.angle);

      // Subtle floating shadow for crisp separation
      ctx.shadowColor = 'rgba(0, 0, 0, 0.16)';
      ctx.shadowBlur = 14;
      ctx.shadowOffsetY = 4;

      ctx.fillStyle = '#FFFFFF';
      drawRoundedRect(ctx, -pill.w / 2, -pill.h / 2, pill.w, pill.h, pill.h / 2);
      ctx.fill();

      ctx.shadowColor = 'transparent';
      ctx.fillStyle = '#121212';
      ctx.font = `600 ${pill.fontSize}px "Plus Jakarta Sans", Inter, system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pill.label, 0, 0.5);
      ctx.restore();
    };

    const stepPhysics = (dtScale) => {
      const pointerActive = pointer.active && performance.now() - pointer.lastMove < 180;
      const pointerSpeed = Math.hypot(pointer.vx, pointer.vy);
      const repulseRadius = width < 640 ? 95 : 145;
      const gravity = 0.28;
      const airbornePoints = [];
      const headlineZoneY = height * 0.58;

      // Particles
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        const waveY =
          Math.sin(elapsed * 1.15 + p.homeX * 0.008 + p.phase) * p.waveAmp +
          Math.cos(elapsed * 0.65 + p.homeY * 0.015) * 3.0;
        const waveX = Math.sin(elapsed * 0.8 + p.phase) * 5.0;

        const targetX = p.homeX + waveX;
        const targetY = Math.min(height - p.size, p.homeY + waveY);

        if (pointerActive) {
          const dx = p.x - pointer.x;
          const dy = p.y - pointer.y;
          const dist = Math.hypot(dx, dy);
          if (dist < repulseRadius) {
            const strength = 1 - dist / repulseRadius;
            const nx = dist > 0.01 ? dx / dist : randomBetween(-1, 1);
            const ny = dist > 0.01 ? dy / dist : -1;
            const speedBoost = Math.min(1.8, 0.55 + pointerSpeed * 0.035);
            // Fluid upward splash bias!
            p.vx += (nx * strength * 4.2 + pointer.vx * strength * 0.14) * speedBoost;
            p.vy += (ny * strength * 4.0 - strength * 3.8 * speedBoost);
            p.vAngle += (Math.random() - 0.5) * 0.08 * strength;
            p.floating = true;
          }
        }

        const distFromHome = Math.hypot(p.x - targetX, p.y - targetY);
        if (p.floating || p.y < targetY - 6) {
          p.vy += gravity * dtScale;
          // Gentle homing on X once descending
          p.vx += (targetX - p.x) * 0.0032 * dtScale;
          p.vx *= Math.pow(0.968, dtScale);
          p.vy *= Math.pow(0.985, dtScale);
        } else {
          // Soft elastic wave settlement inside the bed
          p.vx += (targetX - p.x) * 0.025 * dtScale;
          p.vy += (targetY - p.y) * 0.028 * dtScale;
          p.vx *= Math.pow(0.86, dtScale);
          p.vy *= Math.pow(0.86, dtScale);
        }

        p.x += p.vx * dtScale;
        p.y += p.vy * dtScale;
        p.angle += p.vAngle * dtScale;
        p.vAngle *= Math.pow(0.96, dtScale);

        // Walls
        if (p.x < p.size) {
          p.x = p.size;
          p.vx = Math.abs(p.vx) * 0.55;
        } else if (p.x > width - p.size) {
          p.x = width - p.size;
          p.vx = -Math.abs(p.vx) * 0.55;
        }

        // Floor bounce
        if (p.y > height - p.size) {
          p.y = height - p.size;
          p.vy = -Math.abs(p.vy) * p.restitution;
          p.vx *= 0.88;
        }
        // Soft settle back into wave mode
        if (p.floating && p.y >= targetY - 3 && Math.abs(p.vy) < 1.3 && distFromHome < 42) {
          p.floating = false;
        }

        if (p.y < headlineZoneY && airbornePoints.length < 24) {
          airbornePoints.push({ x: p.x, y: p.y });
        }
      }

      // Floating pill badges physics
      for (let i = 0; i < pills.length; i++) {
        const pill = pills[i];
        const waveY = Math.sin(elapsed * 1.05 + pill.phase) * 7.0;
        const waveX = Math.cos(elapsed * 0.65 + pill.phase) * 5.0;
        const targetX = pill.homeX + waveX;
        const targetY = pill.homeY + waveY;

        if (pointerActive) {
          const dx = pill.x - pointer.x;
          const dy = pill.y - pointer.y;
          const radius = repulseRadius + pill.w * 0.35;
          const dist = Math.hypot(dx, dy);
          if (dist < radius) {
            const strength = 1 - dist / radius;
            const nx = dist > 0.01 ? dx / dist : randomBetween(-1, 1);
            const ny = dist > 0.01 ? dy / dist : -1;
            const boost = Math.min(1.6, 0.5 + pointerSpeed * 0.025);
            pill.vx += (nx * strength * 3.6 + pointer.vx * strength * 0.12) * boost;
            pill.vy += (ny * strength * 3.5 - strength * 4.2 * boost);
            pill.vAngle += (nx * 0.018 + (Math.random() - 0.5) * 0.015) * strength;
          }
        }

        // Light spring back to home band + soft gravity when airborne
        if (pill.y < targetY - 10) {
          pill.vy += 0.24 * dtScale;
        } else {
          pill.vy += (targetY - pill.y) * 0.02 * dtScale;
        }
        pill.vx += (targetX - pill.x) * 0.012 * dtScale;
        pill.vAngle += (pill.homeAngle - pill.angle) * 0.025 * dtScale;

        pill.vx *= Math.pow(0.94, dtScale);
        pill.vy *= Math.pow(0.955, dtScale);
        pill.vAngle *= Math.pow(0.92, dtScale);

        pill.x += pill.vx * dtScale;
        pill.y += pill.vy * dtScale;
        pill.angle += pill.vAngle * dtScale;

        // Soft boundary containment
        const halfW = pill.w / 2 + 6;
        const halfH = pill.h / 2 + 6;
        if (pill.x < halfW) {
          pill.x = halfW;
          pill.vx = Math.abs(pill.vx) * 0.5;
        } else if (pill.x > width - halfW) {
          pill.x = width - halfW;
          pill.vx = -Math.abs(pill.vx) * 0.5;
        }
        if (pill.y > height - halfH) {
          pill.y = height - halfH;
          pill.vy = -Math.abs(pill.vy) * 0.42;
        } else if (pill.y < 86 + halfH) {
          pill.y = 86 + halfH;
          pill.vy = Math.abs(pill.vy) * 0.4;
        }
      }

      // Soft pill-to-pill separation
      for (let i = 0; i < pills.length; i++) {
        for (let j = i + 1; j < pills.length; j++) {
          const a = pills[i];
          const b = pills[j];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const minX = (a.w + b.w) * 0.5 + 8;
          const minY = (a.h + b.h) * 0.5 + 8;
          if (Math.abs(dx) < minX && Math.abs(dy) < minY) {
            const overlapX = minX - Math.abs(dx);
            const overlapY = minY - Math.abs(dy);
            if (overlapX < overlapY) {
              const push = (dx >= 0 ? 1 : -1) * overlapX * 0.08;
              a.vx -= push;
              b.vx += push;
            } else {
              const push = (dy >= 0 ? 1 : -1) * overlapY * 0.08;
              a.vy -= push;
              b.vy += push;
            }
          }
        }
      }

      // Emit airborne points for reactive headline splashes (throttled ~20Hz)
      const now = performance.now();
      if (airbornePoints.length > 0 && onSplashRef.current && now - lastSplashEmit > 50) {
        lastSplashEmit = now;
        onSplashRef.current(airbornePoints);
      }

      // Decay pointer velocity
      pointer.vx *= 0.85;
      pointer.vy *= 0.85;
    };

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      // Ripples
      for (let i = ripples.length - 1; i >= 0; i--) {
        const rip = ripples[i];
        rip.radius += 11;
        rip.alpha *= 0.93;
        if (rip.alpha < 0.02 || rip.radius > rip.maxRadius) {
          ripples.splice(i, 1);
          continue;
        }
        ctx.save();
        ctx.globalAlpha = rip.alpha;
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(rip.x, rip.y, rip.radius, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }

      for (let i = 0; i < particles.length; i++) {
        drawParticle(particles[i]);
      }
      ctx.globalAlpha = 1;
      for (let i = 0; i < pills.length; i++) {
        drawPill(pills[i]);
      }
    };

    const animate = (now) => {
      rafId = requestAnimationFrame(animate);
      if (pausedRef.current) {
        lastTime = now;
        return;
      }
      const rawDt = Math.min(48, now - lastTime);
      lastTime = now;
      const dtScale = rawDt / 16.667;

      if (!reducedMotion) {
        elapsed += rawDt / 1000;
        stepPhysics(dtScale);
      }
      render();
    };

    const updatePointer = (clientX, clientY) => {
      if (pointer.active) {
        pointer.vx = Math.max(-40, Math.min(40, clientX - pointer.px));
        pointer.vy = Math.max(-40, Math.min(40, clientY - pointer.py));
      }
      pointer.px = clientX;
      pointer.py = clientY;
      pointer.x = clientX;
      pointer.y = clientY;
      pointer.active = true;
      pointer.lastMove = performance.now();
    };

    const handlePointerMove = (e) => {
      if (pausedRef.current) return;
      updatePointer(e.clientX, e.clientY);
    };
    const handleTouchMove = (e) => {
      if (pausedRef.current || !e.touches[0]) return;
      updatePointer(e.touches[0].clientX, e.touches[0].clientY);
    };
    const handlePointerLeave = () => {
      pointer.active = false;
    };
    const handleCanvasClick = (e) => {
      if (pausedRef.current) return;
      triggerRipple(e.clientX, e.clientY, 1.0);
      onClickRef.current?.(e);
    };

    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    window.addEventListener('touchmove', handleTouchMove, { passive: true });
    window.addEventListener('pointerleave', handlePointerLeave);
    canvas.addEventListener('click', handleCanvasClick);

    rafId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(rafId);
      motionQuery.removeEventListener?.('change', onMotionChange);
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('touchmove', handleTouchMove);
      window.removeEventListener('pointerleave', handlePointerLeave);
      canvas.removeEventListener('click', handleCanvasClick);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      className="fixed inset-0 h-full w-full cursor-pointer select-none"
      aria-hidden="true"
    />
  );
}
