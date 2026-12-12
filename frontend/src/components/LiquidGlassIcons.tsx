import React from "react";

type IconProps = { size?: number; className?: string };

export const GlassShieldIcon: React.FC<IconProps> = ({ size = 22, className }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
    <defs>
      <linearGradient id="lg-shield-bg" x1="4" y1="2" x2="28" y2="30" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#60a5fa" stopOpacity="0.95" />
        <stop offset="50%" stopColor="#0ea5e9" stopOpacity="0.88" />
        <stop offset="100%" stopColor="#0f172a" stopOpacity="0.95" />
      </linearGradient>
      <linearGradient id="lg-shield-shine" x1="6" y1="3" x2="22" y2="18" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.78" />
        <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
      </linearGradient>
    </defs>
    <path
      d="M16 3L26.5 7.4V15.5C26.5 22.1 22 26.8 16 29C10 26.8 5.5 22.1 5.5 15.5V7.4L16 3Z"
      fill="url(#lg-shield-bg)"
      stroke="rgba(255,255,255,0.7)"
      strokeWidth="1.2"
    />
    <path
      d="M16 4.4L24.8 8.1V13.8C20.5 11.4 12.2 12.6 7.2 16.2V8.1L16 4.4Z"
      fill="url(#lg-shield-shine)"
    />
    <path
      d="M12 20.5V16H20V11.5"
      stroke="#34d399"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <circle cx="12" cy="21" r="2.6" fill="#ff453a" stroke="#ffffff" strokeWidth="1.2" />
    <circle cx="20" cy="11" r="2.8" fill="#30d158" stroke="#ffffff" strokeWidth="1.2" />
  </svg>
);

export const GlassGpsIcon: React.FC<IconProps> = ({ size = 18, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
    <defs>
      <radialGradient id="lg-gps-core" cx="40%" cy="35%" r="65%">
        <stop offset="0%" stopColor="#93c5fd" />
        <stop offset="100%" stopColor="#007aff" />
      </radialGradient>
    </defs>
    <circle cx="12" cy="12" r="8.5" stroke="currentColor" strokeOpacity="0.45" strokeWidth="1.5" />
    <path d="M12 2.5V5.5M12 18.5V21.5M2.5 12H5.5M18.5 12H21.5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    <circle cx="12" cy="12" r="4.5" fill="url(#lg-gps-core)" stroke="#ffffff" strokeWidth="1.4" />
  </svg>
);

export const GlassWeatherIcon: React.FC<IconProps & { urgent?: boolean }> = ({
  size = 18,
  urgent = false,
  className,
}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
    <defs>
      <linearGradient id="lg-cloud" x1="4" y1="5" x2="20" y2="17" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.98" />
        <stop offset="100%" stopColor={urgent ? "#fecaca" : "#bae6fd"} stopOpacity="0.88" />
      </linearGradient>
    </defs>
    {!urgent && <circle cx="16.5" cy="7.5" r="3.4" fill="#fbbf24" opacity="0.92" />}
    <path
      d="M7.5 16.5H17.2C19.3 16.5 21 14.9 21 12.9C21 11 19.5 9.5 17.6 9.3C17 6.8 14.8 5 12.1 5C9.2 5 6.8 7.2 6.5 10C4.8 10.4 3.5 11.9 3.5 13.7C3.5 15.3 4.8 16.5 6.5 16.5H7.5Z"
      fill="url(#lg-cloud)"
      stroke="rgba(255,255,255,0.85)"
      strokeWidth="1.1"
    />
    {urgent ? (
      <path d="M12.5 16.8L10.5 20.5H12.8L11.8 23L15.2 19H12.9L14.2 16.8" fill="#fbbf24" stroke="#f59e0b" strokeWidth="0.6" />
    ) : (
      <path d="M9 19.2L8.3 21M12.5 19.2L11.8 21M16 19.2L15.3 21" stroke="#38bdf8" strokeWidth="1.5" strokeLinecap="round" />
    )}
  </svg>
);

export const GlassTopViewIcon: React.FC<IconProps> = ({ size = 18, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
    <rect x="3.5" y="4.5" width="17" height="15" rx="4" fill="currentColor" fillOpacity="0.14" stroke="currentColor" strokeWidth="1.5" />
    <path d="M9.5 4.8V19.2M14.5 4.8V19.2M4 10H20M4 14.5H20" stroke="currentColor" strokeOpacity="0.55" strokeWidth="1.2" />
    <circle cx="12" cy="12" r="2.2" fill="#38bdf8" stroke="#ffffff" strokeWidth="1" />
  </svg>
);

export const Glass3dIcon: React.FC<IconProps> = ({ size = 18, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
    <path d="M12 3L20.5 7.5L12 12L3.5 7.5L12 3Z" fill="currentColor" fillOpacity="0.28" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
    <path d="M3.5 7.5V16.5L12 21V12" fill="currentColor" fillOpacity="0.14" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
    <path d="M20.5 7.5V16.5L12 21V12" fill="currentColor" fillOpacity="0.2" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
  </svg>
);

export const GlassDemoIcon: React.FC<IconProps & { active?: boolean }> = ({
  size = 18,
  active = false,
  className,
}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
    <circle cx="12" cy="12" r="8.5" fill={active ? "rgba(255,159,10,0.28)" : "rgba(255,255,255,0.12)"} stroke="currentColor" strokeWidth="1.5" />
    <path d="M10 8.5L16 12L10 15.5V8.5Z" fill="currentColor" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
  </svg>
);
