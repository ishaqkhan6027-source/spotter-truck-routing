import { type ReactNode, useId } from "react";
import { RISK_COLORS } from "../risk";
import type { RiskName } from "../types";

interface Props {
  level: RiskName;
  size?: number;
}

const ALL_ANGLES = [0, 45, 90, 135, 180, 225, 270, 315];

function Rays({
  cx,
  cy,
  inner,
  outer,
  angles,
}: {
  cx: number;
  cy: number;
  inner: number;
  outer: number;
  angles: number[];
}) {
  return (
    <g stroke="#fbbf24" strokeWidth="3" strokeLinecap="round">
      {angles.map((degrees) => {
        const radians = (degrees * Math.PI) / 180;
        return (
          <line
            key={degrees}
            x1={cx + inner * Math.cos(radians)}
            y1={cy + inner * Math.sin(radians)}
            x2={cx + outer * Math.cos(radians)}
            y2={cy + outer * Math.sin(radians)}
          />
        );
      })}
    </g>
  );
}

function Cloud({ fill, dx = 0, dy = 0 }: { fill: string; dx?: number; dy?: number }) {
  return (
    <g fill={fill} transform={`translate(${dx} ${dy})`}>
      <circle cx="22" cy="38" r="10" />
      <circle cx="34" cy="31" r="13" />
      <circle cx="46" cy="39" r="9" />
      <rect x="22" y="38" width="24" height="10" rx="5" />
    </g>
  );
}

/** A small weather icon that matches a risk level. */
export function WeatherIcon({ level, size = 56 }: Props) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const sun = `url(#sun-${uid})`;
  const cloud = `url(#cloud-${uid})`;
  const storm = `url(#storm-${uid})`;

  let content: ReactNode;
  switch (level) {
    case "Low":
      content = (
        <>
          <Rays cx={32} cy={32} inner={18} outer={25} angles={ALL_ANGLES} />
          <circle cx="32" cy="32" r="13" fill={sun} />
        </>
      );
      break;
    case "Moderate":
      content = (
        <>
          <Rays cx={24} cy={24} inner={15} outer={21} angles={[180, 225, 270, 315, 0]} />
          <circle cx="24" cy="24" r="11" fill={sun} />
          <Cloud fill={cloud} dx={4} dy={6} />
        </>
      );
      break;
    case "High":
      content = (
        <>
          <Cloud fill={storm} dy={-4} />
          <g stroke="#38bdf8" strokeWidth="3" strokeLinecap="round">
            <line x1="24" y1="48" x2="21" y2="56" />
            <line x1="34" y1="48" x2="31" y2="56" />
            <line x1="44" y1="48" x2="41" y2="56" />
          </g>
        </>
      );
      break;
    case "Severe":
      content = (
        <>
          <Cloud fill={storm} dy={-6} />
          <polygon
            points="34,38 27,50 33,50 29,61 41,46 35,46 39,38"
            fill="#fbbf24"
            stroke="#f59e0b"
            strokeWidth="1"
            strokeLinejoin="round"
          />
        </>
      );
      break;
    case "No Travel":
      content = (
        <>
          <circle cx="32" cy="32" r="22" fill={RISK_COLORS["No Travel"]} />
          <rect x="18" y="28" width="28" height="8" rx="4" fill="#ffffff" />
        </>
      );
      break;
  }

  return (
    <svg
      className="weather-icon"
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role="img"
      aria-label={`${level} conditions`}
    >
      <defs>
        <radialGradient id={`sun-${uid}`} cx="35%" cy="30%" r="80%">
          <stop offset="0" stopColor="#fde68a" />
          <stop offset="1" stopColor="#f59e0b" />
        </radialGradient>
        <linearGradient id={`cloud-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#d6e0f2" />
        </linearGradient>
        <linearGradient id={`storm-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#a8b5c8" />
          <stop offset="1" stopColor="#64748b" />
        </linearGradient>
      </defs>
      {content}
    </svg>
  );
}