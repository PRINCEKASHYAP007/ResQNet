import Link from "next/link";
import type { CSSProperties } from "react";
import Reveal, { MobileMenuBehavior } from "../components/Reveal";

/* ------------------------------------------------------------------ */
/*  Icons (inline SVG, no dependencies)                                */
/* ------------------------------------------------------------------ */

const ICON_PATHS = {
  alert:
    "M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z|M12 9v4|M12 17h.01",
  users:
    "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2|M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z|M23 21v-2a4 4 0 0 0-3-3.87|M16 3.13a4 4 0 0 1 0 7.75",
  user: "M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2|M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  clipboard:
    "M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2|M9 3h6v4H9z|M9 14l2 2 4-4",
  activity: "M22 12h-4l-3 9L9 3l-3 9H2",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z|M9 12l2 2 4-4",
  info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z|M12 16v-4|M12 8h.01",
  pin: "M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z|M12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  check: "M20 6 9 17l-5-5",
  arrow: "M5 12h14|M12 5l7 7-7 7",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z|M12 6v6l4 2",
  play: "M6 4l14 8-14 8V4z",
  x: "M18 6 6 18|M6 6l12 12",
  circle: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z",
} as const;

type IconName = keyof typeof ICON_PATHS;

function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {ICON_PATHS[name].split("|").map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

/* ------------------------------------------------------------------ */
/*  Deterministic decorative geometry (computed once, server-side)     */
/* ------------------------------------------------------------------ */

function seeded(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* Particle wave: rows of dots on periodic sine curves. The pattern repeats
   every WAVE_PERIOD units, so a CSS translate of exactly one period loops
   seamlessly. */
const WAVE_PERIOD = 720;
const WAVE_STEP = 10;
const WAVE_SPAN = 1440 + WAVE_PERIOD;

const WAVE_ROWS = Array.from({ length: 16 }, (_, r) => {
  const base = 110 + r * 21;
  const amp = 46 + r * 4.4;
  const phase = r * 0.36;
  let d = "";
  for (let x = 0; x <= WAVE_SPAN; x += WAVE_STEP) {
    const t = (2 * Math.PI * x) / WAVE_PERIOD;
    const y =
      base +
      amp * Math.sin(t + phase) +
      amp * 0.38 * Math.sin(2 * t + phase * 1.8 + 1.2);
    d += `M${x} ${y.toFixed(1)}h0`;
  }
  const mix = r / 15;
  const color =
    mix < 0.5 ? "#22D3EE" : mix < 0.8 ? "#3B82F6" : "#8B5CF6";
  return {
    d,
    color,
    width: 2 + mix * 1.8,
    opacity: 0.5 + (1 - Math.abs(mix - 0.5)) * 0.5,
  };
});

const PARTICLES = (() => {
  const rnd = seeded(7);
  return Array.from({ length: 26 }, (_, i) => ({
    left: `${(rnd() * 100).toFixed(1)}%`,
    top: `${(rnd() * 100).toFixed(1)}%`,
    size: i % 6 === 5 ? 14 + Math.round(rnd() * 14) : 2 + Math.round(rnd() * 3),
    duration: `${(16 + rnd() * 18).toFixed(1)}s`,
    delay: `-${(rnd() * 20).toFixed(1)}s`,
    dx: `${Math.round((rnd() - 0.5) * 70)}px`,
    dy: `${Math.round(-30 - rnd() * 80)}px`,
    tone:
      i % 6 === 5
        ? "bokeh"
        : i % 3 === 0
          ? "cyan"
          : i % 3 === 1
            ? "blue"
            : "purple",
  }));
})();

const NETWORK = (() => {
  const rnd = seeded(21);
  const nodes = Array.from({ length: 20 }, (_, i) => ({
    x: Math.round(((i % 5) + 0.15 + rnd() * 0.7) * 288),
    y: Math.round((Math.floor(i / 5) + 0.15 + rnd() * 0.7) * 200),
    delay: `${(rnd() * 6).toFixed(1)}s`,
  }));
  const edges: { a: number; b: number; delay: string }[] = [];
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      const dx = nodes[i].x - nodes[j].x;
      const dy = nodes[i].y - nodes[j].y;
      if (Math.hypot(dx, dy) < 270) {
        edges.push({ a: i, b: j, delay: `${(rnd() * 8).toFixed(1)}s` });
      }
    }
  }
  return { nodes, edges };
})();

/* ------------------------------------------------------------------ */
/*  Content (describes only what the platform does today)              */
/* ------------------------------------------------------------------ */

const heroCapabilities: { icon: IconName; title: string; text: string }[] = [
  { icon: "alert", title: "SOS Reporting", text: "Request help fast" },
  { icon: "users", title: "Rescue Teams", text: "Organised response" },
  { icon: "clipboard", title: "Assignments", text: "Clear ownership" },
  { icon: "activity", title: "Status Tracking", text: "From report to resolved" },
];

const roles: { icon: IconName; name: string; text: string }[] = [
  {
    icon: "user",
    name: "Citizens",
    text: "Send an SOS request with a location, the number of people affected and a priority, then follow its progress.",
  },
  {
    icon: "shield",
    name: "Rescuers",
    text: "See the teams you belong to and the assignments you have been given, and update progress as you respond.",
  },
  {
    icon: "clipboard",
    name: "Coordinators",
    text: "Review incoming requests, build rescue teams and assign the right team to each request.",
  },
];

const features: {
  icon: IconName;
  title: string;
  text: string;
  size: "wide" | "normal";
  extra?: "statuses";
}[] = [
  {
    icon: "alert",
    title: "Emergency SOS reporting",
    text: "Citizens submit an SOS request with their address or GPS location, the number of people affected, an emergency priority, a contact number and a description of what is needed.",
    size: "wide",
  },
  {
    icon: "users",
    title: "Rescue team coordination",
    text: "Coordinators create rescue teams, add rescuers and give each member a role, so the right people are ready to respond.",
    size: "normal",
  },
  {
    icon: "clipboard",
    title: "Rescue assignment management",
    text: "Assign a team to an SOS request and keep every assignment organised as active, completed or cancelled.",
    size: "normal",
  },
  {
    icon: "activity",
    title: "Incident status tracking",
    text: "Every request moves through a clear lifecycle, so citizens, rescuers and coordinators see where it stands.",
    size: "wide",
    extra: "statuses",
  },
  {
    icon: "shield",
    title: "Role-based access",
    text: "Citizens, rescuers and coordinators each get a dashboard with only the tools their role needs.",
    size: "normal",
  },
  {
    icon: "info",
    title: "Disaster-response information",
    text: "Dashboards bring together the operational details responders need: location, people affected, priority and contact.",
    size: "wide",
  },
];

const steps: { icon: IconName; title: string; text: string }[] = [
  {
    icon: "user",
    title: "Sign in",
    text: "Create an account and log in. Your role decides which dashboard opens.",
  },
  {
    icon: "alert",
    title: "Report",
    text: "A citizen submits an SOS request with location, priority and details.",
  },
  {
    icon: "clipboard",
    title: "Coordinate",
    text: "A coordinator reviews requests and assigns a rescue team.",
  },
  {
    icon: "activity",
    title: "Respond and track",
    text: "Rescuers update progress until the request is completed.",
  },
];

const lifecycle: { icon: IconName; status: string; text: string }[] = [
  { icon: "clock", status: "Pending", text: "The SOS request has been received and is waiting for review." },
  { icon: "users", status: "Assigned", text: "A rescue team has been assigned to the request." },
  { icon: "play", status: "In progress", text: "The assigned team is responding." },
  { icon: "check", status: "Completed", text: "Assistance has been delivered and the request is closed." },
];

const priorities: { level: string; bars: number }[] = [
  { level: "Low", bars: 1 },
  { level: "Medium", bars: 2 },
  { level: "High", bars: 3 },
  { level: "Critical", bars: 4 },
];

const availableNow = [
  "Account registration and login",
  "Citizen, rescuer and coordinator dashboards",
  "SOS requests with GPS-assisted location",
  "Rescue team creation and member roles",
  "Team assignment to SOS requests",
  "Request status and priority tracking",
];

const planned = [
  "Live hazard monitoring",
  "Safe-route guidance",
  "Automated evacuation support",
];

/* ------------------------------------------------------------------ */
/*  Hero visuals                                                       */
/* ------------------------------------------------------------------ */

function HeroBackdrop() {
  return (
    <div className="rq-hero-bg" aria-hidden="true">
      <div className="rq-orb rq-orb-blue" />
      <div className="rq-orb rq-orb-purple" />
      <div className="rq-orb rq-orb-cyan" />

      <svg
        className="rq-network"
        viewBox="0 0 1440 800"
        preserveAspectRatio="xMidYMid slice"
        focusable="false"
      >
        <g className="rq-network-drift">
          {NETWORK.edges.map((e) => (
            <line
              key={`${e.a}-${e.b}`}
              x1={NETWORK.nodes[e.a].x}
              y1={NETWORK.nodes[e.a].y}
              x2={NETWORK.nodes[e.b].x}
              y2={NETWORK.nodes[e.b].y}
              className="rq-edge"
              style={{ animationDelay: e.delay }}
            />
          ))}
          {NETWORK.nodes.map((n, i) => (
            <circle
              key={i}
              cx={n.x}
              cy={n.y}
              r={i % 4 === 0 ? 3.4 : 2.2}
              className="rq-node"
              style={{ animationDelay: n.delay }}
            />
          ))}
        </g>
      </svg>

      <svg
        className="rq-wave"
        viewBox="0 0 1440 520"
        preserveAspectRatio="xMaxYMax slice"
        focusable="false"
      >
        {[0, 1].map((layer) => (
          <g key={layer} className={`rq-wave-layer rq-wave-layer-${layer ? "b" : "a"}`}>
            {WAVE_ROWS.filter((_, i) => i % 2 === layer).map((row, i) => (
              <path
                key={i}
                d={row.d}
                stroke={row.color}
                strokeWidth={row.width}
                strokeLinecap="round"
                fill="none"
                opacity={row.opacity}
              />
            ))}
          </g>
        ))}
      </svg>

      <div className="rq-particles">
        {PARTICLES.map((p, i) => (
          <span
            key={i}
            className={`rq-particle rq-particle-${p.tone}`}
            style={
              {
                left: p.left,
                top: p.top,
                width: p.size,
                height: p.size,
                animationDuration: p.duration,
                animationDelay: p.delay,
                "--dx": p.dx,
                "--dy": p.dy,
              } as CSSProperties
            }
          />
        ))}
      </div>
      <div className="rq-hero-fade" />
    </div>
  );
}

function PlatformPreview() {
  const bars = [38, 56, 44, 72, 52, 84, 62];
  return (
    <div className="rq-preview-wrap">
      <div
        className="rq-preview"
        role="img"
        aria-label="Illustrative preview of the ResQNet interface showing a sample map, summary tiles and request statuses. This is a decorative graphic with sample figures, not live data."
      >
        <div className="rq-pv-bar">
          <span className="rq-pv-badge">Illustrative</span>
          <span className="rq-pv-title">ResQNet · Response overview</span>
        </div>

        <div className="rq-pv-body">
          <div className="rq-pv-kpis">
            {[
              ["Open SOS", "12"],
              ["Teams", "05"],
              ["Assigned", "09"],
              ["Completed", "28"],
            ].map(([label, value]) => (
              <div className="rq-pv-kpi" key={label}>
                <span>{label}</span>
                <strong>{value}</strong>
              </div>
            ))}
          </div>

          <div className="rq-pv-main">
            <div className="rq-pv-map">
              <svg viewBox="0 0 400 250" preserveAspectRatio="xMidYMid slice" focusable="false">
                <defs>
                  <pattern id="rqgrid" width="25" height="25" patternUnits="userSpaceOnUse">
                    <path d="M25 0H0V25" fill="none" stroke="#1E3652" strokeWidth="1" />
                  </pattern>
                </defs>
                <rect width="400" height="250" fill="#0E2036" />
                <rect width="400" height="250" fill="url(#rqgrid)" opacity="0.7" />
                <path d="M-10 190C60 150 120 210 200 170S340 120 410 150" stroke="#1D4C86" strokeWidth="16" fill="none" opacity="0.55" />
                <path d="M30 0C60 70 110 90 140 140S200 250 230 250" stroke="#2A4766" strokeWidth="3" fill="none" />
                <path d="M0 80C90 90 170 60 250 90S350 80 400 60" stroke="#2A4766" strokeWidth="3" fill="none" />
                <path d="M300 0C290 60 320 120 310 250" stroke="#2A4766" strokeWidth="2.5" fill="none" />
                <path d="M60 30 190 20 215 110 90 120Z" fill="#22D3EE" fillOpacity="0.06" stroke="#22D3EE" strokeOpacity="0.45" strokeDasharray="5 5" />
                <path d="M235 120 370 105 385 205 250 215Z" fill="#8B5CF6" fillOpacity="0.07" stroke="#8B5CF6" strokeOpacity="0.5" strokeDasharray="5 5" />
                <path d="M175 128C195 118 215 100 246 92" stroke="#22D3EE" strokeWidth="2" strokeDasharray="2 6" strokeLinecap="round" fill="none" />
                <circle cx="246" cy="90" r="9" fill="none" stroke="#EF4444" strokeWidth="2" className="rq-ring" />
                <circle cx="246" cy="90" r="11" fill="#C62828" stroke="#fff" strokeWidth="2" />
                <path d="M246 84v7M246 95h.01" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
                <circle cx="110" cy="150" r="8" fill="#C62828" stroke="#fff" strokeWidth="2" />
                <path d="M110 146v5M110 154h.01" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
                <rect x="163" y="116" width="24" height="24" rx="7" fill="#2563EB" stroke="#fff" strokeWidth="2" />
                <path d="M170 128l4 4 8-8" stroke="#fff" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
                <circle cx="330" cy="168" r="10" fill="#15803D" stroke="#fff" strokeWidth="2" />
                <path d="M325 168l3.5 3.5 6.5-7" stroke="#fff" strokeWidth="2.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <ul className="rq-pv-legend">
                <li><i className="rq-lg-sos" /> SOS</li>
                <li><i className="rq-lg-team" /> Team</li>
                <li><i className="rq-lg-done" /> Resolved</li>
              </ul>
            </div>

            <div className="rq-pv-side">
              <div className="rq-pv-chart">
                <span className="rq-pv-caption">Requests · sample</span>
                <div className="rq-pv-bars">
                  {bars.map((h, i) => (
                    <i key={i} style={{ height: `${h}%`, animationDelay: `${i * 90}ms` }} />
                  ))}
                </div>
              </div>
              <ul className="rq-pv-list">
                <li><span className="rq-st rq-st-pending"><Icon name="clock" size={11} /> Pending</span></li>
                <li><span className="rq-st rq-st-assigned"><Icon name="users" size={11} /> Assigned</span></li>
                <li><span className="rq-st rq-st-done"><Icon name="check" size={11} /> Completed</span></li>
              </ul>
            </div>
          </div>
        </div>
      </div>

      <div className="rq-chip rq-chip-sos" aria-hidden="true">
        <span className="rq-chip-icon rq-chip-icon-red"><Icon name="alert" size={15} /></span>
        <span><b>SOS request</b><small>Sample</small></span>
      </div>
      <div className="rq-chip rq-chip-team" aria-hidden="true">
        <span className="rq-chip-icon rq-chip-icon-blue"><Icon name="users" size={15} /></span>
        <span><b>Team assigned</b><small>Sample</small></span>
      </div>
      <p className="rq-preview-note">
        Illustrative interface preview. Sample figures, not live data.
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Page                                                               */
/* ------------------------------------------------------------------ */

function BrandMark() {
  return (
    <span className="rq-brand-mark" aria-hidden="true">
      <Icon name="shield" size={18} />
    </span>
  );
}

export default function HomePage() {
  return (
    <div className="rq-landing" id="top">
      <a className="rq-skip" href="#main">Skip to main content</a>

      {/* ---------- Navigation ---------- */}
      <header className="rq-header">
        <div className="rq-header-inner">
          <Link href="/" className="rq-brand" aria-label="ResQNet home">
            <BrandMark />
            <span>ResQ<em>Net</em></span>
          </Link>

          <nav className="rq-nav" aria-label="Primary">
            <a href="#top">Home</a>
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
          </nav>

          <div className="rq-header-actions">
            <Link href="/login" className="rq-login">Login</Link>
            <Link href="/register" className="rq-btn rq-btn-primary rq-btn-sm">
              Get Started
            </Link>
          </div>

          <details className="rq-menu" id="rq-menu">
            <summary className="rq-menu-button" aria-label="Toggle navigation menu">
              <span className="rq-burger" aria-hidden="true"><i /><i /><i /></span>
              <span className="rq-menu-text">Menu</span>
            </summary>
            <div className="rq-menu-panel">
              <a href="#top">Home</a>
              <a href="#features">Features</a>
              <a href="#how-it-works">How It Works</a>
              <Link href="/login">Login</Link>
              <Link href="/register" className="rq-btn rq-btn-primary">
                Get Started
              </Link>
            </div>
          </details>
        </div>
      </header>

      <main id="main">
        {/* ---------- Hero ---------- */}
        <section className="rq-hero" aria-labelledby="hero-title">
          <HeroBackdrop />
          <div className="rq-container rq-hero-grid">
            <div className="rq-hero-copy">
              <p className="rq-eyebrow rq-enter" style={{ "--i": 0 } as CSSProperties}>
                <Icon name="shield" size={15} />
                Multi-hazard disaster response and rescue platform
              </p>
              <h1 id="hero-title" className="rq-enter" style={{ "--i": 1 } as CSSProperties}>
                <span>Disaster Response.</span>{" "}
                <span className="rq-grad">Reimagined.</span>
              </h1>
              <p className="rq-lead rq-enter" style={{ "--i": 2 } as CSSProperties}>
                Connecting people in danger with coordinated rescue operations,
                emergency reporting and reliable disaster-response information.
              </p>
              <div className="rq-hero-actions rq-enter" style={{ "--i": 3 } as CSSProperties}>
                <Link href="/register" className="rq-btn rq-btn-primary rq-btn-lg">
                  Get Started <Icon name="arrow" size={18} />
                </Link>
                <a href="#features" className="rq-btn rq-btn-ghost rq-btn-lg">
                  Explore Platform
                </a>
              </div>

              <ul className="rq-hero-caps rq-enter" style={{ "--i": 4 } as CSSProperties}>
                {heroCapabilities.map((c) => (
                  <li key={c.title}>
                    <span className="rq-cap-icon"><Icon name={c.icon} size={20} /></span>
                    <span>
                      <b>{c.title}</b>
                      <small>{c.text}</small>
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rq-hero-visual rq-enter-visual">
              <PlatformPreview />
            </div>
          </div>
        </section>

        {/* ---------- Platform introduction ---------- */}
        <section className="rq-section rq-intro" aria-labelledby="intro-title">
          <div className="rq-container rq-intro-grid">
            <Reveal className="rq-intro-copy">
              <p className="rq-tag">The platform</p>
              <h2 id="intro-title">
                One connected system for people in danger and the teams who respond.
              </h2>
              <p className="rq-sub">
                ResQNet brings emergency reporting and rescue coordination into a
                single workflow. Everyone works from the same request, so nothing
                gets lost between the first call for help and the final outcome.
              </p>
            </Reveal>

            <ul className="rq-roles">
              {roles.map((r, i) => (
                <Reveal as="li" className="rq-role" key={r.name} delay={i * 110} from="right">
                  <span className="rq-role-icon"><Icon name={r.icon} size={22} /></span>
                  <div>
                    <h3>{r.name}</h3>
                    <p>{r.text}</p>
                  </div>
                </Reveal>
              ))}
            </ul>
          </div>
        </section>

        {/* ---------- Core features ---------- */}
        <section className="rq-section rq-features" id="features" aria-labelledby="features-title">
          <div className="rq-container">
            <Reveal className="rq-head">
              <p className="rq-tag">Core features</p>
              <h2 id="features-title">Built around the way a rescue actually runs.</h2>
              <p className="rq-sub">
                Six capabilities that are part of the platform today.
              </p>
            </Reveal>

            <div className="rq-bento">
              {features.map((f, i) => (
                <Reveal
                  as="article"
                  key={f.title}
                  delay={(i % 3) * 90}
                  className={`rq-feature rq-feature-${f.size}${i === 0 ? " rq-feature-lead" : ""}${i === features.length - 1 ? " rq-feature-last" : ""}`}
                >
                  <span className="rq-feature-icon"><Icon name={f.icon} size={24} /></span>
                  <h3>{f.title}</h3>
                  <p>{f.text}</p>
                  {f.extra === "statuses" && (
                    <ul className="rq-status-row" aria-label="Request statuses">
                      <li className="rq-st rq-st-pending"><Icon name="clock" size={13} /> Pending</li>
                      <li className="rq-st rq-st-assigned"><Icon name="users" size={13} /> Assigned</li>
                      <li className="rq-st rq-st-progress"><Icon name="play" size={13} /> In progress</li>
                      <li className="rq-st rq-st-done"><Icon name="check" size={13} /> Completed</li>
                      <li className="rq-st rq-st-cancelled"><Icon name="x" size={13} /> Cancelled</li>
                    </ul>
                  )}
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        {/* ---------- How it works ---------- */}
        <section className="rq-section rq-how" id="how-it-works" aria-labelledby="how-title">
          <div className="rq-container">
            <Reveal className="rq-head rq-head-center">
              <p className="rq-tag">How it works</p>
              <h2 id="how-title">From first report to coordinated action.</h2>
              <p className="rq-sub">
                Four steps connect a person who needs help with a team that can provide it.
              </p>
            </Reveal>

            <ol className="rq-steps">
              {steps.map((s, i) => (
                <Reveal as="li" className="rq-step" key={s.title} delay={i * 120}>
                  <span className="rq-step-node">
                    <Icon name={s.icon} size={22} />
                    <b aria-hidden="true">{String(i + 1).padStart(2, "0")}</b>
                  </span>
                  <h3><span className="rq-sr">Step {i + 1}: </span>{s.title}</h3>
                  <p>{s.text}</p>
                </Reveal>
              ))}
            </ol>
          </div>
        </section>

        {/* ---------- Emergency response workflow ---------- */}
        <section className="rq-section rq-workflow" aria-labelledby="workflow-title">
          <div className="rq-workflow-bg" aria-hidden="true" />
          <div className="rq-container rq-workflow-grid">
            <Reveal className="rq-workflow-copy">
              <p className="rq-tag rq-tag-dark">Emergency response workflow</p>
              <h2 id="workflow-title">One request. One clear lifecycle.</h2>
              <p className="rq-sub rq-sub-dark">
                Each SOS request carries a priority and a status. Coordinators can
                filter by either, so the most urgent work is easy to find first.
              </p>

              <div className="rq-priority" role="group" aria-label="Priority levels">
                <p>Priority levels</p>
                <ul>
                  {priorities.map((p) => (
                    <li key={p.level} className={`rq-pri rq-pri-${p.level.toLowerCase()}`}>
                      <span className="rq-pri-bars" aria-hidden="true">
                        {[1, 2, 3, 4].map((n) => (
                          <i key={n} className={n <= p.bars ? "on" : ""} />
                        ))}
                      </span>
                      {p.level}
                    </li>
                  ))}
                </ul>
              </div>
            </Reveal>

            <ol className="rq-lifecycle">
              {lifecycle.map((l, i) => (
                <Reveal as="li" className="rq-life" key={l.status} delay={i * 110} from="left">
                  <span className="rq-life-icon"><Icon name={l.icon} size={20} /></span>
                  <div>
                    <h3>{l.status}</h3>
                    <p>{l.text}</p>
                  </div>
                </Reveal>
              ))}
              <li className="rq-life-note">
                A request can also be marked <b>Cancelled</b> if help is no longer needed.
              </li>
            </ol>
          </div>
        </section>

        {/* ---------- Platform capabilities ---------- */}
        <section className="rq-section rq-caps" aria-labelledby="caps-title">
          <div className="rq-container">
            <Reveal className="rq-head">
              <p className="rq-tag">Platform capabilities</p>
              <h2 id="caps-title">What works today, and what comes next.</h2>
              <p className="rq-sub">
                We separate what is available now from what is planned, so you always know where the platform stands.
              </p>
            </Reveal>

            <div className="rq-caps-grid">
              <Reveal className="rq-caps-now">
                <h3><span className="rq-badge rq-badge-ok"><Icon name="check" size={14} /> Available now</span></h3>
                <ul>
                  {availableNow.map((item) => (
                    <li key={item}>
                      <span className="rq-tick"><Icon name="check" size={14} /></span>
                      {item}
                    </li>
                  ))}
                </ul>
              </Reveal>

              <Reveal className="rq-caps-next" delay={120}>
                <h3><span className="rq-badge rq-badge-plan"><Icon name="clock" size={14} /> Planned, not yet available</span></h3>
                <ul>
                  {planned.map((item) => (
                    <li key={item}>
                      <span className="rq-ring-icon"><Icon name="circle" size={14} /></span>
                      {item}
                    </li>
                  ))}
                </ul>
              </Reveal>
            </div>
          </div>
        </section>

        {/* ---------- Final CTA ---------- */}
        <section className="rq-section rq-cta-section" id="get-started" aria-labelledby="cta-title">
          <div className="rq-container">
            <Reveal className="rq-cta">
              <div className="rq-cta-bg" aria-hidden="true" />
              <h2 id="cta-title">Coordinated rescue starts with a single request.</h2>
              <p>
                Create an account to report an emergency, join a rescue team or
                coordinate the response.
              </p>
              <div className="rq-hero-actions rq-cta-actions">
                <Link href="/register" className="rq-btn rq-btn-primary rq-btn-lg">
                  Get Started <Icon name="arrow" size={18} />
                </Link>
                <Link href="/login" className="rq-btn rq-btn-ghost rq-btn-lg">
                  Login
                </Link>
              </div>
            </Reveal>
          </div>
        </section>
      </main>

      {/* ---------- Footer ---------- */}
      <footer className="rq-footer">
        <div className="rq-container rq-footer-inner">
          <div className="rq-footer-brand">
            <Link href="/" className="rq-brand" aria-label="ResQNet home">
              <BrandMark />
              <span>ResQ<em>Net</em></span>
            </Link>
            <p>Multi-hazard disaster response and rescue platform.</p>
          </div>
          <nav className="rq-footer-nav" aria-label="Footer">
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
            <Link href="/login">Login</Link>
            <Link href="/register">Get Started</Link>
          </nav>
          <p className="rq-copy">© 2026 ResQNet. Built for safer communities.</p>
        </div>
      </footer>

      <MobileMenuBehavior />
    </div>
  );
}
