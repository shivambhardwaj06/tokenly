import React from 'react';
import { AlertTriangle, Info, CheckCircle2 } from 'lucide-react';

export default function StatusBanner({ tone = 'info', title, children, className = '' }) {
  const styles = {
    info: {
      box: 'bg-sky-50 border-sky-200 text-sky-900',
      icon: Info,
      iconColor: 'text-sky-600',
    },
    warning: {
      box: 'bg-amber-50 border-amber-200 text-amber-900',
      icon: AlertTriangle,
      iconColor: 'text-amber-600',
    },
    success: {
      box: 'bg-emerald-50 border-emerald-200 text-emerald-900',
      icon: CheckCircle2,
      iconColor: 'text-emerald-600',
    },
    error: {
      box: 'bg-rose-50 border-rose-200 text-rose-900',
      icon: AlertTriangle,
      iconColor: 'text-rose-600',
    },
  };

  const cfg = styles[tone] || styles.info;
  const Icon = cfg.icon;

  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${cfg.box} ${className}`}>
      <Icon className={`h-4 w-4 mt-0.5 shrink-0 ${cfg.iconColor}`} />
      <div className="min-w-0 flex-1 space-y-0.5">
        {title && <p className="font-medium leading-snug">{title}</p>}
        <div className="text-xs leading-relaxed opacity-90">{children}</div>
      </div>
    </div>
  );
}
