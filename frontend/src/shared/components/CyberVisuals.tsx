import { Lock } from 'lucide-react';

const MATRIX_STREAMS = [
  { left: '8%', tokens: '01 A7 FF 10 9C 4E', delay: '0s' },
  { left: '24%', tokens: 'E2 00 7B 11 8A 3D', delay: '-2.1s' },
  { left: '72%', tokens: '10 4F C8 01 B3 9A', delay: '-4.2s' },
  { left: '88%', tokens: '5C 01 D4 7E 10 FF', delay: '-1.4s' },
];

export function CyberBackdrop({ variant = 'auth' }: { variant?: 'auth' | 'cyber' }) {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none select-none absolute inset-0 overflow-hidden"
    >
      {/* Radial Neon Glows */}
      <div className="absolute -top-28 -start-24 h-72 w-72 rounded-full bg-cyan-500/15 blur-3xl" />
      <div className="absolute -bottom-32 -end-20 h-80 w-80 rounded-full bg-blue-600/20 blur-3xl" />
      <div className="absolute top-1/2 start-1/2 h-56 w-56 -translate-x-1/2 -translate-y-1/2 rounded-full bg-athar-gold/5 blur-3xl" />

      {/* Perspective Grid */}
      <div className="cyber-grid-bg absolute inset-0 opacity-60 [mask-image:radial-gradient(ellipse_at_center,black_35%,transparent_85%)]" />

      {/* Network Constellation SVG */}
      <svg
        className="absolute inset-0 h-full w-full opacity-40"
        viewBox="0 0 800 500"
        preserveAspectRatio="xMidYMid slice"
        fill="none"
      >
        <defs>
          <linearGradient id="cyberEdge" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#22D3EE" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.1" />
          </linearGradient>
        </defs>
        <g stroke="url(#cyberEdge)" strokeWidth="1">
          <path d="M40 90 L185 150 L310 75 L480 140 L640 85 L760 170" />
          <path d="M90 360 L220 290 L380 390 L550 310 L710 410" />
          <path d="M185 150 L220 290" />
          <path d="M480 140 L550 310" />
          <path d="M310 75 L380 390" strokeDasharray="4 6" />
        </g>
        <g fill="#22D3EE">
          <circle cx="40" cy="90" r="2.5" opacity="0.7" />
          <circle cx="185" cy="150" r="3" opacity="0.85" />
          <circle cx="310" cy="75" r="2.5" opacity="0.65" />
          <circle cx="480" cy="140" r="3" opacity="0.8" />
          <circle cx="640" cy="85" r="2.5" opacity="0.7" />
          <circle cx="760" cy="170" r="2.5" opacity="0.6" />
          <circle cx="220" cy="290" r="3" opacity="0.8" />
          <circle cx="380" cy="390" r="2.5" opacity="0.6" />
          <circle cx="550" cy="310" r="3" opacity="0.85" />
          <circle cx="710" cy="410" r="2.5" opacity="0.7" />
        </g>
      </svg>

      {/* Subtle Matrix / Hex Data Streams */}
      {variant === 'cyber' && (
        <div className="hidden sm:block">
          {MATRIX_STREAMS.map((col) => (
            <div
              key={col.left}
              style={{ left: col.left, animationDelay: col.delay }}
              className="cyber-stream absolute top-0 flex flex-col gap-2 font-mono text-[10px] tracking-[0.25em] text-cyan-400/25"
            >
              {col.tokens.split(' ').map((hex, i) => (
                <span key={`${col.left}-${i}`}>{hex}</span>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function CyberShieldGraphic({
  size = 'md',
  label = 'حماية رقمية موثقة',
}: {
  size?: 'md' | 'lg';
  label?: string;
}) {
  const boxSize = size === 'lg' ? 'h-48 w-48 sm:h-56 sm:w-56' : 'h-40 w-40 sm:h-44 sm:w-44';

  return (
    <div className="relative flex flex-col items-center justify-center">
      <div className={`relative flex items-center justify-center ${boxSize}`}>
        {/* Outer Neon Pulse Aura */}
        <div className="cyber-pulse-ring absolute inset-3 rounded-full bg-gradient-to-tr from-cyan-500/20 via-blue-500/15 to-athar-gold/10 blur-xl" />

        {/* 3D Layered Cyber Shield SVG */}
        <svg
          viewBox="0 0 220 220"
          className="cyber-float relative h-full w-full drop-shadow-[0_0_24px_rgba(34,211,238,0.28)]"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="shieldShell" x1="15%" y1="5%" x2="85%" y2="95%">
              <stop offset="0%" stopColor="#22D3EE" stopOpacity="0.95" />
              <stop offset="50%" stopColor="#2563EB" stopOpacity="0.85" />
              <stop offset="100%" stopColor="#0F172A" stopOpacity="0.95" />
            </linearGradient>
            <linearGradient id="shieldInner" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#0B1324" stopOpacity="0.96" />
              <stop offset="100%" stopColor="#030712" stopOpacity="0.98" />
            </linearGradient>
            <linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#22D3EE" stopOpacity="0" />
              <stop offset="50%" stopColor="#22D3EE" stopOpacity="0.85" />
              <stop offset="100%" stopColor="#22D3EE" stopOpacity="0" />
            </linearGradient>
            <clipPath id="shieldClip">
              <path d="M110 34 L166 56 V108 C166 146 141 174 110 188 C79 174 54 146 54 108 V56 Z" />
            </clipPath>
          </defs>

          {/* Rotating Orbital Rings */}
          <circle
            cx="110"
            cy="110"
            r="98"
            fill="none"
            stroke="#22D3EE"
            strokeOpacity="0.24"
            strokeWidth="1.2"
            strokeDasharray="10 8"
            className="cyber-orbit-slow"
          />
          <circle
            cx="110"
            cy="110"
            r="82"
            fill="none"
            stroke="#3B82F6"
            strokeOpacity="0.32"
            strokeWidth="1.2"
            strokeDasharray="4 10"
            className="cyber-orbit-reverse"
          />

          {/* 3D Depth Backplate */}
          <path
            d="M110 26 L174 51 V108 C174 152 145 184 110 198 C75 184 46 152 46 108 V51 Z"
            fill="#020617"
            stroke="#06B6D4"
            strokeOpacity="0.35"
            strokeWidth="1.2"
          />

          {/* Primary Faceted Shield Border */}
          <path
            d="M110 30 L170 54 V108 C170 149 143 179 110 192 C77 179 50 149 50 108 V54 Z"
            fill="url(#shieldShell)"
            fillOpacity="0.22"
            stroke="url(#shieldShell)"
            strokeWidth="2.2"
          />

          {/* Inner Shield Core */}
          <path
            d="M110 38 L162 59 V108 C162 144 139 170 110 183 C81 170 58 144 58 108 V59 Z"
            fill="url(#shieldInner)"
            stroke="#38BDF8"
            strokeOpacity="0.35"
            strokeWidth="1"
          />

          {/* Internal Circuit Traces & Scanline */}
          <g clipPath="url(#shieldClip)">
            <path
              d="M110 42 V178 M74 86 H94 L102 96 H118 L126 86 H146 M72 128 H96 L104 118 H116 L124 128 H148"
              stroke="#22D3EE"
              strokeOpacity="0.26"
              strokeWidth="1.3"
              fill="none"
            />
            <rect
              x="54"
              y="62"
              width="112"
              height="6"
              fill="url(#scanGrad)"
              className="cyber-scanline"
            />
          </g>

          {/* Center Core Ring */}
          <circle
            cx="110"
            cy="108"
            r="24"
            fill="#0B1324"
            stroke="#22D3EE"
            strokeOpacity="0.7"
            strokeWidth="1.6"
          />
          <circle
            cx="110"
            cy="108"
            r="19"
            fill="none"
            stroke="#D4AF37"
            strokeOpacity="0.45"
            strokeWidth="1"
            strokeDasharray="3 3"
          />
        </svg>

        {/* Center Lock Icon */}
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <Lock className="h-6 w-6 text-cyan-300 drop-shadow-[0_0_8px_rgba(34,211,238,0.85)]" />
        </div>
      </div>

      <span className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-950/40 px-3 py-1 text-[11px] font-medium text-cyan-200">
        <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 shadow-[0_0_8px_#22D3EE]" />
        {label}
      </span>
    </div>
  );
}
